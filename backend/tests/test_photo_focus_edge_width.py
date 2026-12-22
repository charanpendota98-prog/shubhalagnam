"""Both focus numbers are recorded on every upload, and only one of them decides.

Laplacian variance counts texture, so it rates a focused portrait against a plain wall
below a blurred garden. Edge width measures how wide a real edge is and does not care how
much detail the frame holds. The pair is recorded here, on the same photograph, at upload
time - which is how the corpus that sets the edge-width cut builds itself out of this
site's own members rather than out of a public photograph collection.

The decision does not move. EDGE_WIDTH_CUT is None, so edge width cannot refuse anything,
and the test that says so is the one that would catch someone wiring it in without
setting the cut deliberately.
"""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("photo-focus-edge-width"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-photo-focus-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-photo-focus-admin-" + "x" * 40,
    "STAFF_KEY": "photo-focus-staff-" + "x" * 40,
})

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import photo_focus  # noqa: E402
import photo_reject_log  # noqa: E402
import photo_validate as PV  # noqa: E402

CLIENT = TestClient(M.app)


@pytest.fixture(scope="module", autouse=True)
def _gate():
    M.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                       "checks": {"face_eligibility": "one_face_detected", "face_box": [1, 1, 10, 10]}}
    M.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    H.RL_DISABLED = True
    yield


@pytest.fixture()
def log_file(tmp_path, monkeypatch):
    target = tmp_path / "photo_reject_log.jsonl"
    monkeypatch.setenv("PHOTO_REJECT_LOG", str(target))
    return target


def _portrait(blur: float = 0.0) -> bytes:
    image = Image.new("RGB", (900, 1200), (196, 192, 186))
    draw = ImageDraw.Draw(image)
    for y in range(0, 1200, 9):
        draw.line([(0, y), (900, y)], fill=(188, 184, 178), width=2)
    draw.ellipse([270, 216, 630, 696], fill=(150, 120, 100))
    draw.rectangle([300, 780, 600, 1100], fill=(60, 70, 110))
    if blur:
        image = image.filter(ImageFilter.GaussianBlur(blur))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=88)
    return buffer.getvalue()


def _featureless() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (900, 1200), (128, 128, 128)).save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def _register(phone: str, photo: bytes, name: str = "Focus Probe"):
    return CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": name, "dob": "1998-02-02",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "FocusProbe12345!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("profile.jpg", photo, "image/jpeg")})


# ── the measurement ───────────────────────────────────────────────────────────

def test_a_photograph_with_edges_reports_a_width():
    checks = PV.validate_photo(_portrait(), "portrait.jpg")["checks"]
    assert checks["edge_width_state"] == "OK"
    assert checks["edge_width_edges"] >= 20
    assert 1.0 <= checks["edge_width_px"] <= 3.0, checks["edge_width_px"]


def test_the_width_rises_when_the_photograph_is_blurred():
    sharp = PV.validate_photo(_portrait(), "sharp.jpg")["checks"]["edge_width_px"]
    soft = PV.validate_photo(_portrait(blur=2.0), "soft.jpg")["checks"]["edge_width_px"]
    assert sharp is not None and soft is not None
    assert soft > sharp, ("a blurred photograph must measure wider", sharp, soft)


def test_a_featureless_upload_gets_no_width_and_is_not_refused_for_it():
    verdict = PV.validate_photo(_featureless(), "blank.jpg")
    assert verdict["checks"]["edge_width_px"] is None
    assert verdict["checks"]["edge_width_state"] == "TOO_FEW_EDGES"
    assert verdict["reason"] in ("FLAT", "TOO_BRIGHT"), verdict["reason"]


# ── the decision does not move ────────────────────────────────────────────────

def test_the_new_number_cannot_refuse_anything(monkeypatch):
    before = PV.validate_photo(_portrait(), "portrait.jpg")
    monkeypatch.setattr(PV, "measure_edge_width", lambda gray: {"width": 99.0, "edges": 500, "reason": "OK"})
    after = PV.validate_photo(_portrait(), "portrait.jpg")
    assert (after["ok"], after["reason"]) == (before["ok"], before["reason"]), (
        "edge width must not change the verdict while its cut is unset", before["reason"], after["reason"])
    assert after["checks"]["edge_width_px"] == 99.0, "the number is still recorded"


def test_the_cut_is_unset_and_says_why():
    assert photo_focus.EDGE_WIDTH_CUT is None
    assert not photo_focus.exceeds_cut({"width": 10_000.0}), "an unset cut refuses nothing"
    source = open(photo_focus.__file__, encoding="utf-8").read()
    assert "The cut is NOT SET, on purpose" in source, "the reason the cut is unset must stay with it"


# ── both numbers reach the log ────────────────────────────────────────────────

def test_an_accepted_upload_logs_both_numbers(log_file):
    response = _register("9123456791", _portrait(), name="Focus Accepted")
    assert response.status_code == 200, response.text
    entries = photo_reject_log.read()
    assert len(entries) == 1, entries
    checks = entries[0]["checks"]
    assert "blur_score" in checks and "edge_width_px" in checks, checks


def test_a_refused_upload_logs_both_numbers(log_file):
    response = _register("9123456792", _featureless())
    assert response.status_code == 422, response.text
    entries = photo_reject_log.read()
    assert len(entries) == 1, entries
    checks = entries[0]["checks"]
    assert "blur_score" in checks and "edge_width_state" in checks, checks

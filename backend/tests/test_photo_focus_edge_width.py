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


# ── the decision, and the case it exists for ─────────────────────────────────

def _soft_focus() -> bytes:
    """A deliberate soft-focus portrait: soft everywhere, and correct."""
    buffer = io.BytesIO()
    image = Image.open(io.BytesIO(_portrait())).filter(ImageFilter.GaussianBlur(0.8))
    image.save(buffer, "JPEG", quality=88)
    return buffer.getvalue()


def _shallow_dof() -> bytes:
    """Face sharp, background thrown out of focus - the most common portrait there is."""
    sharp = Image.open(io.BytesIO(_portrait()))
    blurred = sharp.filter(ImageFilter.GaussianBlur(6))
    w, h = sharp.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([w * 0.22, h * 0.14, w * 0.78, h * 0.62], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(40))
    out = Image.composite(sharp, blurred, mask)
    buffer = io.BytesIO()
    # PNG on purpose: a heavily blurred background compresses small, and this test is about
    # the focus decision, not about the density gate (which would refuse the JPEG at 35).
    out.save(buffer, "PNG")
    return buffer.getvalue()


def test_a_deliberately_soft_focus_photograph_is_accepted():
    verdict = PV.validate_photo(_soft_focus(), "soft.jpg")
    assert verdict["ok"], ("a deliberate soft-focus portrait was refused", verdict["reason"], verdict["checks"])
    assert verdict["checks"]["focus_decision"] == "accept"


def test_a_shallow_depth_of_field_photograph_is_accepted():
    verdict = PV.validate_photo(_shallow_dof(), "dof.jpg")
    assert verdict["ok"], ("a shallow-depth-of-field portrait was refused", verdict["reason"], verdict["checks"])


def test_an_out_of_focus_photograph_is_refused_as_blurry():
    buffer = io.BytesIO()
    Image.open(io.BytesIO(_portrait())).filter(ImageFilter.GaussianBlur(4.0)).save(buffer, "JPEG", quality=88)
    verdict = PV.validate_photo(buffer.getvalue(), "soft.jpg")
    assert not verdict["ok"], ("an out-of-focus photograph was accepted", verdict["checks"])
    assert verdict["reason"] == "BLURRY", verdict["reason"]
    assert verdict["checks"]["focus_decision"] == "refuse"
    # The wording is the copy lane's, not this test's: on main it is "Photo is blurry", on
    # the queued stack it is the longer "This photo is out of focus..." sentence.
    assert verdict["en"], "a refused member must be told something"


def test_the_decision_is_edge_width_and_not_variance(monkeypatch):
    """Sharp edges, whatever the variance says, pass; wide edges are refused."""
    verdict = PV.validate_photo(_portrait(), "portrait.jpg")
    assert verdict["ok"] and verdict["checks"]["focus_decision"] == "accept"
    monkeypatch.setattr(PV, "measure_edge_width", lambda gray: {"width": 9.0, "edges": 500, "reason": "OK"})
    wide = PV.validate_photo(_portrait(), "portrait.jpg")
    assert not wide["ok"] and wide["reason"] == "BLURRY", ("a wide measurement must refuse", wide["reason"])
    assert wide["checks"]["focus_decision"] == "refuse"


def test_the_cut_is_stated_with_its_reason():
    source = open(photo_focus.__file__, encoding="utf-8").read()
    assert photo_focus.EDGE_WIDTH_CUT == 5.0
    assert "THE CUT, AND WHY IT IS THIS NUMBER" in source
    assert not photo_focus.exceeds_cut({"width": 4.5}), "a soft-focus portrait must pass the cut"
    assert photo_focus.exceeds_cut({"width": 5.5}), "an out-of-focus photograph must fail it"
    assert not photo_focus.exceeds_cut({"width": None}), "no measurement refuses nothing"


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

# ── the sentence the member reads, and the frontend's copy of it ──────────────

def test_the_frontend_fixture_carries_the_same_sentence_as_the_backend():
    """The spec mocks the API from a JSON fixture and asserts the page shows it verbatim.

    If only the backend moves, the fixture goes stale and the spec keeps passing against a
    message the site no longer shows - a green test proving the wrong sentence.
    """
    import json
    from pathlib import Path as _Path
    fixture = _Path(__file__).resolve().parents[2] / "frontend" / "tests" / "fixtures" / "photo-quality-errors.json"
    if not fixture.exists():
        pytest.skip("frontend fixture not present in this checkout")
    data = json.loads(fixture.read_text(encoding="utf-8"))
    import photo_quality
    backend_en, backend_te = photo_quality._MSG["FACE_BLURRY"]
    assert data["FACE_BLURRY"]["detail"]["en"] == backend_en, "the fixture's English drifted from the backend"
    assert data["FACE_BLURRY"]["detail"]["te"] == backend_te, "the fixture's Telugu drifted from the backend"


def test_the_face_sentence_names_the_face_and_asks_for_good_light():
    import photo_quality
    en, te = photo_quality._MSG["FACE_BLURRY"]
    assert en.startswith("The face isn't clear in this photo."), en
    assert "good light" in en and "daylight" not in en, en
    assert "ముఖం" in te and "మంచి వెలుతురులో" in te, te
    assert "blurry" not in en.lower(), "the sentence must not claim more than the measurement"

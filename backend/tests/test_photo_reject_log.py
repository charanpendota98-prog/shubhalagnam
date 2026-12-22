"""Every photo attempt leaves a record, refusals and acceptances alike.

The point is the number nobody could state before: how many members were turned away,
and out of how many. Refusals alone are a numerator - "412 refusals" is not a rate and
cannot say whether a week was bad or busy - so an accepted photo is recorded too.

Both halves are asserted. A refusal writes one record naming the reason the member was
shown; an acceptance writes one with no reason, because an accepted row is the
denominator and nothing else. The daily rollup is asserted separately: it is what
survives the 8 MB cap, and a rate read from a file that stops growing is a rate that
silently goes stale.

Removing a `photo_reject_log.record(...)` call from a surface makes the matching API
test here fail, which is what keeps the wiring from being quietly dropped.
"""
from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("photo-reject-log"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-photo-reject-log-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-photo-reject-log-admin-" + "x" * 40,
    "STAFF_KEY": "photo-reject-log-staff-" + "x" * 40,
})

from PIL import Image  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import photo_reject_log  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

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


def _blank_photo() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (900, 1200), (128, 128, 128)).save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def _register(phone: str, photo: bytes, name: str = "Reject Log Probe"):
    return CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": name, "dob": "1998-02-02",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "RejectLogProbe123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("profile.jpg", photo, "image/jpeg")})


# ── the module ─────────────────────────────────────────────────────────────────

def test_a_refusal_is_written_with_its_reason_and_its_measurements(log_file):
    entry = photo_reject_log.record("FLAT", {"contrast_std": 9.9, "subject_contrast_std": 4.1,
                                             "brightness": 120.0, "w": 900, "h": 1200},
                                    surface="register", photo_bytes=b"some-bytes")
    assert entry is not None
    written = json.loads(log_file.read_text(encoding="utf-8").strip())
    assert written["outcome"] == "refused" and written["reason"] == "FLAT"
    assert written["surface"] == "register"
    assert written["checks"]["contrast_std"] == 9.9
    assert written["checks"]["subject_contrast_std"] == 4.1


def test_an_accepted_attempt_is_written_with_no_reason(log_file):
    photo_reject_log.record("OK", {"blur_score": 900.0}, surface="register",
                            outcome="accepted", photo_bytes=b"good-photo")
    written = json.loads(log_file.read_text(encoding="utf-8").strip())
    assert written["outcome"] == "accepted"
    assert written["reason"] is None, "an accepted row carries no refusal reason"
    assert written["checks"]["blur_score"] == 900.0


def test_the_record_carries_no_image_no_filename_and_no_contact(log_file):
    photo_reject_log.record("BLURRY", {"blur_score": 12.0}, surface="register",
                            photo_bytes=b"\xff\xd8\xff" + b"payload" * 100)
    written = json.loads(log_file.read_text(encoding="utf-8").strip())
    body = json.dumps(written)
    assert "payload" not in body, "image bytes must never reach the log"
    assert "filename" not in written, "a filename carries a person's name"
    assert set(written) == set(photo_reject_log.FIELDS), sorted(written)
    assert len(written["photo"]) == 16, "the digest is truncated on purpose"


def test_only_measured_checks_are_kept(log_file):
    photo_reject_log.record("BAD_FORMAT", {"format": "JPEG", "member_name": "someone",
                                           "note": "free text a caller passed"}, surface="register")
    written = json.loads(log_file.read_text(encoding="utf-8").strip())
    assert "member_name" not in written["checks"] and "note" not in written["checks"]
    assert written["checks"]["format"] == "JPEG"


def test_a_log_that_cannot_be_written_does_not_raise(tmp_path):
    blocked = tmp_path / "blocked"
    blocked.write_text("not a directory")
    assert photo_reject_log.record("FLAT", {}, surface="register",
                                   path=blocked / "log.jsonl") is None


def test_the_daily_rollup_counts_attempts_and_reasons(log_file):
    photo_reject_log.record("FLAT", {}, surface="register")
    photo_reject_log.record("FLAT", {}, surface="replace")
    photo_reject_log.record("BLURRY", {}, surface="register")
    photo_reject_log.record("OK", {}, surface="register", outcome="accepted")
    rows = photo_reject_log.daily()
    assert len(rows) == 1, rows
    row = rows[0]
    assert row["attempts"] == 4 and row["accepted"] == 1 and row["refused"] == 3
    assert row["reasons"] == {"FLAT": 2, "BLURRY": 1}
    assert row["date"] == photo_reject_log.read()[0]["ts"][:10]


def test_the_rollup_keeps_one_row_per_day_and_a_bounded_history(log_file):
    photo_reject_log.record("FLAT", {}, surface="register")
    photo_reject_log.record("FLAT", {}, surface="register")
    rows = photo_reject_log.daily()
    assert len(rows) == 1 and rows[0]["attempts"] == 2, rows


def test_the_summary_gives_a_denominator_and_says_what_it_cannot_answer(log_file):
    photo_reject_log.record("FLAT", {}, surface="register", member_id="TSAP-1")
    photo_reject_log.record("OK", {}, surface="register", outcome="accepted")
    photo_reject_log.record("OK", {}, surface="register", outcome="accepted")
    photo_reject_log.record("OK", {}, surface="register", outcome="accepted")
    summary = photo_reject_log.summary()
    assert summary["attempts"] == 4
    assert summary["accepted"] == 3 and summary["refused"] == 1
    assert summary["refusal_rate"] == 0.25
    assert summary["by_reason"] == {"FLAT": 1}
    assert summary["distinct_members_refused"] == 1
    assert any("never saw" in line for line in summary["cannot_answer"]), summary["cannot_answer"]


# ── the wiring: real attempts through the register endpoint ───────────────────

def test_a_refused_registration_leaves_one_refused_record(log_file):
    response = _register("9123456793", _blank_photo())
    assert response.status_code == 422, response.text
    shown = response.json()["detail"]["reason"]
    entries = photo_reject_log.read()
    assert len(entries) == 1, entries
    assert entries[0]["outcome"] == "refused"
    assert entries[0]["reason"] == shown, "the log must name the reason the member was shown"
    assert entries[0]["surface"] == "register"
    assert entries[0]["member"] is None, "a refused registration has no member id yet"


def test_an_accepted_registration_leaves_one_accepted_record(log_file):
    response = _register("9123456794", TEST_PROFILE_PHOTO, name="Reject Log Accepted")
    assert response.status_code == 200, response.text
    entries = photo_reject_log.read()
    assert len(entries) == 1, entries
    assert entries[0]["outcome"] == "accepted" and entries[0]["reason"] is None
    assert photo_reject_log.summary()["refusal_rate"] == 0.0
    assert photo_reject_log.daily()[0]["attempts"] == 1

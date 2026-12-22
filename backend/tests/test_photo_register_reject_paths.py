"""Every way registration can refuse a photo must tell the member why.

The reject log runs inside the register route for the text check and for the face
check. Both call sites once read `verdict.get("checks")` where the variable is
`photo_verdict`, so a photo refused by either check raised NameError and the member
got HTTP 500 "server_error" instead of the reason - no cause, no route forward, on
the registration path. These two tests exercise each call site separately, because
the pair is exactly what broke and a single blur-rejection test would have missed it.

What each test pins:
  * the status is the rejection the validator asked for, never 500;
  * the body carries the reason and both language messages;
  * the reject-log row was written, and it carries the photo checks merged with the
    failing stage's checks - the merge is the line the NameError was on.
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

_TEST_ROOT = Path(isolate_test_stores("photo-register-reject-paths"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-reject-paths-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-reject-paths-admin-" + "x" * 40,
    "STAFF_KEY": "reject-paths-staff-" + "x" * 40,
    "OTP_DEV_MODE": "true",
})

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402
import photo_validate as PV  # noqa: E402

CLIENT = TestClient(M.app)


def _passing_photo() -> bytes:
    """A photo the validator accepts, so the run reaches the text and face checks."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1080, 1440), (150, 160, 170))
    draw = ImageDraw.Draw(image)
    for y in range(0, 1440, 9):
        draw.line([(0, y), (1080, y - 40)], fill=(90 + y % 70, 80 + y % 50, 70 + y % 30), width=3)
    for x in range(0, 1080, 13):
        draw.line([(x, 0), (x + 60, 1440)], fill=(200 - x % 80, 180 - x % 60, 160), width=2)
    for i in range(0, 1000, 40):
        draw.rectangle([i, 300 + i % 200, i + 30, 500 + i % 240], outline=(30, 30, 30), width=3)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    data = buffer.getvalue()
    verdict = PV.validate_photo(data, "probe.jpg")
    assert verdict["ok"], f"the fixture must pass the validator for these tests to mean anything: {verdict}"
    return data


def _register(phone: str, photo: bytes):
    return CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": "Reject Path Probe", "dob": "1998-04-04",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "RejectPath123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("probe.jpg", photo, "image/jpeg")})


def _capture_log(monkeypatch):
    rows = []
    monkeypatch.setattr(M.photo_reject_log, "record",
                        lambda reason, checks, **kwargs: rows.append({"reason": reason, "checks": checks,
                                                                     "stage": kwargs.get("surface", ""), **kwargs}))
    return rows


def test_a_text_rejection_during_registration_says_why_and_does_not_500(monkeypatch):
    photo = _passing_photo()
    rows = _capture_log(monkeypatch)
    monkeypatch.setattr(M, "check_photo_text", lambda data: {
        "ok": False, "reason": "TEXT_WATERMARK",
        "en": "A watermark is on the photo.", "te": "ఫోటోపై వాటర్‌మార్క్ ఉంది.",
        "checks": {"watermark_pct": 12.5},
    })

    response = _register("9876500011", photo)

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["reason"] == "TEXT_WATERMARK", detail
    assert detail["message_en"] and detail["message_telugu"], detail
    assert len(rows) == 1 and rows[0]["stage"] == "text", rows
    # The merge that used to raise: photo checks AND the text check's own numbers.
    assert rows[0]["checks"].get("watermark_pct") == 12.5, rows[0]["checks"]
    assert "blur_score" in rows[0]["checks"], "the photo's own checks must survive the merge"


def test_a_face_rejection_during_registration_says_why_and_does_not_500(monkeypatch):
    photo = _passing_photo()
    rows = _capture_log(monkeypatch)
    monkeypatch.setattr(M, "check_photo_text", lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})
    monkeypatch.setattr(M, "check_photo_face", lambda data: {
        "ok": False, "reason": "NO_FACE",
        "en": "No face found in this photo.", "te": "ఈ ఫోటోలో ముఖం కనిపించలేదు.",
        "checks": {"faces": 0},
    })

    response = _register("9876500012", photo)

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["reason"] == "NO_FACE", detail
    assert detail["message_en"] and detail["message_telugu"], detail
    assert len(rows) == 1 and rows[0]["stage"] == "face", rows
    assert rows[0]["checks"].get("faces") == 0, rows[0]["checks"]
    assert "blur_score" in rows[0]["checks"], "the photo's own checks must survive the merge"

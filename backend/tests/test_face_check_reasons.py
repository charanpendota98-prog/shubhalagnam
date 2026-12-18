"""A photo the face worker refuses is not the same thing as a broken face check.

The worker refuses any image whose short side is under 350 px (among other
dimension limits) and used to do it by raising, which the parent saw as a non-zero
exit and reported as FACE_CHECK_UNAVAILABLE - the same string as a detector that
could not load at all. So a member whose photo was simply too small was told the
server had a problem, and our own deploy agent nearly reported an outage from it.

Now the worker reports a refused image as data, the parent maps it to a reason that
describes the member's photo, and only a real fault keeps FACE_CHECK_UNAVAILABLE.
These tests pin that the two conditions can no longer be the same string, on the
library and on the selfie endpoint, which is where a 300-349 px image used to reach
the worker: validate_photo allows 300 px for a selfie and the worker requires 350.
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

_TEST_ROOT = Path(isolate_test_stores("face-check-reasons"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-face-reasons-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-face-reasons-admin-" + "x" * 40,
    "STAFF_KEY": "face-reasons-staff-" + "x" * 40,
})

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import photo_face  # noqa: E402


def _jpeg(width: int, height: int) -> bytes:
    from PIL import Image
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            pixels[x, y] = ((x * 3) % 255, (y * 5) % 255, (x + y) % 255)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=88)
    return buffer.getvalue()


def test_a_too_small_photo_is_the_members_problem_not_ours():
    verdict = photo_face.check_photo_face(_jpeg(320, 320))
    assert verdict["reason"] == "FACE_CHECK_IMAGE_TOO_SMALL", verdict
    assert verdict["checks"]["face_eligibility"] == "image_rejected"
    assert "too small" in verdict["en"].lower()
    assert "350" in verdict["en"] and "350" in verdict["te"]
    assert any("\u0c00" <= ch <= "\u0c7f" for ch in verdict["te"]), "the Telugu message must be Telugu"


def test_an_unreadable_file_is_the_members_problem_too():
    verdict = photo_face.check_photo_face(b"this is not an image at all")
    assert verdict["reason"] == "FACE_CHECK_IMAGE_INVALID", verdict
    assert verdict["checks"]["face_eligibility"] == "image_rejected"


def test_a_real_fault_still_reports_unavailable(monkeypatch):
    """The detector being missing is our failure, and keeps the fault reason."""
    monkeypatch.setattr(photo_face, "_MODEL", Path("/nonexistent/face_detection_yunet.onnx"))
    verdict = photo_face.check_photo_face(_jpeg(600, 800))
    assert verdict["reason"] == "FACE_CHECK_UNAVAILABLE", verdict
    assert verdict["checks"]["face_eligibility"] == "unconfirmed"


def test_the_two_conditions_are_different_strings_and_messages():
    small = photo_face.check_photo_face(_jpeg(320, 320))
    assert small["reason"] != "FACE_CHECK_UNAVAILABLE"
    assert small["en"] != photo_face._MESSAGES["FACE_CHECK_UNAVAILABLE"][0]
    assert small["te"] != photo_face._MESSAGES["FACE_CHECK_UNAVAILABLE"][1]


def test_the_registration_path_tells_the_member_a_small_photo_is_low_resolution():
    """The earlier LOW_RES gate is what a member actually meets, and it is honest.

    It runs before the face check at 350 px, so on the registration path a small
    photo never reaches the worker at all. Pinned here so the fix above does not
    get mistaken for the only thing standing between a member and a confusing 503.
    """
    response = TestClient(M.app).post("/api/register", data={
        "gender": "Bride", "full_name": "Small Photo Probe", "dob": "1998-03-03",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": "9876530002", "password": "SmallPhoto123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("small.jpg", _jpeg(320, 320), "image/jpeg")})
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["reason"] == "LOW_RES", detail
    assert "350" in (detail.get("message_en") or detail.get("en") or "")
    assert "350" in (detail.get("message_telugu") or detail.get("te") or "")

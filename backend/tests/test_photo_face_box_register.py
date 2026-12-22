"""The register path gives the validator a real face box, and the order is unchanged.

Brightness and glare are measured on the subject. On the register path there was no
face box available at validation time, so the fallback - the middle 60% of the frame
- decided. That is fine for a centred portrait and wrong for an off-centre one with a
bright wall behind it: the middle of the frame is wall.

These tests pin four things:

  * the box the face check computes reaches validate_photo on a real registration,
    end to end, not just in a unit test that constructs one;
  * an off-centre face with a bright background is refused without the box and
    passes with it, which is the whole point;
  * the face check still runs ONCE per registration, and what the member is told
    first is unchanged: photo quality, then text, then face;
  * no face means no box, the fallback applies, and the member still gets the same
    message they get today.
"""
from __future__ import annotations

import io
import os
import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("photo-face-box"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-face-box-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-face-box-admin-" + "x" * 40,
    "STAFF_KEY": "face-box-staff-" + "x" * 40,
    "OTP_DEV_MODE": "true",
})

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402
import photo_validate as PV  # noqa: E402

CLIENT = TestClient(M.app)


def _scene(background: int, face_centre_x: int, face: int = 160, bright=None):
    """A portrait with the face at a chosen horizontal position and a plain background.

    ``bright`` is an optional (x0, y0, x1, y1) near-white block: a window, a wall in
    sun, a sheet of paper. It is what the frame-level measure calls glare.
    """
    from PIL import Image, ImageDraw
    w, h = 1080, 1440
    fw, fh = 260, 340
    cy = 200
    image = Image.new("RGB", (w, h), (background, background, background))
    draw = ImageDraw.Draw(image)
    for y in range(0, h, 7):
        shade = max(0, min(255, background + (y % 21) - 10))
        draw.line([(0, y), (w, y - 30)], fill=(shade, shade, shade), width=3)
    if bright:
        draw.rectangle(bright, fill=(255, 255, 255))
    cx = face_centre_x
    draw.ellipse([cx - fw // 2 - 120, cy + fh // 2 - 40, cx + fw // 2 + 120, cy + fh // 2 + 700], fill=(70, 80, 120))
    draw.ellipse([cx - fw // 2, cy, cx + fw // 2, cy + fh], fill=(face, int(face * 0.84), int(face * 0.74)))
    for i in range(24):
        draw.ellipse([cx - fw // 2 + 12 + i, cy + 12 + i, cx + fw // 2 - 12 - i, cy + fh - 12 - i],
                     outline=(max(0, face - i), max(0, int(face * 0.84) - i // 2), max(0, int(face * 0.74) - i // 3)))
    for dx in (-fw // 6, fw // 6):
        draw.ellipse([cx + dx - 26, cy + fh // 4, cx + dx + 26, cy + fh // 4 + 50], fill=(248, 248, 248))
        draw.ellipse([cx + dx - 10, cy + fh // 4 + 16, cx + dx + 10, cy + fh // 4 + 42], fill=(45, 35, 30))
    draw.arc([cx - fw // 4, cy + int(fh * 0.62), cx + fw // 4, cy + int(fh * 0.78)], 20, 160, fill=(150, 70, 70), width=7)
    for i in range(0, fw // 2, 3):
        draw.line([(cx - fw // 2 + i, cy - 8 - i // 10), (cx - fw // 2 + 30 + i, cy + 80)], fill=(40, 32, 26), width=1)
    return image, (cx - fw // 2, cy, fw, fh)


def _jpeg(image) -> bytes:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=92, optimize=True)
    return buffer.getvalue()


def _phone() -> str:
    return "9" + "".join(str(random.randint(0, 9)) for _ in range(9))


def _register(photo: bytes):
    return CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": "Face Box Probe", "dob": "1998-04-04",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": _phone(), "password": "FaceBox123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("probe.jpg", photo, "image/jpeg")})


def test_an_off_centre_face_with_a_bright_wall_needs_the_box():
    """The improvement the box buys, proved on the region the check looks at."""
    image, box = _scene(background=140, face_centre_x=170, bright=(720, 320, 860, 1140))
    data = _jpeg(image)
    without = PV.validate_photo(data, "wall.jpg")
    with_box = PV.validate_photo(data, "wall.jpg", face_box=box)
    assert without["reason"] == "GLARE", without
    assert with_box["reason"] == "OK", with_box
    assert with_box["checks"]["glare_pct"] < PV.GLARE_PCT <= without["checks"]["glare_pct"]


def test_the_register_path_passes_the_real_box_end_to_end(monkeypatch):
    image, box = _scene(background=110, face_centre_x=540)
    data = _jpeg(image)
    seen = {}

    def fake_face(payload):
        return {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                "checks": {"face_count": 1, "face_box": list(box)}}

    real_validate = M.validate_photo

    def spy_validate(payload, filename="", **kwargs):
        seen["face_box"] = kwargs.get("face_box")
        return real_validate(payload, filename, **kwargs)

    monkeypatch.setattr(M, "check_photo_face", fake_face)
    monkeypatch.setattr(M, "check_photo_text", lambda d: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})
    monkeypatch.setattr(M, "validate_photo", spy_validate)

    response = _register(data)

    assert response.status_code == 200, response.text
    assert seen.get("face_box") == list(box), seen
    user = M._find_user(response.json()["tsap_id"])
    # The region is staff evidence, never member vocabulary: a refused member reads
    # the checks map back, so the raw key must not be in it.
    assert user["photo_staff_hints"].get("photo_subject_region") == "face_box"
    assert "subject_from_face_box" not in user["photo_checks"]
    assert not any("subject_from_face_box" in str(key) for key in user["photo_checks"])


def test_the_face_check_runs_once_per_registration(monkeypatch):
    image, box = _scene(background=110, face_centre_x=540)
    calls = []

    def counting_face(payload):
        calls.append(1)
        return {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                "checks": {"face_count": 1, "face_box": list(box)}}

    monkeypatch.setattr(M, "check_photo_face", counting_face)
    monkeypatch.setattr(M, "check_photo_text", lambda d: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})

    assert _register(_jpeg(image)).status_code == 200
    assert len(calls) == 1, calls


def test_no_face_means_no_box_and_the_same_message(monkeypatch):
    image, _ = _scene(background=110, face_centre_x=540)
    seen = {}

    def no_face(payload):
        return {"ok": False, "reason": "NO_FACE", "en": "No face found.", "te": "ముఖం కనిపించలేదు.", "checks": {"face_count": 0}}

    real_validate = M.validate_photo

    def spy_validate(payload, filename="", **kwargs):
        seen["face_box"] = kwargs.get("face_box")
        return real_validate(payload, filename, **kwargs)

    monkeypatch.setattr(M, "check_photo_face", no_face)
    monkeypatch.setattr(M, "check_photo_text", lambda d: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})
    monkeypatch.setattr(M, "validate_photo", spy_validate)

    response = _register(_jpeg(image))

    assert seen.get("face_box") is None, seen
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["reason"] == "NO_FACE"


def test_photo_quality_is_still_reported_before_the_face(monkeypatch):
    """The order the member hears things in does not change."""
    from PIL import Image
    random.seed(7)
    tiny = Image.new("RGB", (200, 200))  # below the 350px floor
    tiny.putdata([(random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)) for _ in range(200 * 200)])

    monkeypatch.setattr(M, "check_photo_face", lambda d: {"ok": False, "reason": "NO_FACE",
                                                          "en": "No face found.", "te": "ముఖం కనిపించలేదు.", "checks": {}})
    monkeypatch.setattr(M, "check_photo_text", lambda d: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})

    response = _register(_jpeg(tiny))

    assert response.status_code == 422, response.text
    assert response.json()["detail"]["reason"] == "LOW_RES", response.json()["detail"]


def test_a_refused_member_never_reads_the_region_key(monkeypatch):
    """The refusal a member reads back carries no internal vocabulary."""
    from PIL import Image
    random.seed(11)
    tiny = Image.new("RGB", (200, 200))
    tiny.putdata([(random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)) for _ in range(200 * 200)])

    monkeypatch.setattr(M, "check_photo_face", lambda d: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                                          "checks": {"face_count": 1, "face_box": [40, 40, 120, 140]}})
    monkeypatch.setattr(M, "check_photo_text", lambda d: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})

    response = _register(_jpeg(tiny))

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["reason"] == "LOW_RES"
    assert "subject_from_face_box" not in detail.get("checks", {})
    assert "photo_subject_region" not in detail.get("checks", {})

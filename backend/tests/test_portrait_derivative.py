"""The 4:5 teaser derivative: shaped for the frame, capped, and never in the way.

The teaser frame is 356x445 portrait. The stored photo is the member's own shape,
so a landscape upload is cover-drawn into that frame and 40% of its width is
decided in CSS. This derivative is written at upload so the crop is decided on the
face, once, in the backend.

Three properties are pinned here, and each is one the fix could plausibly break:
  * the output is 4:5 and capped at 720x900, so a portrait source is shaped, not
    enlarged;
  * a small source is NEVER upscaled - a 480x360 upload yields a 288x360 portrait,
    because an upscaled derivative would reintroduce the softness it removes;
  * a failed derivation leaves no field and does not fail the upload, and a photo
    REPLACEMENT rewrites the derivative and removes the old file, so the teaser
    cannot keep painting a face the member has already changed.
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

_TEST_ROOT = Path(isolate_test_stores("portrait-derivative"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-portrait-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-portrait-admin-" + "x" * 40,
    "STAFF_KEY": "portrait-staff-" + "x" * 40,
    "OTP_DEV_MODE": "true",
})

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

import main as M  # noqa: E402
import portrait_derivative as PD  # noqa: E402

CLIENT = TestClient(M.app)


def _scene(w: int, h: int, head_colour=None, face_centre=(0.5, 0.2)) -> Image.Image:
    """A sharp, textured picture with an optional distinctly coloured head band."""
    random.seed(w * 7 + h)
    image = Image.new("RGB", (w, h), (120, 120, 120))
    from PIL import ImageDraw
    draw = ImageDraw.Draw(image)
    for _ in range(260):
        x0, y0 = random.randint(0, w - 1), random.randint(0, h - 1)
        draw.ellipse([x0, y0, min(w, x0 + max(8, w // 6)), min(h, y0 + max(8, h // 6))],
                     fill=(random.randint(20, 220), random.randint(20, 220), random.randint(20, 220)))
    cx, cy = int(w * face_centre[0]), int(h * face_centre[1])
    fw, fh = max(24, w // 3), max(24, h // 4)
    draw.ellipse([cx - fw // 2, cy - fh // 2, cx + fw // 2, cy + fh // 2],
                 fill=head_colour or (190, 160, 140))
    return image


def _jpeg(image: Image.Image, quality: int = 88) -> bytes:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def _dims(data: bytes) -> tuple[int, int]:
    return Image.open(io.BytesIO(data)).size


def test_a_portrait_source_is_shaped_to_4_5_and_capped():
    out = PD.derive_portrait(_jpeg(_scene(1080, 1440)))
    assert out
    w, h = _dims(out)
    assert (w, h) == (720, 900), (w, h)
    assert abs(w / h - 0.8) < 0.01


def test_a_landscape_source_is_cropped_to_portrait_not_squashed():
    out = PD.derive_portrait(_jpeg(_scene(480, 360)))
    assert out
    w, h = _dims(out)
    assert (w, h) == (288, 360), (w, h)
    assert abs(w / h - 0.8) < 0.01


def test_a_small_source_is_never_upscaled():
    source = _jpeg(_scene(400, 300))
    out = PD.derive_portrait(source)
    assert out
    w, h = _dims(out)
    assert w <= 400 and h <= 300, (w, h)
    assert (w, h) == (240, 300)


def test_the_face_box_decides_where_the_crop_sits():
    # A tall frame with a red head band near the very top. The default crop starts a
    # third of the way down and loses it; the face box is what keeps it in frame.
    from PIL import ImageDraw
    image = _scene(800, 1600).convert("L").convert("RGB")  # grey, so red is only the band
    ImageDraw.Draw(image).rectangle([0, 20, 800, 80], fill=(255, 40, 40))
    data = _jpeg(image)
    with_box = PD.derive_portrait(data, [300, 10, 200, 120])
    without = PD.derive_portrait(data)
    assert with_box and without

    def red_pixels(blob):
        crop = Image.open(io.BytesIO(blob)).convert("RGB").crop((0, 0, 720, 60))
        return sum(1 for px in crop.getdata() if px[0] > 180 and px[1] < 90)

    assert red_pixels(with_box) > 0, "the face box should keep the head band in frame"
    assert red_pixels(without) == 0, "the default crop sits lower, as a portrait should"


def test_a_broken_source_returns_none_rather_than_raising():
    assert PD.derive_portrait(b"") is None
    assert PD.derive_portrait(b"not-an-image" * 100) is None


_PHONE_SEQ = iter(range(1000))


def _phone() -> str:
    # Never derived from the shared RNG: _scene reseeds it, which would repeat numbers.
    return "98765" + str(20000 + next(_PHONE_SEQ))


def _stub_face(monkeypatch, box=(300, 120, 240, 300)):
    monkeypatch.setattr(M, "check_photo_face", lambda data: {
        "ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
        "checks": {"face_count": 1, "face_box": list(box)}})
    monkeypatch.setattr(M, "check_photo_text",
                        lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})


def _register(photo: bytes):
    return CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": "Portrait Probe", "dob": "1998-04-04",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": _phone(), "password": "Portrait123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("probe.jpg", photo, "image/jpeg")})


def _derivative_path(url: str) -> Path:
    return Path(M.PHOTO_MEDIA_DIR) / os.path.basename(url)


def test_a_registration_writes_the_derivative_and_records_it(monkeypatch):
    _stub_face(monkeypatch)
    response = _register(_jpeg(_scene(1080, 1440)))
    assert response.status_code == 200, response.text
    user = M._find_user(response.json()["tsap_id"])
    url = user.get("photo_portrait_url")
    assert url and url.endswith("-4x5.jpg"), url
    path = _derivative_path(url)
    assert path.is_file()
    w, h = Image.open(path).size
    assert (w, h) == (720, 900), (w, h)


def test_a_replacement_rewrites_the_derivative_and_drops_the_old_one(monkeypatch):
    _stub_face(monkeypatch)
    member = M._find_user(_register(_jpeg(_scene(1080, 1440))).json()["tsap_id"])
    first_url = member["photo_portrait_url"]
    first_path = _derivative_path(first_url)
    assert first_path.is_file()

    monkeypatch.setattr(M, "require_owner", lambda *a, **k: None)
    response = CLIENT.post("/api/photo/upload", data={"tsap_id": member["tsap_id"]},
                           files={"file": ("new.jpg", _jpeg(_scene(1080, 1440)), "image/jpeg")})
    assert response.status_code == 200, response.text

    updated = M._find_user(member["tsap_id"])
    second_url = updated["photo_portrait_url"]
    assert second_url and second_url != first_url, (first_url, second_url)
    assert _derivative_path(second_url).is_file()
    assert not first_path.exists(), "the old portrait must not linger after a replacement"


def test_a_failed_derivation_leaves_no_field_and_the_upload_still_succeeds(monkeypatch):
    _stub_face(monkeypatch)
    monkeypatch.setattr(PD, "derive_portrait", lambda data, face_box=None: None)
    response = _register(_jpeg(_scene(1080, 1440)))
    assert response.status_code == 200, response.text
    user = M._find_user(response.json()["tsap_id"])
    assert not user.get("photo_portrait_url")
    assert user["photo_url"], "the original is still stored"


def test_the_backfill_writes_only_what_is_missing(monkeypatch, capsys):
    import backfill_portrait_derivatives as BF

    _stub_face(monkeypatch)
    member = M._find_user(_register(_jpeg(_scene(1080, 1440))).json()["tsap_id"])
    url = member["photo_portrait_url"]
    path = _derivative_path(url)
    # Make it look like a member who predates the field.
    member.pop("photo_portrait_url", None)
    path.unlink()
    monkeypatch.setattr(BF, "_face_box", lambda data: None)

    BF.main_run(apply=False, rewrite=False)
    dry = capsys.readouterr().out
    assert "dry run" in dry
    assert not path.exists(), "a dry run must write nothing"

    BF.main_run(apply=True, rewrite=False)
    applied = capsys.readouterr().out
    assert "could not: 0" in applied, applied
    assert M._find_user(member["tsap_id"]).get("photo_portrait_url"), "the field should be set"
    assert path.is_file()

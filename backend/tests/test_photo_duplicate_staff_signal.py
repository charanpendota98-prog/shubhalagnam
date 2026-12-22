"""A duplicate photo reaches staff, always - not only when a flag happens to be set.

The pipeline has computed a face-aligned fingerprint and a shadow duplicate match
for a while, but it ran only when TRUST_SIGNALS was configured. On a deployment
without that flag, a re-used photo was detected and nothing happened: the check
ran, was correct, and changed nothing. These tests pin that it now always runs and
always reaches the staff record, and that it still never refuses a member - a
genuine person may be re-registering with their own photo.
"""
from __future__ import annotations

import io
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("photo-dup-staff"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-dup-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-dup-admin-" + "x" * 40,
    "STAFF_KEY": "dup-staff-" + "x" * 40,
    "OTP_DEV_MODE": "true",
})
os.environ.pop("TRUST_SIGNALS", None)  # the flag that used to gate the match
os.environ.pop("PHOTO_DUP_GATE", None)

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import main as M  # noqa: E402

CLIENT = TestClient(M.app)
_PHONE_SEQ = iter(range(2000))


def _scene(seed: int, face=(190, 160, 140), face_box=(0.30, 0.15, 0.70, 0.55),
           w: int = 900, h: int = 1200) -> bytes:
    """A detailed picture: 4px block noise survives the JPEG and reads as sharp."""
    random.seed(seed)
    image = Image.new("RGB", (w, h))
    pixels = image.load()
    noise = [[random.randint(-45, 45) for _ in range(0, w, 4)] for _ in range(0, h, 4)]
    for y in range(h):
        row = noise[y // 4]
        for x in range(w):
            n = row[x // 4]
            pixels[x, y] = (max(0, min(235, 20 + ((x * 3 + y) % 190) + n)),
                            max(0, min(235, 20 + ((x + y * 2) % 190) + n)),
                            max(0, min(235, 20 + ((x * 2 - y) % 190) + n)))
    ImageDraw.Draw(image).ellipse([w * face_box[0], h * face_box[1], w * face_box[2], h * face_box[3]],
                                  fill=face)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def _stub_face(monkeypatch):
    monkeypatch.setattr(M, "check_photo_face", lambda data: {
        "ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
        "checks": {"face_count": 1, "face_box": [300, 180, 300, 340]}})
    monkeypatch.setattr(M, "check_photo_text",
                        lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})


def _phone() -> str:
    return "98766" + str(30000 + next(_PHONE_SEQ))


def _register(photo: bytes, name: str = "Dup Probe"):
    return CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": name, "dob": "1998-04-04",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": _phone(), "password": "DupProbe123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("probe.jpg", photo, "image/jpeg")})


def test_a_reused_photo_reaches_the_staff_record_without_a_flag(monkeypatch):
    _stub_face(monkeypatch)
    photo = _scene(1)
    first = _register(photo, "First Member")
    assert first.status_code == 200, first.text

    second = _register(photo, "Second Member")
    assert second.status_code == 200, second.text  # never a refusal
    user = M._find_user(second.json()["tsap_id"])
    duplicate = (user.get("photo_staff_hints") or {}).get("photo_duplicate")
    assert duplicate, "a re-used photo must reach the staff record"
    assert duplicate.get("tsap_id") == first.json()["tsap_id"], duplicate
    assert duplicate.get("verdict") in ("same_file", "near_duplicate"), duplicate


def test_two_different_photos_are_not_flagged(monkeypatch):
    # Two people, not two copies of one person: different face colour, size and
    # position. The fixture is asserted to BE different first, so this test cannot
    # pass by comparing a photo with itself.
    _stub_face(monkeypatch)
    first_photo = _scene(2, face=(90, 120, 200), face_box=(0.20, 0.10, 0.45, 0.40))
    second_photo = _scene(3, face=(220, 190, 150), face_box=(0.55, 0.30, 0.90, 0.70))
    import photo_dup as PD
    verdict = PD.compare(PD.fingerprint(first_photo), PD.fingerprint(second_photo))
    assert verdict["verdict"] == "different", verdict

    assert _register(first_photo, "Third Member").status_code == 200
    other = _register(second_photo, "Fourth Member")
    assert other.status_code == 200, other.text
    user = M._find_user(other.json()["tsap_id"])
    assert not (user.get("photo_staff_hints") or {}).get("photo_duplicate")

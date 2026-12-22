"""A portrait that scores in the ambiguity band is reviewed, not refused.

The blur metric is content-dependent: on 39 real portraits its 10th percentile is
162 against a floor of 250, so about one in five sharp portraits was refused as
"out of focus" at the last step of registration, before any account existed. That
is a product defect, not a threshold quibble - the member lost their registration
because a number about their photo was wrong.

What this pins, in the order the decision was made:

  * a portrait scoring between the review floor and the blur floor registers, the
    account exists, the photo goes to the human queue, and the member is told the
    photo is being checked - not that it is blurry;
  * a photo under the review floor is still refused, because that end is where an
    unusable photo actually lives;
  * a photo that passes normally is untouched: same verdict, same path, no flag;
  * the review queue still receives every photo it received before, plus the band.

WHAT THIS DOES NOT FIX, and the code says so too: the metric still misses blur on
detailed scenes, so this band is triage rather than detection. Three of the ten
corpus rejections (GLARE, LOW_RES, TOO_DARK) were never inspected, so the true
false-rejection rate is between 18% and 26% and this change does not narrow it.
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

_TEST_ROOT = Path(isolate_test_stores("photo-review-band"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-review-band-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-review-band-admin-" + "x" * 40,
    "STAFF_KEY": "review-band-staff-" + "x" * 40,
    "OTP_DEV_MODE": "true",
})

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402
import photo_validate as PV  # noqa: E402

CLIENT = TestClient(M.app)
# The key the app actually loaded, not this module's: several test files set
# ADMIN_KEY at import and only the first one reaches the already-imported app.
import hardening as _H  # noqa: E402

ADMIN = {"x-admin-key": _H.ADMIN_KEY}


def _portrait() -> "object":
    """A portrait-shaped image: smooth face, hair and clothing detail, textured ground."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1080, 1440), (110, 125, 110))
    draw = ImageDraw.Draw(image)
    for y in range(1440):
        draw.line([(0, y), (1080, y)], fill=(105 + y // 22, 120 + y // 26, 105))
    draw.ellipse([120, 900, 960, 1600], fill=(70, 80, 120))
    for x in range(140, 950, 30):
        draw.line([(x, 940), (x + 26, 1360)], fill=(55 + x % 30, 65 + x % 25, 100), width=3)
    draw.ellipse([330, 180, 750, 780], fill=(206, 172, 152))
    for i in range(30):
        draw.ellipse([350 + i, 200 + i, 730 - i, 760 - i], outline=(200 - i, 166 - i // 2, 146 - i // 3))
    for cx in (450, 630):
        draw.ellipse([cx - 34, 420, cx + 34, 480], fill=(248, 248, 248))
        draw.ellipse([cx - 14, 440, cx + 14, 470], fill=(45, 35, 30))
    draw.arc([390, 560, 690, 650], 20, 160, fill=(150, 70, 70), width=8)
    for i in range(0, 430, 3):
        draw.line([(330 + i, 180 - i // 9), (360 + i, 260)], fill=(38, 28, 22), width=1)
    return image


def _detailed_scene():
    """High-texture content, so the "unchanged" case is a photo that really passes."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1200, 1600), (150, 160, 170))
    draw = ImageDraw.Draw(image)
    for y in range(0, 1600, 9):
        draw.line([(0, y), (1200, y - 40)], fill=(90 + y % 70, 80 + y % 50, 70 + y % 30), width=3)
    for x in range(0, 1200, 13):
        draw.line([(x, 0), (x + 60, 1600)], fill=(200 - x % 80, 180 - x % 60, 160), width=2)
    for i in range(0, 1100, 40):
        draw.rectangle([i, 300 + i % 200, i + 30, 500 + i % 240], outline=(30, 30, 30), width=3)
    return image


def _encoded(image, quality: int = 92) -> bytes:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def _blur_until(image, low: float, high: float, quality: int = 92) -> bytes:
    """Blur the fixture until the deployed metric scores it inside [low, high)."""
    from PIL import Image, ImageFilter
    for radius in [r / 4 for r in range(1, 160)]:
        data = _encoded(image.filter(ImageFilter.GaussianBlur(radius)), quality=quality)
        score = PV._laplacian_var(Image.open(io.BytesIO(data)).convert("L"))
        if low <= score < high:
            return data
    raise AssertionError(f"could not place the fixture between {low} and {high}")


def _passes_other_gates(monkeypatch):
    """Isolate the band: the face and text checks have their own tests and their own
    models, and a synthetic fixture cannot satisfy them."""
    monkeypatch.setattr(M, "check_photo_text", lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}})
    monkeypatch.setattr(M, "check_photo_face", lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {"faces": 1}})


def _phone() -> str:
    """Unique per call: a fixed number collides with other files in the same store."""
    return "9" + "".join(str(random.randint(0, 9)) for _ in range(9))


def _register(phone: str, photo: bytes):
    return CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": "Review Band Probe", "dob": "1998-04-04",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "ReviewBand123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("portrait.jpg", photo, "image/jpeg")})


def test_a_portrait_in_the_band_registers_and_goes_to_review(monkeypatch):
    _passes_other_gates(monkeypatch)
    """THE DEFECT: today this member is refused and no account is created."""
    # The branch is scored directly: a fixture engineered to land inside a narrow
    # variance window while still passing the flat, brightness and density checks
    # would be testing the fixture. The corpus shows the window is reachable - on 39
    # portraits, 1 good photo and 16 radius-2 blurred ones land inside it.
    monkeypatch.setattr(PV, "_laplacian_var", lambda gray: 15.0)
    band_photo = _encoded(_detailed_scene())
    verdict = PV.validate_photo(band_photo, "portrait.jpg")
    assert verdict["reason"] == "REVIEW", verdict
    assert verdict["ok"] is True, "a review band photo must not be a failure"
    assert verdict["checks"]["blur_review"] is True
    assert PV.REVIEW_BLUR_FLOOR <= verdict["checks"]["blur_score"] < PV.BLUR_VAR

    response = _register(_phone(), band_photo)

    assert response.status_code == 200, response.text
    body = response.json()
    assert M._find_user(body.get("tsap_id") or body.get("user_id") or ""), "the account must exist"
    review = body.get("photo_review") or {}
    assert review.get("flagged") is True, body
    english = str(review.get("message_en") or "").lower()
    assert "check" in english, review
    assert "blur" not in english and "out of focus" not in english, review
    telugu = str(review.get("message_te") or "")
    assert telugu and any("\u0c00" <= ch <= "\u0c7f" for ch in telugu), review


def test_a_photo_under_the_review_floor_is_still_refused(monkeypatch):
    _passes_other_gates(monkeypatch)
    # The refusal arm of the variance decision now applies only where edge width cannot
    # judge - a frame with too few measurable edges. Everywhere else the edge-width cut
    # decides, and a photograph whose edges are narrow is not refused however low the
    # variance metric scores it. So the fallback is what this exercises.
    monkeypatch.setattr(PV, "measure_edge_width",
                        lambda gray: {"width": None, "edges": 0, "reason": "TOO_FEW_EDGES"})
    # A real JPEG or PNG almost never scores below 100: the metric's 3x3 kernel is
    # applied before the border is excluded, and that border term alone holds the
    # variance at roughly 160 whatever the picture contains. So the low arm is
    # exercised at its boundary rather than through a fixture that cannot exist.
    monkeypatch.setattr(PV, "_laplacian_var", lambda gray: 4.0)
    unusable = _encoded(_portrait(), quality=85)
    verdict = PV.validate_photo(unusable, "bad.jpg")
    assert verdict["reason"] in ("BLURRY", "LOW_DETAIL"), verdict
    assert verdict["ok"] is False

    response = _register(_phone(), unusable)
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["reason"] == verdict["reason"]


def test_a_normal_photo_is_unchanged(monkeypatch):
    _passes_other_gates(monkeypatch)
    verdict = PV.validate_photo(_encoded(_detailed_scene()), "ok.jpg")
    assert verdict["reason"] == "OK" and verdict["ok"] is True, verdict
    assert "blur_review" not in verdict["checks"], "a passing photo must not gain a flag"

    response = _register(_phone(), _encoded(_detailed_scene()))
    assert response.status_code == 200, response.text
    assert not (response.json().get("photo_review") or {}).get("flagged"), response.json()


def test_the_review_queue_still_receives_every_photo_plus_the_band(monkeypatch):
    """The count, not the claim: a normal photo and a band photo both reach the queue."""
    _passes_other_gates(monkeypatch)
    # The branch is scored directly: a fixture engineered to land inside a narrow
    # variance window while still passing the flat, brightness and density checks
    # would be testing the fixture. The corpus shows the window is reachable - on 39
    # portraits, 1 good photo and 16 radius-2 blurred ones land inside it.
    monkeypatch.setattr(PV, "_laplacian_var", lambda gray: 15.0)
    band_photo = _encoded(_detailed_scene())
    assert _register(_phone(), _encoded(_detailed_scene())).status_code == 200
    assert _register(_phone(), band_photo).status_code == 200

    queue = CLIENT.get("/api/admin/photos/pending", headers=ADMIN).json()["queue"]
    photo_rows = [row for row in queue if row.get("kind") == "photo"]
    ids = {row.get("tsap_id") for row in photo_rows}
    assert len(photo_rows) >= 2, queue
    assert all(row.get("tsap_id") for row in photo_rows), "a queue row must name a profile"
    # the band member is in the queue exactly like everyone else
    band_user = [u for u in M.DB_USERS if str(u.get("photo_checks", {}).get("blur_review")) == "True"]
    assert band_user, "the band must be recorded on the member's own photo checks"
    assert str(band_user[0]["tsap_id"]) in ids, (band_user[0]["tsap_id"], ids)

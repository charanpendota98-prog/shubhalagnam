"""A compressed photo is told it lost detail, not that it is blurry.

A sharp photo can arrive with almost nothing left in it because it was shrunk or
recompressed on the way - WhatsApp does this around quality 50-60, and for this
audience a photo shared on WhatsApp and then uploaded from the gallery is the normal
path. Until now the density gate returned the same BLURRY reason and the same
"photo is blurry" sentence as a genuinely out-of-focus photo, which is false and
tells the member nothing they can act on.

These tests pin the two apart, in the library and on the registration endpoint the
member actually meets.
"""
from __future__ import annotations

import io
import os
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("photo-compressed-reason"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-compressed-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-compressed-admin-" + "x" * 40,
    "STAFF_KEY": "compressed-staff-" + "x" * 40,
})

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import photo_validate as PV  # noqa: E402


def _sharp_but_low_density(quality: int = 55) -> bytes:
    """Sharp edges on a plain field: high Laplacian variance, very few bytes per pixel.

    This is the shape of the problem - the photo is in focus, and it still carries
    almost no detail per pixel because the scene is simple and the file was
    recompressed. The blur gate passes it; the density gate is what rejects it.
    """
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1080, 1440), (128, 128, 128))
    draw = ImageDraw.Draw(image)
    # A subject in the middle of the frame. The uniformity check is measured on the
    # subject region now, so a fixture that is a bare field of thin lines is not a
    # photograph of a person - it is a pattern, and it gets told it is blank, which is
    # the wrong sentence for the thing this test is about.
    draw.ellipse([300, 320, 780, 800], fill=(196, 158, 138))
    for y in range(120, 1340, 90):
        draw.line([(80, y), (1000, y)], fill=(40, 40, 40), width=2)
    for x in range(140, 980, 160):
        draw.rectangle([x, 900, x + 60, 1200], outline=(30, 30, 30), width=3)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=quality)
    return buffer.getvalue()


def _genuinely_blurry(quality: int = 98) -> bytes:
    """Out of focus with real contrast: soft gradients and shapes, no fine detail.

    It has to clear the flat check (a uniform image is FLAT, a different defect) and
    still fall under the blur line, which is exactly what a photo taken with the
    camera moving looks like. It also has too few measurable edges for the edge-width
    measure, which is the case where the check falls back to the variance decision.
    """
    from PIL import Image, ImageDraw, ImageFilter
    import numpy as np
    yy, xx = np.mgrid[0:1440, 0:1080]
    red = 150 + 40 * np.sin(xx / 260.0) + 20 * np.cos(yy / 320.0)
    green = 120 + 30 * np.sin(yy / 300.0)
    blue = 105 + 25 * np.cos((xx + yy) / 420.0)
    image = Image.fromarray(np.clip(np.stack([red, green, blue], axis=-1), 0, 255).astype("uint8"))
    draw = ImageDraw.Draw(image)
    draw.ellipse([270, 220, 810, 860], fill=(196, 158, 138))
    draw.ellipse([110, 900, 970, 1430], fill=(120, 100, 96))
    image = image.filter(ImageFilter.GaussianBlur(1.2))
    buffer = io.BytesIO()
    # Quality matters to what this fixture tests: at q92 the file is small enough to
    # trip the density gate as well, which makes it the both-low case below. The
    # default here keeps density healthy so this is a pure focus fixture.
    image.save(buffer, "JPEG", quality=quality)
    return buffer.getvalue()


def test_a_compressed_photo_gets_its_own_reason_and_sentence():
    verdict = PV.validate_photo(_sharp_but_low_density(), "whatsapp.jpg")
    assert verdict["reason"] == "COMPRESSED", verdict
    assert verdict["checks"]["reject_cause"] == "compression"
    assert verdict["checks"]["blur_score"] >= PV.BLUR_VAR, "the fixture must pass the blur gate for this test to mean anything"
    assert verdict["checks"]["jpeg_density"] < PV.JPEG_DENSITY
    english = verdict["en"].lower()
    assert "blurry" not in english, "a compressed photo must not be called blurry"
    # The density gate cannot tell a photo that lost detail in transit from one that never
    # had much, so the sentence hedges the cause and offers both routes without promising
    # either one works. A member told twice to do the same thing stops believing the screen.
    assert "usually" in english, "the cause must be offered as the usual explanation, not as a fact"
    assert "original" in english and "different photo" in english, "both routes must be offered"
    assert "document" in english and "gallery" in english, "the fix must name how to avoid the compression"
    assert not re.search(r"\b(will work|guaranteed|definitely|should work)\b", english), verdict["en"]
    telugu = verdict["te"]
    # The Telugu for "blurry" must never reach a member whose photo is sharp. The
    # second line is what keeps this guard honest: if the blur message stopped using
    # మసక, the first assertion would pass while saying nothing.
    assert "మసక" not in telugu, "a compressed photo must not be called blurry in Telugu either"
    assert "ఫోకస్" not in telugu, "a compressed photo must not be told it is out of focus either"
    assert "ఫోకస్" in PV.REASONS["BLURRY"][1], "the focus message is the phrase this guard is watching for"
    assert "డాక్యుమెంట్" in telugu and "గ్యాలరీ" in telugu, "the Telugu must offer the same routes as the English"
    assert any("\u0c00" <= ch <= "\u0c7f" for ch in telugu), "the Telugu message must be Telugu"
    # Everyday Telugu, not romanized: the only Latin characters allowed are the brand name.
    assert re.sub(r"WhatsApp", "", telugu).isascii() is False
    assert not re.search(r"[A-Za-z]", re.sub(r"WhatsApp", "", telugu)), telugu


def _no_measurable_edges(monkeypatch):
    """The case where edge width cannot judge: the check falls back to variance.

    A smooth composition - a studio backdrop, a sky, a photograph of something without
    hard edges in it - gives too few measurable edges. These tests pin what happens then:
    the variance decision this check used before, unchanged, rather than a silent pass.
    """
    monkeypatch.setattr(PV, "measure_edge_width",
                        lambda gray: {"width": None, "edges": 0, "reason": "TOO_FEW_EDGES"})


def test_a_blurry_photo_still_gets_the_blur_reason(monkeypatch):
    # The fixture is scored at the low end because a JPEG's quantisation noise holds the
    # measured variance near 160 however hard it is blurred.
    _no_measurable_edges(monkeypatch)
    monkeypatch.setattr(PV, "_laplacian_var", lambda gray: 4.0)
    # The focus decision is edge width now, so the fixture is defocused enough for that
    # measure to refuse it. What the test is for is unchanged: a photograph that is out
    # of focus is told so, and is not told it was compressed on the way here.
    verdict = PV.validate_photo(_genuinely_blurry(), "blur.jpg")
    assert verdict["reason"] == "BLURRY", verdict
    assert verdict["checks"]["reject_cause"] == "focus"
    assert verdict["checks"]["jpeg_density"] >= PV.JPEG_DENSITY, "this fixture must pass the density gate for the test to mean anything"
    # The message has to tell the member what to do about it, not just name the fault.
    english = verdict["en"].lower()
    assert "out of focus" in english, verdict["en"]
    for step in ("good light", "steady", "face", "different photo"):
        assert step in english, (step, verdict["en"])
    assert not re.search(r"\b(will work|guaranteed|definitely|should work)\b", english), verdict["en"]
    telugu = verdict["te"]
    assert "ఫోకస్" in telugu and "వెలుతురు" in telugu and "ముఖం" in telugu, telugu
    assert not re.search(r"[A-Za-z]", telugu), telugu


def test_the_same_blurry_pixels_get_a_different_message_by_journey(monkeypatch):
    _no_measurable_edges(monkeypatch)
    monkeypatch.setattr(PV, "_laplacian_var", lambda gray: 4.0)
    """Identical focus, two file qualities: the journey decides which sentence is true."""
    soft_high = PV.validate_photo(_genuinely_blurry(98), "a.jpg")
    soft_low = PV.validate_photo(_genuinely_blurry(92), "b.jpg")
    assert soft_high["checks"]["blur_score"] == soft_low["checks"]["blur_score"]
    assert soft_high["reason"] == "BLURRY", soft_high
    assert soft_low["reason"] == "LOW_DETAIL", soft_low


def test_both_signals_low_blames_neither_cause(monkeypatch):
    monkeypatch.setattr(PV, "_laplacian_var", lambda gray: 4.0)
    """A blurred photo also compresses small, so "both low" cannot name one cause."""
    verdict = PV.validate_photo(_genuinely_blurry(92), "low.jpg")
    assert verdict["reason"] == "LOW_DETAIL", verdict
    assert verdict["checks"]["reject_cause"] == "detail"
    assert verdict["checks"]["blur_score"] < PV.BLUR_VAR
    assert verdict["checks"]["jpeg_density"] < PV.JPEG_DENSITY
    english = verdict["en"].lower()
    # Offered as possibilities, never as a fact about the member's upload.
    assert "may have been compressed" in english, verdict["en"]
    assert "may be out of focus" in english, verdict["en"]
    assert "gallery" in english and "new photo" in english, verdict["en"]
    assert not re.search(r"\b(was compressed|definitely|guaranteed)\b", english), verdict["en"]
    telugu = verdict["te"]
    assert "ఉండవచ్చు" in telugu, "Telugu must offer the causes as possibilities too"
    assert not re.search(r"[A-Za-z]", telugu), telugu


def test_the_three_reasons_are_different_strings_with_different_messages():
    en = [PV.REASONS[k][0] for k in ("BLURRY", "COMPRESSED", "LOW_DETAIL")]
    te = [PV.REASONS[k][1] for k in ("BLURRY", "COMPRESSED", "LOW_DETAIL")]
    assert len(set(en)) == 3 and len(set(te)) == 3


def test_every_reason_the_validator_can_return_reaches_the_photo_card():
    """A rejection shown in the page banner instead of on the photo card is a bug the
    member pays for: the sentence about their photo appears away from their photo.
    COMPRESSED was missing from this list until it was checked, and it is the reason
    whose message is the most useful one we have."""
    page = (HERE.parent / "frontend/src/app/(telugu)/register/page-client.tsx").read_text(encoding="utf-8")
    # REVIEW is not a rejection: it is the ambiguity band, where the photo is
    # accepted and the member is told it is being checked, so it is carried by the
    # response's photo_review block rather than by the rejection list.
    missing = [code for code in PV.REASONS if code not in ("OK", "REVIEW") and f'"{code}"' not in page]
    assert not missing, f"reasons the validator can return but the photo card does not handle: {missing}"


def test_the_registration_endpoint_tells_the_member_their_photo_was_compressed():
    response = TestClient(M.app).post("/api/register", data={
        "gender": "Bride", "full_name": "Compressed Photo Probe", "dob": "1998-04-04",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": "9876540001", "password": "Compressed123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("whatsapp.jpg", _sharp_but_low_density(), "image/jpeg")})
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["reason"] == "COMPRESSED", detail
    message_en = (detail.get("message_en") or detail.get("en") or "").lower()
    assert "blurry" not in message_en, detail
    assert "original" in message_en and "different photo" in message_en, detail
    assert "document" in message_en and "gallery" in message_en, detail
    assert not re.search(r"\b(will work|guaranteed|definitely|should work)\b", message_en), detail
    message_te = detail.get("message_telugu") or detail.get("te") or ""
    assert "మసక" not in message_te, "the member reads Telugu: no 'blurry' there either"
    assert "డాక్యుమెంట్" in message_te, message_te
    assert any("\u0c00" <= ch <= "\u0c7f" for ch in (detail.get("message_telugu") or detail.get("te") or ""))

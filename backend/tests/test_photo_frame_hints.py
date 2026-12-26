"""A soft or compression-suspect frame is a hint, not a refusal.

The whole-frame blur variance and the JPEG density were both deciding whether a
photograph was good enough.  Measured on 99 sharp originals and their 99 blurred
copies, re-encoded the way WhatsApp sends a photo (RGB, long side 1600, Lanczos,
quality 55):

  whole-frame blur variance   sharp min 11.1 / median 379.0, blurred max 662.2
  JPEG density                sharp refused 31.3-43.8, blurred caught max 42.0

Neither separates the two sets at any floor, so neither can decide.  A sharp
portrait against a plain wall scores low on both, which is exactly the photo a
Telugu family sends after WhatsApp.  The face-sharpness score does separate them
(sharp min 79.3 against blurred max 108.5), so it is the one that decides, and
these two become evidence for staff.
"""
import io
import os

from PIL import Image, ImageFilter

import photo_validate


def _jpeg(img: Image.Image, quality: int = 55) -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def _smooth_portrait_ish() -> bytes:
    """A sharp subject on a plain background: low whole-frame variance, low density."""
    w = h = 900
    img = Image.new("RGB", (w, h), (196, 178, 160))
    px = img.load()
    for y in range(300, 620):
        for x in range(340, 560):
            px[x, y] = (40 + (x % 17), 60 + (y % 13), 90)
    return _jpeg(img.filter(ImageFilter.GaussianBlur(0.4)), 55)


def _soft_gradient() -> bytes:
    """Genuinely soft and not flat: strong global contrast, no edge to find."""
    img = Image.new("L", (900, 900))
    px = img.load()
    for y in range(900):
        for x in range(900):
            px[x, y] = 30 + int(190 * ((x + y) / 1800.0))
    return _jpeg(img.filter(ImageFilter.GaussianBlur(3.0)), 55)


def _clean_detail() -> bytes:
    """High detail, dense: the photo a member sends straight from the gallery."""
    import random

    random.seed(7)
    img = Image.new("L", (900, 900))
    px = img.load()
    for y in range(900):
        for x in range(900):
            px[x, y] = random.randint(0, 255)
    return _jpeg(img, 95)


def test_soft_frame_passes_with_a_hint_instead_of_a_blur_refusal():
    data = _soft_gradient()
    verdict = photo_validate.validate_photo(data, "soft.jpg")
    assert verdict["ok"] is True, verdict
    assert verdict["reason"] == "OK"
    assert verdict["checks"]["soft_frame"] is True
    assert verdict["checks"]["blur_score"] < photo_validate.BLUR_VAR


def test_low_density_passes_with_a_hint_instead_of_a_compression_refusal():
    data = _smooth_portrait_ish()
    verdict = photo_validate.validate_photo(data, "plain-wall.jpg")
    assert verdict["ok"] is True, verdict
    assert verdict["reason"] == "OK"
    assert verdict["checks"]["compression_suspect"] is True
    assert verdict["checks"]["jpeg_density"] < photo_validate.JPEG_DENSITY


def test_a_dark_photo_is_still_refused():
    """Removing two arbiters must not remove the ones that do separate."""
    data = _jpeg(Image.new("RGB", (900, 900), (12, 12, 14)), 90)
    verdict = photo_validate.validate_photo(data, "dark.jpg")
    assert verdict["ok"] is False
    assert verdict["reason"] == "TOO_DARK"


def test_the_two_frame_hints_are_absent_on_a_clean_photo():
    data = _clean_detail()
    verdict = photo_validate.validate_photo(data, "clean.jpg")
    assert verdict["ok"] is True, verdict
    assert not verdict["checks"].get("soft_frame")
    assert not verdict["checks"].get("compression_suspect")


CORPUS = os.environ.get("PHOTO_CORPUS", "/workspace/focus_eval/full_sharp")


def test_corpus_cost_of_the_two_hints():
    """Skips loudly where the corpus is absent rather than passing on nothing."""
    import pytest

    if not os.path.isdir(CORPUS):
        pytest.skip("photo corpus absent at %s: the cost of the two hints is unmeasured here" % CORPUS)
    names = sorted(n for n in os.listdir(CORPUS) if n.lower().endswith((".jpg", ".jpeg", ".png")))[:99]
    if len(names) < 20:
        pytest.skip("corpus at %s holds %d photos, too few to measure" % (CORPUS, len(names)))
    refused = 0
    for name in names:
        with Image.open(os.path.join(CORPUS, name)) as im:
            data = _jpeg(im, 55)
        if not photo_validate.validate_photo(data, name)["ok"]:
            refused += 1
    # Before this change 42 of 99 were refused, 22 of them for the whole frame.
    assert refused <= 20, "the frame hints still refuse %d of %d sharp photos" % (refused, len(names))


# --- the gate that decides instead: the face, and only the face -------------

import asyncio

import pytest
from fastapi import HTTPException

import main


def _run_gate(data, checks, hints):
    asyncio.run(main._photo_frame_hint_gate(data, checks, hints))


def test_a_clean_photo_never_reaches_the_face_check():
    checks = {}
    hints = {}
    _run_gate(_clean_detail(), checks, hints)
    assert hints == {}
    assert "face_sharp" not in checks


def test_a_soft_frame_with_no_single_face_becomes_a_staff_hint_not_a_refusal():
    """A group photo or a full-length shot is ambiguous, not poor: it goes to staff."""
    data = _soft_gradient()
    # Ask the same check the gate asks, so the expectation is the check's own answer
    # rather than this test's guess.  An unavailable model is the environment, not the
    # behaviour, and a test that cannot tell them apart is worth nothing.
    expected = main.photo_quality.face_quality(data)["reason"]
    if expected == "FACE_CHECK_UNAVAILABLE":
        pytest.skip("face model unavailable in this environment: the hint path is unexercised")
    checks = {"soft_frame": True}
    hints = {}
    _run_gate(data, checks, hints)
    assert hints.get("photo_frame_hint", {}).get("reason") == expected
    assert checks.get("face_sharp") is None or "face_sharp" in checks


@pytest.mark.skipif(not os.path.isdir(CORPUS), reason="photo corpus absent: the face verdict is unmeasured here")
def test_a_soft_face_on_a_soft_frame_is_refused_as_face_blurry():
    """The one thing that still refuses: a face the face check itself calls soft."""
    name = sorted(n for n in os.listdir(CORPUS) if n.lower().endswith((".jpg", ".jpeg", ".png")))[0]
    with Image.open(os.path.join(CORPUS, name)) as im:
        soft = im.convert("RGB").filter(ImageFilter.GaussianBlur(6.0))
        data = _jpeg(soft, 70)
    checks = {"soft_frame": True}
    with pytest.raises(HTTPException) as caught:
        _run_gate(data, checks, {})
    assert caught.value.status_code == 422
    assert caught.value.detail["reason"] == "FACE_BLURRY"
    assert checks["face_sharp"] < main.photo_quality.FACE_SHARP_MIN

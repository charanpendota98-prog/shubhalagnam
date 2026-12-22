"""LOW_RES copy must name the exact threshold used on each upload path."""
from __future__ import annotations

import io
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import photo_validate as PV  # noqa: E402


def _detailed_jpeg(width: int, height: int) -> bytes:
    """Build a deterministic, detailed image that clears quality checks if allowed."""
    from PIL import Image
    rng = random.Random(27)
    image = Image.new("RGB", (width, height))
    image.putdata([(rng.randrange(40, 210), rng.randrange(40, 210), rng.randrange(40, 210))
                   for _ in range(width * height)])
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=92)
    return buffer.getvalue()


def test_registration_low_resolution_message_uses_350_in_both_locales():
    verdict = PV.validate_photo(_detailed_jpeg(320, 400), "small.jpg")
    assert verdict["reason"] == "LOW_RES", verdict
    assert "350 pixels" in verdict["en"], verdict["en"]
    assert "350 పిక్సెల్‌లు" in verdict["te"], verdict["te"]


def test_selfie_low_resolution_message_uses_300_in_both_locales():
    too_small = PV.validate_photo(_detailed_jpeg(299, 400), "small-selfie.jpg", selfie=True)
    assert too_small["reason"] == "LOW_RES", too_small
    assert "300 pixels" in too_small["en"], too_small["en"]
    assert "300 పిక్సెల్‌లు" in too_small["te"], too_small["te"]


def test_320_pixel_selfie_is_not_refused_by_the_350_pixel_registration_gate():
    verdict = PV.validate_photo(_detailed_jpeg(320, 400), "selfie.jpg", selfie=True)
    assert verdict["reason"] != "LOW_RES", verdict

"""A small photo is small, not damaged - and a damaged file still says damaged.

A file under MIN_BYTES (4 KB) used to be refused with a message that called it empty
or corrupt. A 3 KB photograph is neither: it is a small image, and the member was told
something untrue about their own photo with nothing to do about it. That is the same
defect as calling a WhatsApp-compressed photo blurry.

The old wording is described here rather than quoted, deliberately: the copy sweep
counts a test file that quotes a removed string as a pin on that copy, and this test
exists to assert the opposite - that no empty-or-corrupt claim reaches a member.

The fix is the message plus the ORDER, not the constant: the byte floor is still
4 KB, and it is now reported after the resolution floor, because a file under 4 KB
is almost always also under 350 pixels on its shorter side and the resolution
message is the one the member can act on.

Four properties, each one the fix could plausibly break:
  * a valid small image is refused with a message that says neither empty nor
    corrupt, in either language, and states the 4 KB minimum;
  * a valid image that is small in BYTES and small in PIXELS gets the resolution
    message, not the byte message, because that is the actionable one;
  * a genuinely unreadable file still says damaged or corrupt, in both languages;
  * an ordinary photo is untouched by the reorder.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import pytest  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import photo_validate as PV  # noqa: E402


def _small_valid(width: int, height: int) -> bytes:
    """A real, decodable JPEG that happens to be under MIN_BYTES."""
    image = Image.new("RGB", (width, height), (150, 150, 150))
    ImageDraw.Draw(image).ellipse([width * 0.3, height * 0.3, width * 0.7, height * 0.7],
                                  fill=(200, 180, 160))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=20, optimize=True)
    return buffer.getvalue()


def _ordinary_photo() -> bytes:
    """A detailed picture: 4px block noise survives the JPEG and reads as sharp."""
    import random
    random.seed(5)
    width, height = 800, 1000
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    noise = [[random.randint(-45, 45) for _ in range(0, width, 4)] for _ in range(0, height, 4)]
    for y in range(height):
        row = noise[y // 4]
        for x in range(width):
            n = row[x // 4]
            pixels[x, y] = (max(0, min(235, 20 + ((x * 3 + y) % 190) + n)),
                            max(0, min(235, 20 + ((x + y * 2) % 190) + n)),
                            max(0, min(235, 20 + ((x * 2 - y) % 190) + n)))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=88)
    return buffer.getvalue()


def test_a_valid_small_image_is_not_called_empty_or_corrupt():
    data = _small_valid(400, 400)
    assert len(data) < PV.MIN_BYTES, "the fixture must be under the byte floor to test it"
    verdict = PV.validate_photo(data, "small.jpg")
    assert verdict["reason"] == "TOO_SMALL_FILE", verdict
    english, telugu = verdict["en"].lower(), verdict["te"]
    assert "empty" not in english and "corrupt" not in english, verdict["en"]
    assert "ఖాళీ" not in telugu and "పాడై" not in telugu, verdict["te"]
    assert "4 KB" in verdict["en"] and "4 KB" in verdict["te"], "the minimum must be stated"


def test_a_small_pixel_photo_gets_the_resolution_message_not_the_byte_message():
    data = _small_valid(60, 60)
    assert len(data) < PV.MIN_BYTES
    verdict = PV.validate_photo(data, "tiny.jpg")
    assert verdict["reason"] == "LOW_RES", verdict
    assert "350" in verdict["en"], "the resolution message states the minimum it wants"
    assert "350" in verdict["te"]


def test_a_damaged_file_still_says_damaged():
    verdict = PV.validate_photo(b"not actually a jpeg", "broken.jpg")
    assert verdict["reason"] == "BAD_FORMAT", verdict
    english, telugu = verdict["en"].lower(), verdict["te"]
    assert "damaged" in english or "corrupt" in english, verdict["en"]
    assert "పాడై" in telugu, verdict["te"]


def test_an_ordinary_photo_is_untouched_by_the_reorder():
    verdict = PV.validate_photo(_ordinary_photo(), "photo.jpg")
    assert verdict["reason"] in ("OK", "REVIEW"), verdict

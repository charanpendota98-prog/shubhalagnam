"""Brightness and glare are measured on the subject, not on the frame.

Both checks used to read the whole frame, which is the same defect the blur score
had: a frame statistic standing in for a judgement about the person. A sharp
portrait on snow was refused as GLARE (16.2% near-white pixels, every one of them
snow) and a studio portrait on a dark backdrop was refused as TOO_DARK (frame mean
39.5, face correctly lit). Two of 39 real portraits were turned away for their
background.

These tests pin BOTH directions, because a subject-measured check that refuses
nothing is worse than one that refuses the wrong thing: the wrong refusal is
visible and the vacuous one is not.

  * a bright background does not read as glare;
  * a dark background does not read as an underexposed face;
  * a blown-out patch ON the face is still glare;
  * a face that is genuinely too dark is still too dark, however bright the rest;
  * a photo with no face box uses the middle of the frame and still measures.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

import photo_validate as PV  # noqa: E402

W, H = 1080, 1440


def _portrait(background: int, face: int, scale: float = 1.0) -> Image.Image:
    """A portrait-shaped frame: textured background, shoulders, and a lit face.

    scale shrinks or grows the subject so each test can put the subject where the
    case it describes puts it: filling the middle for a snow or flash photo, small
    against a studio backdrop for the dark-background case.
    """
    image = Image.new("RGB", (W, H), (background, background, background))
    draw = ImageDraw.Draw(image)
    for y in range(0, H, 7):
        shade = max(0, min(255, background + (y % 21) - 10))
        draw.line([(0, y), (W, y - 30)], fill=(shade, shade, shade), width=3)

    cx, cy = W // 2, 520
    fw, fh = int(600 * scale), int(780 * scale)
    draw.ellipse([cx - int(500 * scale), cy + int(300 * scale), cx + int(500 * scale), cy + int(1180 * scale)],
                 fill=(70, 80, 120))                                     # shoulders
    for x in range(cx - int(480 * scale), cx + int(470 * scale), 24):
        draw.line([(x, cy + int(340 * scale)), (x + 22, cy + int(880 * scale))], fill=(55, 65, 100), width=3)
    face_box = (cx - fw // 2, cy - fh // 2, cx + fw // 2, cy + fh // 2)
    draw.ellipse(face_box, fill=(face, int(face * 0.84), int(face * 0.74)))
    for i in range(30):                                                  # face shading
        draw.ellipse([face_box[0] + 20 + i, face_box[1] + 20 + i, face_box[2] - 20 - i, face_box[3] - 20 - i],
                     outline=(max(0, face - i), max(0, int(face * 0.84) - i // 2), max(0, int(face * 0.74) - i // 3)))
    for dx in (-120, 120):                                               # eyes
        ex = cx + int(dx * scale)
        draw.ellipse([ex - int(40 * scale), cy - int(100 * scale), ex + int(40 * scale), cy - int(30 * scale)],
                     fill=(248, 248, 248))
        draw.ellipse([ex - int(16 * scale), cy - int(78 * scale), ex + int(16 * scale), cy - int(42 * scale)],
                     fill=(45, 35, 30))
    draw.arc([cx - int(150 * scale), cy + int(80 * scale), cx + int(150 * scale), cy + int(180 * scale)],
             20, 160, fill=(150, 70, 70), width=8)
    for i in range(0, int(560 * scale), 3):                              # hair
        draw.line([(face_box[0] + i, face_box[1] - i // 10), (face_box[0] + 40 + i, face_box[1] + 90)],
                  fill=(40, 32, 26), width=1)
    return image


def _jpeg(image: Image.Image, quality: int = 92) -> bytes:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def test_a_bright_background_does_not_read_as_glare():
    """Snow, a white wall, a bright sky: the frame is near-white, the face is not."""
    image = _portrait(background=252, face=150)
    verdict = PV.validate_photo(_jpeg(image), "snow.jpg")
    assert verdict["reason"] == "OK", verdict
    assert verdict["checks"]["glare_pct"] < PV.GLARE_PCT


def test_a_dark_background_does_not_read_as_an_underexposed_face():
    """A studio backdrop: the frame mean is under the floor, the face is lit."""
    image = _portrait(background=20, face=170, scale=0.45)
    verdict = PV.validate_photo(_jpeg(image), "studio.jpg")
    assert verdict["reason"] == "OK", verdict
    assert verdict["checks"]["frame_brightness"] < PV.DARK_MEAN, "the frame must be dark for this test to mean anything"
    assert verdict["checks"]["brightness"] > PV.DARK_MEAN, "the face must be the thing that keeps it alive"


def test_a_blown_out_patch_on_the_face_is_still_glare():
    """Flash on a face, a reflection in glasses, a screen held up: glare ON the subject."""
    image = _portrait(background=110, face=150)
    draw = ImageDraw.Draw(image)
    # a specular blowout covering about a third of the face
    draw.ellipse([300, 240, 780, 720], fill=(255, 255, 255))
    verdict = PV.validate_photo(_jpeg(image), "flash.jpg")
    assert verdict["reason"] == "GLARE", verdict
    assert verdict["checks"]["glare_pct"] > PV.GLARE_PCT


def test_a_face_that_is_really_too_dark_is_still_refused():
    """A bright background cannot rescue an unlit face."""
    image = _portrait(background=210, face=18, scale=1.25)
    verdict = PV.validate_photo(_jpeg(image), "darkface.jpg")
    assert verdict["reason"] == "TOO_DARK", verdict
    assert verdict["checks"]["brightness"] < PV.DARK_MEAN
    assert verdict["checks"]["frame_brightness"] > PV.DARK_MEAN, "the frame must be bright for this test to mean anything"


def test_no_face_box_still_measures_the_middle_of_the_frame():
    """The fallback: no face box, so the subject region is the middle of the frame."""
    image = _portrait(background=252, face=150)
    gray = image.convert("L")
    region = PV._subject_region(gray)
    assert region.size[0] < W and region.size[1] < H, "the subject region must be smaller than the frame"
    assert abs(region.size[0] - int(W * PV.SUBJECT_SIDE)) <= 1


def test_a_face_box_is_honoured_when_one_is_given():
    """A caller that knows where the face is gets that region, expanded around it."""
    image = _portrait(background=252, face=150)
    gray = image.convert("L")
    region = PV._subject_region(gray, (330, 180, 420, 600))
    assert region.size[0] < W and region.size[1] < H
    # centred on the face rather than on the frame
    whole = PV._subject_region(gray)
    assert region.size != whole.size or region.tobytes() != whole.tobytes()

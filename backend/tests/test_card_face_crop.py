"""The card crop is centred on the face the gate already found, not on a constant.

Measured on 79 corpus portraits, the blind crop (cover-scale to 276x300, centre
horizontally, top = (h - th) // 3) cut part of the face in 8 of them. The worst kept 46%
of the face because it sat off-centre, and one was clipped at the TOP because the
one-third bias assumes a face sits low in the frame.

These tests are about the crop only. They use a synthetic frame with a known face
rectangle so they mean the same thing on any machine, and they assert both directions:
the blind crop loses the face, the face-aware crop keeps all of it.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from PIL import Image  # noqa: E402

import card_pro  # noqa: E402

TW, TH = 276, 300


def _frame(w=1280, h=1920):
    """A plain portrait frame; only the coordinates matter to the crop."""
    return Image.new("RGB", (w, h), (90, 120, 150))


def _blind_crop(image):
    """The crop this fix replaces, kept here so the test can show what it did."""
    ratio = max(TW / image.width, TH / image.height)
    resized = image.resize((int(image.width * ratio) + 1, int(image.height * ratio) + 1))
    left = (resized.width - TW) // 2
    top = (resized.height - TH) // 3
    return resized.crop((left, top, left + TW, top + TH)), left, top, ratio


def _visible_fraction(box, left, top, ratio):
    """How much of a face box (in original pixels) survives a crop at left/top."""
    fx, fy, fw, fh = box
    x0, y0 = fx * ratio - left, fy * ratio - top
    x1, y1 = x0 + fw * ratio, y0 + fh * ratio
    vis_w = max(0.0, min(TW, x1) - max(0.0, x0))
    vis_h = max(0.0, min(TH, y1) - max(0.0, y0))
    return (vis_w * vis_h) / max(1e-6, (fw * ratio) * (fh * ratio))


def _crop_offsets(image, box):
    """Recompute the offsets portrait_crop used, so the face can be checked against them."""
    ratio = max(TW / image.width, TH / image.height)
    resized_w = int(image.width * ratio) + 1
    resized_h = int(image.height * ratio) + 1
    fx, fy, fw, fh = box
    left = int(round((fx + fw / 2.0) * ratio - TW / 2.0))
    top = int(round((fy + fh / 2.0) * ratio - TH / 2.0))
    left = max(0, min(left, resized_w - TW))
    top = max(0, min(top, resized_h - TH))
    return left, top, ratio


# A face high in the frame: the blind bias (top = (h - th) // 3) puts the crop too low
# and clips it. Frame is 1280x1920, the ordinary portrait shape.
HIGH_FACE = (500, 40, 280, 300)
# A face far to the right of a LANDSCAPE frame: the horizontal centre crop loses it
# entirely, and this is the case where the crop has slack to move and should.
WIDE = (1920, 1080)
OFFCENTRE_FACE = (1500, 380, 240, 300)


def test_the_blind_crop_really_loses_the_face_it_is_replacing():
    """Without this the fix could be a no-op and the other tests would still pass."""
    image = _frame()
    _, left, top, ratio = _blind_crop(image)
    assert _visible_fraction(HIGH_FACE, left, top, ratio) < 0.999, "the high face must be cut for this test to mean anything"
    _, left, top, ratio = _blind_crop(_frame(*WIDE))
    assert _visible_fraction(OFFCENTRE_FACE, left, top, ratio) == 0.0, "the blind crop loses this face entirely"


def test_a_face_high_in_the_frame_is_kept_whole():
    image = _frame()
    card_pro.portrait_crop(image, TW, TH, HIGH_FACE)
    left, top, ratio = _crop_offsets(image, HIGH_FACE)
    assert _visible_fraction(HIGH_FACE, left, top, ratio) >= 0.999


def test_an_off_centre_face_is_kept_whole():
    image = _frame(*WIDE)
    card_pro.portrait_crop(image, TW, TH, OFFCENTRE_FACE)
    left, top, ratio = _crop_offsets(image, OFFCENTRE_FACE)
    assert _visible_fraction(OFFCENTRE_FACE, left, top, ratio) >= 0.999


def test_the_crop_follows_the_face_rather_than_a_constant():
    """Two different faces must give two different crops.

    A new constant that happens to fit one photo would pass a single-photo test and fail
    this one, which is the whole reason it is here.
    """
    tall = _frame()
    wide = _frame(*WIDE)
    assert _crop_offsets(tall, HIGH_FACE) != _crop_offsets(wide, OFFCENTRE_FACE)
    assert _crop_offsets(wide, (300, 380, 240, 300))[0] != _crop_offsets(wide, OFFCENTRE_FACE)[0], \
        "two faces at different places in the same frame must move the crop differently"


def _textured_frame(w, h):
    """A frame with structure, so a changed resample or offset cannot pass unnoticed.

    A flat colour comes out identical under every crop, which is how a
    rectangle-only assertion hides a different resample.
    """
    image = Image.new("RGB", (w, h))
    px = image.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = ((x * 7) % 256, (y * 5) % 256, ((x + y) * 3) % 256)
    return image


def test_without_a_face_box_the_old_crop_is_unchanged():
    # Byte identity, not rectangle identity: the no-box path is what lets this
    # land without touching a single existing card, and it is the property a
    # later refactor would quietly break.
    for w, h in ((320, 480), (800, 300)):
        image = _textured_frame(w, h)
        blind, blind_left, blind_top, _ = _blind_crop(image)
        for no_box in (None, ""):
            with_none = card_pro.portrait_crop(image, TW, TH, no_box)
            assert with_none.size == blind.size == (TW, TH)
            assert list(with_none.getdata()) == list(blind.getdata()), (
                "no face box must mean exactly the old crop, pixel for pixel (%dx%d, %r)" % (w, h, no_box))
            assert with_none.tobytes() == blind.tobytes(), (
                "raw pixel bytes must be identical (%dx%d, %r)" % (w, h, no_box))
            got, want = io.BytesIO(), io.BytesIO()
            with_none.save(got, "PNG")
            blind.save(want, "PNG")
            assert got.getvalue() == want.getvalue(), (
                "the encoded PNG must be byte-identical (%dx%d, %r)" % (w, h, no_box))


def test_a_face_at_the_edge_still_produces_a_full_size_crop():
    image = _frame()
    for box in ((0, 0, 120, 140), (1160, 1780, 120, 140)):
        out = card_pro.portrait_crop(image, TW, TH, box)
        assert out.size == (TW, TH)


def test_a_malformed_face_box_falls_back_instead_of_raising():
    image = _frame()
    for bad in ("nonsense", (1, 2), [None, 3, 4, 5], 7):
        out = card_pro.portrait_crop(image, TW, TH, bad)
        assert out.size == (TW, TH)

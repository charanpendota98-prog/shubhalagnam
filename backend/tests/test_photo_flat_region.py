"""FLAT is measured on the subject region, not on the whole frame.

A plain background is not a blank photo. The whole-frame contrast test refused a
sharp, well-lit portrait taken against a whitewashed wall or a studio backdrop,
because the wall contributes no variance and the person is too small a share of the
frame to lift the average above the floor. That is the photograph a member pays a
photographer for, and this site refuses it.

Both directions are asserted here, and each test also asserts the premise that makes
it meaningful: a case that would pass whatever the code did is not evidence. The
plain-wall test states that the FRAME statistic alone is below the floor, so it can
only pass because the region changed; the gradient test states that the frame
statistic is ABOVE the floor, so it can only pass because the region caught
something the frame did not.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from PIL import Image, ImageDraw  # noqa: E402

import photo_validate as PV  # noqa: E402

W, H = 900, 1200


def _jpeg(image: Image.Image, quality: int = 88) -> bytes:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=quality)
    return buffer.getvalue()


def _plain_wall_portrait(wall=(200, 196, 190)) -> Image.Image:
    """A sharp person in front of a smooth wall with only faint texture."""
    image = Image.new("RGB", (W, H), wall)
    draw = ImageDraw.Draw(image)
    for y in range(0, H, 9):
        draw.line([(0, y), (W, y)], fill=(wall[0] - 4, wall[1] - 4, wall[2] - 4), width=2)
    draw.ellipse([W * 0.30, H * 0.18, W * 0.70, H * 0.58], fill=(190, 160, 140))
    return image


def _uniform(mean: int = 128, gradient: int = 0, vignette: int = 0) -> Image.Image:
    image = Image.new("RGB", (W, H), (mean, mean, mean))
    draw = ImageDraw.Draw(image)
    if gradient:
        for y in range(H):
            value = max(0, min(255, mean + int(gradient * (y / H - 0.5) * 2)))
            draw.line([(0, y), (W, y)], fill=(value, value, value))
    for i in range(vignette):
        shade = mean - (12 - i)
        draw.rectangle([i, i, W - 1 - i, H - 1 - i], outline=(shade, shade, shade))
    return image


# ── must be ACCEPTED ───────────────────────────────────────────────────────────

def test_a_sharp_person_against_a_plain_wall_is_not_refused_as_blank():
    """The defect this commit fixes: FLAT used to fire on a plain background.

    Whether the photograph is accepted outright is a separate question - the focus
    decision is still the variance metric at this commit - so this asserts the reason
    it is no longer refused for, and a later commit in this branch asserts acceptance.
    """
    verdict = PV.validate_photo(_jpeg(_plain_wall_portrait()), "plain-wall.jpg")
    assert verdict["checks"]["contrast_std"] < PV.FLAT_STD, (
        "premise: the frame statistic must be below the floor, or this test proves nothing",
        verdict["checks"])
    assert verdict["checks"]["subject_contrast_std"] >= PV.FLAT_STD, verdict["checks"]
    assert verdict["reason"] != "FLAT", ("a sharp portrait against a plain wall was called blank", verdict["checks"])


def test_the_subject_statistic_is_reported_alongside_the_frame_one():
    checks = PV.validate_photo(_jpeg(_plain_wall_portrait()), "plain-wall.jpg")["checks"]
    assert "contrast_std" in checks and "subject_contrast_std" in checks, checks


# ── must still be REFUSED ──────────────────────────────────────────────────────

def test_a_uniform_upload_is_still_refused_as_flat():
    for mean in (90, 128, 200):
        verdict = PV.validate_photo(_jpeg(_uniform(mean)), "blank-%d.jpg" % mean)
        assert not verdict["ok"], ("a blank upload was accepted", mean, verdict["checks"])
        assert verdict["reason"] in ("FLAT", "TOO_BRIGHT"), verdict["reason"]


def test_a_blank_upload_with_a_lighting_gradient_is_refused_as_flat():
    """The frame statistic is ABOVE the floor here, so the old check accepted it."""
    verdict = PV.validate_photo(_jpeg(_uniform(128, gradient=20)), "blank-gradient.jpg")
    assert verdict["checks"]["contrast_std"] >= PV.FLAT_STD, (
        "premise: the frame statistic must clear the floor, so this can only be caught on the region",
        verdict["checks"])
    assert not verdict["ok"], ("a blank upload with a gradient was accepted", verdict["checks"])
    assert verdict["reason"] == "FLAT", verdict["reason"]


def test_a_vignetted_blank_is_refused_as_flat():
    verdict = PV.validate_photo(_jpeg(_uniform(128, vignette=12)), "blank-vignette.jpg")
    assert not verdict["ok"], verdict["checks"]
    assert verdict["reason"] == "FLAT", verdict["reason"]


# ── the face box is honoured when a caller supplies one ────────────────────────

def test_a_face_box_over_the_person_is_used():
    image = _plain_wall_portrait()
    box = (int(W * 0.30), int(H * 0.18), int(W * 0.40), int(H * 0.40))  # x, y, w, h
    verdict = PV.validate_photo(_jpeg(image), "plain-wall.jpg", face_box=box)
    assert verdict["reason"] != "FLAT", (verdict["reason"], verdict["checks"])


def test_a_face_box_over_the_empty_wall_still_refuses_as_flat():
    """Proves the box is used: with the default region this photo passes."""
    image = _plain_wall_portrait()
    wall_box = (int(W * 0.02), int(H * 0.80), int(W * 0.30), int(H * 0.15))
    default = PV.validate_photo(_jpeg(image), "plain-wall.jpg")
    boxed = PV.validate_photo(_jpeg(image), "plain-wall.jpg", face_box=wall_box)
    assert default["reason"] != "FLAT", ("premise: the default region does not call this blank", default["checks"])
    assert not boxed["ok"], ("a box over the empty wall was accepted", boxed["checks"])
    assert boxed["reason"] == "FLAT", boxed["reason"]

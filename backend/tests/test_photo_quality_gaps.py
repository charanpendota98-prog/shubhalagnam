"""Failing-first tests for checklist items P5, P7, P10. Disposable synthetic images only."""
import io
from pathlib import Path
import pytest
from PIL import Image, ImageFilter

PORTRAIT = (Path(__file__).parent / "fixtures/nasa-astronaut.jpg").read_bytes()


def _jpeg(im):
    b = io.BytesIO(); im.save(b, format="JPEG", quality=92); return b.getvalue()


def _blur_face_only():
    """Sharp portrait with the centre (face area) heavily blurred."""
    im = Image.open(io.BytesIO(PORTRAIT)).convert("RGB")
    w, h = im.size
    box = (int(w * .29), int(h * .08), int(w * .59), int(h * .40))
    im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(1.5)), box)
    return _jpeg(im)


def _tiny_face():
    """Portrait shrunk into a small corner of a large flat-textured canvas."""
    base = Image.open(io.BytesIO(PORTRAIT)).convert("RGB")
    canvas = Image.new("RGB", (1000, 1000), (90, 120, 150))
    small = base.resize((256, 256))
    canvas.paste(small, (739, 739))
    return _jpeg(canvas)


def test_p5_sharp_portrait_face_sharpness_ok():
    import photo_quality as Q
    assert Q.face_sharpness(PORTRAIT)["ok"]


def test_p5_blurred_face_with_sharp_background_rejected():
    import photo_quality as Q
    v = Q.face_sharpness(_blur_face_only())
    assert not v["ok"] and v["reason"] == "FACE_BLURRY"
    assert v["en"] and v["te"]


def test_p7_tiny_face_rejected():
    import photo_quality as Q
    v = Q.face_box_ok(_tiny_face())
    assert not v["ok"] and v["reason"] == "FACE_TOO_SMALL"


def test_p7_normal_portrait_face_size_ok():
    import photo_quality as Q
    assert Q.face_box_ok(PORTRAIT)["ok"]


def test_p10_same_photo_reencoded_is_duplicate():
    import photo_quality as Q
    a = Q.phash(PORTRAIT)
    b = Q.phash(_jpeg(Image.open(io.BytesIO(PORTRAIT)).convert("RGB").resize((700, 900))))
    assert Q.hamming(a, b) <= 6
    assert Q.is_duplicate(b, {"user-1": a}) == "user-1"


def test_p10_different_image_not_duplicate():
    import photo_quality as Q
    other = _jpeg(Image.effect_noise((600, 800), 60).convert("RGB"))
    assert Q.is_duplicate(Q.phash(other), {"user-1": Q.phash(PORTRAIT)}) is None


def test_p5_p7_combined_face_quality_ok_on_sharp_portrait():
    """Direct test of the function the gate actually calls (one worker run)."""
    import photo_quality as Q
    v = Q.face_quality(PORTRAIT)
    assert v["ok"] and v["reason"] == "OK"
    assert v["checks"]["face_sharp"] >= Q.FACE_SHARP_MIN
    assert v["checks"]["face_w_frac"] >= Q.FACE_MIN_FRAC and v["checks"]["face_h_frac"] >= Q.FACE_MIN_FRAC


def test_p5_p7_combined_face_quality_rejects_blurred_face():
    import photo_quality as Q
    v = Q.face_quality(_blur_face_only())
    assert not v["ok"] and v["reason"] == "FACE_BLURRY"
    assert v["en"] and v["te"]


def test_p5_p7_combined_face_quality_rejects_tiny_face():
    import photo_quality as Q
    v = Q.face_quality(_tiny_face())
    assert not v["ok"] and v["reason"] == "FACE_TOO_SMALL"


def test_p5_p7_combined_face_quality_skips_zero_faces(monkeypatch):
    """Face count is owned by photo_face; face_quality must not double-reject."""
    import photo_quality as Q
    monkeypatch.setattr(Q, "_analyze", lambda data: {"faces": 0, "w": 600, "h": 800})
    v = Q.face_quality(PORTRAIT)
    assert v["ok"] and v["reason"] == "SKIPPED" and v["checks"]["face_count"] == 0


def test_p10_own_photo_replace_not_flagged_as_duplicate():
    import photo_quality as Q
    h = Q.phash(PORTRAIT)
    assert Q.is_duplicate(h, {"user-1": h}, exclude="user-1") is None


def _png(im):
    b = io.BytesIO(); im.save(b, format="PNG"); return b.getvalue()


def test_p11_screenshot_sized_png_without_exif_flagged():
    import photo_quality as Q
    s = Q.synthetic_signals(_png(Image.new("RGB", (1080, 2400), (240, 240, 240))))
    assert s["maybe_screenshot"] and s["maybe_illustration"]


def test_p11_camera_like_jpeg_not_flagged():
    import photo_quality as Q
    s = Q.synthetic_signals(PORTRAIT)
    assert not s["maybe_screenshot"] and not s["maybe_illustration"]


def test_p11_flat_cartoon_flagged_as_illustration():
    import photo_quality as Q
    im = Image.new("RGB", (800, 800), (255, 220, 180))
    from PIL import ImageDraw
    d = ImageDraw.Draw(im); d.ellipse((200, 200, 600, 600), fill=(255, 190, 150)); d.ellipse((300, 330, 340, 370), fill=(0, 0, 0))
    assert Q.synthetic_signals(_png(im))["maybe_illustration"]

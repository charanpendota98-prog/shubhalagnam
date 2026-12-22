"""
📸 PROFILE PHOTO VALIDATION — deterministic image checks plus a separate human review queue.
===========================================================================================
This module checks decoded format, size, dimensions, brightness, texture, sharpness,
glare, and a narrow dark-frame heuristic. It cannot determine who is pictured,
count faces, establish consent, or verify legal identity. Staff review suitability
before approval; that review is not an identity-verification result.

Checks (order):
  FORMAT → SIZE → DIMENSIONS → BRIGHTNESS → FLAT/LOW_TEXTURE → BLUR → GLARE → FRAME_HEURISTIC
Returns {ok, reason, en, te, checks}; reason codes are used by the upload UI.
"""
from __future__ import annotations

import io

from PIL import Image, ImageFilter, ImageStat

from photo_focus import measure as measure_edge_width

_UPLOAD_FORMATS = ["JPEG", "PNG", "WEBP"]  # untrusted bytes: only these Pillow plugins may parse them.
# (MPO shares Pillow's JPEG factory, so formats= cannot exclude it; MPO bytes are parsed by the
# JPEG-marker code path and then rejected by the format checks, same as before this restriction.)

MIN_SIDE = 350          # min(w,h) — kindaki ante LOW_RES (screenshot 5 standard)
MIN_BYTES = 4 * 1024
MAX_BYTES = 5 * 1024 * 1024
MAX_SIDE = 12_000
MAX_PIXELS = 50_000_000
DARK_MEAN = 42          # kinda = TOO_DARK
BRIGHT_MEAN = 228       # paina = TOO_BRIGHT (white/overexposed)
FLAT_STD = 11           # kinda = FLAT (single-color / blank / fake)
BLUR_VAR = 250.0        # Laplacian variance (480px) kinda = BLURRY (sharp≈460+, blur≈230)
JPEG_DENSITY = 45.0     # JPEG bytes-per-kilo-pixel kinda = mush/heavy-blur (sharp≈150+, heavy-blur<35)
GLARE_PCT = 12.0        # % pixels >= 250 paina = GLARE (flash / screen reflection)
SUBJECT_FRAC = 0.60     # central share of the frame treated as the subject when no face box is given
FRAME_BAND = 0.045      # top+bottom dark band >= 4.5% height each = PHOTO_OF_PHOTO frame
FRAME_DARK = 28         # band mean kinda + center paina → frame undi

REASONS = {
    "OK": ("Photo looks clear ✅", "ఫోటో స్పష్టంగా ఉంది ✅ — సిబ్బంది ఆమోదానికి వెళింది"),
    "BAD_FORMAT": ("Not a valid photo file", "ఇది సరైన ఫోటో ఫైల్ కాదు — JPG/PNG/WebP పెట్టండి"),
    "TOO_BIG": ("Photo larger than 5 MB", "ఫోటో 5MB కన్నా పెద్దది — చిన్న ఫోటో పంపండి"),
    "TOO_SMALL_FILE": ("Photo file is empty/corrupt", "ఫోటో ఖాళీగా లేదా పాడై ఉంది — మళ్లీ పంపండి"),
    # The English line said only "Image resolution too low" while the Telugu one
    # named the minimum; a member reading English was told the photo was wrong
    # without being told what would be right.
    "LOW_RES": ("Photo resolution is too low. Choose a higher-quality original photo, at least 350 pixels on the shorter side.", "ఫోటో స్పష్టత చాలా తక్కువ — చిన్న వైపు కనీసం 350 పిక్సెల్‌లు ఉన్న అసలు ఫోటోను ఎంచుకోండి"),
    "IMAGE_DIMENSIONS": ("Image dimensions are too large", "ఫోటో చాలా పెద్ద పరిమాణంలో ఉంది — అదే ఫోటోను చిన్న పరిమాణంలో పంపండి"),
    "ANIMATED": ("Animated images are not supported", "కదిలే చిత్రం (GIF) వద్దు — ఒకే ఫ్రేమ్ ఉన్న అసలు ఫోటో పంపండి"),
    "TOO_DARK": ("Photo is too dark", "ఫోటో చాలా చీకటిగా ఉంది — వెలుతురులో తీసిన ఫోటో పంపండి"),
    "TOO_BRIGHT": ("Photo is overexposed/blank", "ఫోటో తెల్లగా లేదా ఖాళీగా ఉంది — సరైన ఫోటో పంపండి"),
    "FLAT": ("Image appears blank or nearly uniform", "ఫోటో ఖాళీగా లేదా ఒకే రంగులో ఉంది — స్పష్టమైన అసలు ఫోటోను పంపండి"),
    "BLURRY": ("Photo is blurry", "ఫోటో మసకగా ఉంది — స్పష్టమైన ఫోటో పంపండి"),
    "COMPRESSED": ("This photo has very little detail per pixel, which usually means it was compressed on the way here. If it came through WhatsApp, send it as a document instead of as a photo, or upload the original from your gallery. A different photo works too.",
                   "ఈ ఫోటోలో పిక్సెల్‌కు చాలా తక్కువ వివరాలు ఉన్నాయి — సాధారణంగా ఫోటో దారిలో కుదించబడినప్పుడు ఇలా జరుగుతుంది. WhatsApp ద్వారా వచ్చిందైతే, ఫోటోగా కాకుండా డాక్యుమెంట్‌గా పంపండి, లేదా గ్యాలరీ నుంచి అసలు ఫోటోను అప్‌లోడ్ చేయండి. మరో ఫోటోను కూడా పంపవచ్చు."),
    "GLARE": ("Flash/glare detected — photo of a photo?", "ఫోటోపై మెరుపు కనిపిస్తోంది — స్క్రీన్ లేదా మరో ఫోటోను తీసినట్టుంది; అసలు ఫోటో పంపండి"),
    "PHOTO_OF_PHOTO": ("Possible photo-of-photo frame detected", "మరో ఫోటో చుట్టూ చట్రం కనిపిస్తోంది — మీ అసలు ఫోటోను పంపండి"),
}


def _fail(reason, checks):
    en, te = REASONS[reason]
    return {"ok": False, "reason": reason, "en": en, "te": te, "checks": checks}


def _pass(checks):
    en, te = REASONS["OK"]
    return {"ok": True, "reason": "OK", "en": en, "te": te, "checks": checks}


def _subject_crop(gray: Image.Image, face_box=None) -> Image.Image:
    """The part of the frame that holds the person, for checks about the person.

    A whole-frame statistic cannot tell a plain background from a blank upload:
    a sharp portrait against a whitewashed wall has almost no variance anywhere
    outside the subject, so FLAT used to refuse exactly the studio photographs
    this site wants. The subject region keeps a blank upload blank (it is blank
    everywhere) while letting the person supply the contrast.
    """
    w, h = gray.size
    if face_box:
        try:
            x, y, bw, bh = (int(v) for v in face_box)
            grow = 0.5  # same 1.5x expansion the face-region checks use
            x0 = max(0, int(x - bw * grow / 2))
            y0 = max(0, int(y - bh * grow / 2))
            x1 = min(w, int(x + bw * (1 + grow / 2)))
            y1 = min(h, int(y + bh * (1 + grow / 2)))
            if x1 - x0 >= 8 and y1 - y0 >= 8:
                return gray.crop((x0, y0, x1, y1))
        except (TypeError, ValueError):
            pass
    side_w, side_h = int(w * SUBJECT_FRAC), int(h * SUBJECT_FRAC)
    x0 = (w - side_w) // 2
    y0 = (h - side_h) // 2
    return gray.crop((x0, y0, x0 + side_w, y0 + side_h))


def _laplacian_var(gray: Image.Image) -> float:
    """Blur score — Laplacian variance @480px (ఎక్కువ = sharp). ImageStat = C-speed (~5ms)."""
    g = gray.copy()
    g.thumbnail((480, 480), Image.BILINEAR)
    lap = g.filter(ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1))
    return ImageStat.Stat(lap).var[0]


def sanitize_photo(data: bytes, image_format: str) -> bytes:
    """Re-encode an accepted image without EXIF/XMP or other user metadata.

    Member photos may become public after moderation.  Saving the upload bytes
    verbatim can disclose GPS coordinates, device identifiers, or editing
    history through EXIF even when the profile API is privacy-safe.
    """
    try:
        source = Image.open(io.BytesIO(data), formats=_UPLOAD_FORMATS)
        source.load()
        if image_format == "JPEG":
            clean = source.convert("RGB")
            save_kwargs = {"format": "JPEG", "quality": 90, "optimize": True, "progressive": True}
        elif image_format == "PNG":
            # A fresh image object drops ``info``/text chunks and preserves alpha.
            mode = "RGBA" if "A" in source.getbands() else "RGB"
            clean = source.convert(mode)
            save_kwargs = {"format": "PNG", "optimize": True}
        elif image_format == "WEBP":
            clean = source.convert("RGBA" if "A" in source.getbands() else "RGB")
            save_kwargs = {"format": "WEBP", "quality": 90, "method": 6}
        else:
            raise ValueError("unsupported decoded format")
        output = io.BytesIO()
        clean.save(output, **save_kwargs)
        sanitized = output.getvalue()
        if not sanitized or len(sanitized) > MAX_BYTES:
            raise ValueError("sanitized image exceeds size limit")
        return sanitized
    except Exception as exc:
        raise ValueError("image could not be sanitized") from exc


def validate_photo(data: bytes, filename: str = "", *, selfie: bool = False,
                   face_box=None) -> dict:
    checks: dict = {"bytes": len(data or b"")}
    if not data or len(data) < MIN_BYTES:
        return _fail("TOO_SMALL_FILE", checks)
    if len(data) > MAX_BYTES:
        return _fail("TOO_BIG", checks)
    try:
        img = Image.open(io.BytesIO(data), formats=_UPLOAD_FORMATS)
        image_format = img.format
        if image_format not in ("JPEG", "PNG", "WEBP"):
            return _fail("BAD_FORMAT", checks)
        w, h = img.size
        checks.update({"format": image_format, "w": w, "h": h,
                       "kb": round(len(data) / 1024, 1)})
        # Reject oversized decode work before loading pixel data; uploads are untrusted.
        if w <= 0 or h <= 0 or max(w, h) > MAX_SIDE or w * h > MAX_PIXELS:
            return _fail("IMAGE_DIMENSIONS", checks)
        if int(getattr(img, "n_frames", 1) or 1) > 1:
            return _fail("ANIMATED", checks)
        img.load()
    except Exception:
        return _fail("BAD_FORMAT", checks)
    if min(w, h) < (300 if selfie else MIN_SIDE):
        return _fail("LOW_RES", checks)
    gray = img.convert("L") if img.mode != "L" else img
    stat = ImageStat.Stat(gray)
    mean, std = stat.mean[0], stat.stddev[0]
    subject_std = ImageStat.Stat(_subject_crop(gray, face_box)).stddev[0]
    checks.update({"brightness": round(mean, 1), "contrast_std": round(std, 1),
                   "subject_contrast_std": round(subject_std, 1)})
    # The second focus number, recorded on every decodable upload beside the one that
    # decides - measured before the refusals below so a photograph that is refused still
    # contributes a pair. Edge width measures how wide a real edge is rather than how much
    # texture the frame holds, so a plain background does not fool it the way it fools
    # variance. Its cut is NOT set (photo_focus.EDGE_WIDTH_CUT is None) and it does not
    # decide anything here: variance keeps deciding until the pairs recorded on real
    # uploads say where the cut belongs. What would set it is written in photo_focus,
    # beside the reason it is not set tonight.
    _focus = measure_edge_width(gray)
    checks["edge_width_px"] = _focus.get("width")
    checks["edge_width_edges"] = _focus.get("edges")
    checks["edge_width_state"] = _focus.get("reason")
    # Measured here as well, so every decodable upload records both numbers even when it
    # is refused before the focus decision. The ORDER of the decisions below is unchanged:
    # a blank frame is still reported as FLAT, not as blurry.
    blur = _laplacian_var(gray)
    checks["blur_score"] = round(blur, 1)
    if mean < DARK_MEAN:
        return _fail("TOO_DARK", checks)
    if mean > BRIGHT_MEAN:
        return _fail("TOO_BRIGHT", checks)
    # Measured on the subject, not the frame: a plain background is not a blank photo.
    if subject_std < FLAT_STD:
        return _fail("FLAT", checks)
    # NOTE: brightness-structural checks (glare/frame) BEFORE texture (blur) —
    # photo-of-photo re-captures are often soft; report the TRUE reason first.
    # Glare: overexposed pixel share (flash / screen moiré-hotspots)
    small = gray.copy()
    small.thumbnail((200, 200), Image.BILINEAR)
    histogram = small.histogram()
    pixel_count = sum(histogram)
    hot = sum(histogram[250:])
    glare_pct = hot * 100.0 / (pixel_count or 1)
    checks["glare_pct"] = round(glare_pct, 1)
    if glare_pct > GLARE_PCT:
        return _fail("GLARE", checks)
    # Frame: dark uniform bands top+bottom (photo-of-photo / screenshot frame)
    band_h = max(1, int(h * FRAME_BAND))
    top = ImageStat.Stat(gray.crop((0, 0, w, band_h)))
    bot = ImageStat.Stat(gray.crop((0, h - band_h, w, h)))
    center = ImageStat.Stat(gray.crop((int(w * 0.25), int(h * 0.35), int(w * 0.75), int(h * 0.65))))
    checks.update({"frame_top": round(top.mean[0], 1), "frame_bottom": round(bot.mean[0], 1),
                   "center": round(center.mean[0], 1)})
    if top.mean[0] < FRAME_DARK and bot.mean[0] < FRAME_DARK and center.mean[0] > 70:
        return _fail("PHOTO_OF_PHOTO", checks)
    if blur < BLUR_VAR:
        checks["reject_cause"] = "focus"
        return _fail("BLURRY", checks)
    if img.format in ("JPEG", "MPO"):
        density = len(data) / ((w * h) / 1000.0)
        checks["jpeg_density"] = round(density, 1)
        if density < JPEG_DENSITY:
            checks["reject_cause"] = "compression"
            return _fail("COMPRESSED", checks)
    return _pass(checks)

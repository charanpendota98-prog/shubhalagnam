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

from photo_focus import measure as measure_edge_width, exceeds_cut as exceeds_edge_cut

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
# Laplacian variance on the 480px frame with its border removed, below which the
# photo is out of focus. The border used to be measured, and it dominated: the 3x3
# kernel at the frame edge contributes a roughly constant 160 to the variance, so
# a sharp portrait scored about 200 of which 160 was frame, a photo blurred at
# radius 5 scored 163 of which 162 was frame, and a photo blurred at radius 40
# scored 161. The picture's own detail was the small remainder, which is why the
# score looked content-dependent in both directions and why one sharp portrait in
# five was refused as out of focus.
#
# Re-derived on 39 portrait photographs (Wikimedia Commons), phone-quality
# re-encode, border cropped by 8px at 480:
#   good  min 21.2  p10 52.2  median 126.7  p90 668.7
#   blur2 median 27.2  p90 133.1
#   blur4 median 5.7   p90 17.7
# At 25.0: good photos refused 1/39 (3%, was 18% at 250 uncropped), radius-2 blur
# caught 18/39 (46%, the same as before), radius-4 blur caught 37/39 (95%, was 59%).
# Both directions improved at once because the border was noise, not signal.
# Laplacian variance is measured and logged, and no longer decides anything: the focus
# decision is edge width (photo_focus.EDGE_WIDTH_CUT). Kept at the value the earlier
# commits in this branch set, so a report reading this number compares like with like.
BLUR_VAR = 25.0         # logged comparison value only - NOT a refusal threshold
# Below BLUR_VAR but at or above this, the photo is not refused: it goes to the
# human queue with a "we are checking" message. The metric is content-dependent -
# on 39 real portraits its 10th percentile was 162 against a floor of 250, so about
# one in five sharp portraits was being refused as out of focus, and a refusal at
# registration means no account at all. A person looking at the photo is the ground
# truth this number is approximating, and every photo is reviewed before it is
# visible anyway, so the band costs no extra review work.
#
# What this does NOT fix, and must not be read as fixing: the same metric still
# MISSES blur on detailed scenes (their scores plateau above the floor), so this is
# triage, not detection. Three of the ten corpus refusals (GLARE, LOW_RES, TOO_DARK)
# were never inspected, so the true false-rejection rate is somewhere between 18%
# and 26% and this band does not narrow it.
# On the cropped score this arm is live: radius-4 blurred portraits reach 1.4, so
# "under the floor" is a real state rather than the dead branch it was when the
# border held every score above 160.
REVIEW_BLUR_FLOOR = 8.0
JPEG_DENSITY = 45.0     # JPEG bytes-per-kilo-pixel kinda = mush/heavy-blur (sharp≈150+, heavy-blur<35)
GLARE_PCT = 12.0        # % of SUBJECT pixels >= 250 = GLARE (flash / screen reflection)
# Where the subject is, for brightness and glare. Both used to be measured over the
# whole frame, which is the same defect the blur score had: a frame statistic
# standing in for a judgement about the person. A portrait on snow was refused for
# glare (16.2% near-white pixels, all of them snow) and a studio portrait on a dark
# backdrop was refused as too dark (frame mean 39.5, face correctly lit). The
# subject region is the middle of the frame by default, and a caller that already
# knows where the face is can pass it in.
SUBJECT_SIDE = 0.6
FRAME_BAND = 0.045      # top+bottom dark band >= 4.5% height each = PHOTO_OF_PHOTO frame
FRAME_DARK = 28         # band mean kinda + center paina → frame undi

REASONS = {
    "OK": ("Photo looks clear ✅", "ఫోటో స్పష్టంగా ఉంది ✅ — సిబ్బంది ఆమోదానికి వెళింది"),
    # The corrupt case keeps its own words: an unreadable file is damaged, and saying so
    # is the one thing that message must not lose when the small-file message stops
    # borrowing them.
    "BAD_FORMAT": ("This file could not be read — it may be damaged or corrupt. Send a JPG, PNG or WebP photo from your gallery.",
                   "ఈ ఫైల్ తెరవలేకపోయాం — పాడై ఉండవచ్చు. మీ గ్యాలరీ నుంచి JPG/PNG/WebP ఫోటో పంపండి."),
    "TOO_BIG": ("Photo larger than 5 MB", "ఫోటో 5MB కన్నా పెద్దది — చిన్న ఫోటో పంపండి"),
    # A file under 4 KB is not empty and not corrupt: it is a small image. Saying it was
    # damaged told the member something untrue about their own photo and gave them
    # nothing to do about it, which is the same defect as calling a WhatsApp-compressed
    # photo blurry.
    "TOO_SMALL_FILE": ("This photo file is too small to show well. Send the original, or a larger copy of the same photo — the smallest we can accept is 4 KB.",
                       "ఈ ఫోటో ఫైల్ చాలా చిన్నది — సరిగా కనిపించదు. అసలు ఫోటోను లేదా ఇదే ఫోటో పెద్ద కాపీని పంపండి — కనీసం 4 KB ఉండాలి."),
    # The English line said only "Image resolution too low" while the Telugu one
    # named the minimum; a member reading English was told the photo was wrong
    # without being told what would be right.
    "LOW_RES": ("Photo resolution is too low. Choose a higher-quality original photo, at least 350 pixels on the shorter side.", "ఫోటో స్పష్టత చాలా తక్కువ — చిన్న వైపు కనీసం 350 పిక్సెల్‌లు ఉన్న అసలు ఫోటోను ఎంచుకోండి"),
    "IMAGE_DIMENSIONS": ("Image dimensions are too large", "ఫోటో చాలా పెద్ద పరిమాణంలో ఉంది — అదే ఫోటోను చిన్న పరిమాణంలో పంపండి"),
    "ANIMATED": ("Animated images are not supported", "కదిలే చిత్రం (GIF) వద్దు — ఒకే ఫ్రేమ్ ఉన్న అసలు ఫోటో పంపండి"),
    "TOO_DARK": ("Photo is too dark", "ఫోటో చాలా చీకటిగా ఉంది — మంచి వెలుతురులో తీసిన ఫోటో పంపండి"),
    "TOO_BRIGHT": ("Photo is overexposed/blank", "ఫోటో తెల్లగా లేదా ఖాళీగా ఉంది — సరైన ఫోటో పంపండి"),
    "FLAT": ("Image appears blank or nearly uniform", "ఫోటో ఖాళీగా లేదా ఒకే రంగులో ఉంది — స్పష్టమైన అసలు ఫోటోను పంపండి"),
    # Tells the member what to do. The old line said only that the photo was
    # blurry, which names the problem and offers nothing the member can act on.
    "REVIEW": ("Your photo is being checked by our team before it appears on your profile. Nothing else is needed from you right now.",
               "మీ ఫోటో మా టీమ్ చూసి నిర్ధారించే వరకు మీ ప్రొఫైల్‌లో కనిపించదు. ఇప్పుడు మీ నుంచి ఇంకా ఏమీ అవసరం లేదు."),
    # This line measures the whole frame, so "the photo" is the honest subject here.
    # "in daylight" is gone: a member photographing at an evening function cannot follow
    # it, and the sentence has to be followable to be worth sending. "hold the phone
    # steady" stays as advice for the next photograph - the check does not detect shake,
    # and nothing here says it did.
    "BLURRY": ("This photo is out of focus. Take a new one in good light, hold the phone steady, and check that the face is sharp before you send it. A different photo works too.",
               "ఈ ఫోటో ఫోకస్ లో లేదు. మంచి వెలుతురులో కొత్త ఫోటో తీయండి. ఫోన్ ను స్థిరంగా పట్టుకోండి, ముఖం స్పష్టంగా కనిపిస్తుందో లేదో చూసి పంపండి. మరో ఫోటోను కూడా పంపవచ్చు."),
    # Both signals low. Neither cause can be proven from the file, so the message
    # says so and offers both routes rather than blaming one: a blurred photo also
    # compresses small, so "both low" is the signature of focus loss as much as of
    # a recompressed upload.
    "LOW_DETAIL": ("This photo has very little detail. It may have been compressed on the way here, or it may be out of focus. Try the original from your gallery. If it still happens, take a new photo in daylight and check that the face is sharp.",
                   "ఈ ఫోటోలో చాలా తక్కువ వివరాలు ఉన్నాయి. ఫోటో దారిలో కుదించబడి ఉండవచ్చు, లేదా ఫోకస్ లో లేకపోవచ్చు. గ్యాలరీ నుంచి అసలు ఫోటోను ప్రయత్నించండి. అలాగే ఉంటే పగటి వెలుతురులో కొత్త ఫోటో తీసి, ముఖం స్పష్టంగా ఉందో లేదో చూసి పంపండి."),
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


def _subject_region(gray: Image.Image, face_box=None) -> Image.Image:
    """The part of the frame the member is in.

    A face box (x, y, w, h in pixels) is used when the caller has one, expanded by
    half its size on each side so hair, glasses and the top of the clothing are
    included. Without a box the middle SUBJECT_SIDE of the frame is used, which is
    where a portrait puts its subject and is the safe fallback: it can only ever be
    a smaller region than the frame, so a bright background or a dark backdrop
    stops deciding the verdict.
    """
    w, h = gray.size
    if isinstance(face_box, (list, tuple)) and len(face_box) == 4:
        try:
            fx, fy, fw, fh = (float(v) for v in face_box)
        except (TypeError, ValueError):
            fx = fy = fw = fh = 0.0
        if fw > 0 and fh > 0:
            x0 = max(0, int(fx - fw * 0.5))
            y0 = max(0, int(fy - fh * 0.5))
            x1 = min(w, int(fx + fw * 1.5))
            y1 = min(h, int(fy + fh * 1.5))
            if x1 - x0 >= 8 and y1 - y0 >= 8:
                return gray.crop((x0, y0, x1, y1))
    sw, sh = int(w * SUBJECT_SIDE), int(h * SUBJECT_SIDE)
    x0, y0 = (w - sw) // 2, (h - sh) // 2
    return gray.crop((x0, y0, x0 + sw, y0 + sh))


# The 3x3 Laplacian at the frame edge reads the missing pixels outside the image
# as zero and produces a large value along all four borders. That term is constant
# whatever the picture contains, so it was most of every score. Cropping it before
# the variance is what makes the number measure the photo rather than its frame.
BORDER_CROP = 8


def _laplacian_var(gray: Image.Image) -> float:
    """Blur score — Laplacian variance @480px, border cropped (ఎక్కువ = sharp)."""
    g = gray.copy()
    g.thumbnail((480, 480), Image.BILINEAR)
    lap = g.filter(ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1))
    w, h = lap.size
    if w > 2 * BORDER_CROP and h > 2 * BORDER_CROP:
        lap = lap.crop((BORDER_CROP, BORDER_CROP, w - BORDER_CROP, h - BORDER_CROP))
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


def validate_photo(data: bytes, filename: str = "", *, selfie: bool = False, face_box=None) -> dict:
    checks: dict = {"bytes": len(data or b"")}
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
    # The byte floor is reported AFTER the resolution floor, and the order is the
    # point: a file under MIN_BYTES is almost always also under MIN_SIDE, and "the
    # picture is too small, send one at least 350 pixels on the shorter side" tells
    # the member what to change. The byte message is left for the case it actually
    # describes - a file that is small in bytes but large enough in pixels - where
    # "send the original or a larger copy" is the useful instruction. Decoding a
    # sub-4KB payload costs nothing, so nothing is protected by refusing it earlier.
    if len(data) < MIN_BYTES:
        return _fail("TOO_SMALL_FILE", checks)
    gray = img.convert("L") if img.mode != "L" else img
    stat = ImageStat.Stat(gray)
    mean, std = stat.mean[0], stat.stddev[0]
    # Brightness, glare and uniformity are the subject's, not the frame's. A blank
    # upload is blank everywhere, so the subject crop keeps it blank - but a plain
    # wall is blank only outside the person, which is the photograph this site wants.
    subject = _subject_region(gray, face_box)
    subject_stat = ImageStat.Stat(subject)
    subject_mean = subject_stat.mean[0]
    subject_std = subject_stat.stddev[0]
    checks.update({"brightness": round(subject_mean, 1), "frame_brightness": round(mean, 1),
                   "contrast_std": round(std, 1),
                   "subject_contrast_std": round(subject_std, 1)})
    # Both focus numbers are measured here, before the refusals below, so a photograph
    # that is refused still contributes a pair to the record. The decision is still the
    # variance floor in this commit; edge width asks how wide a real edge is rather than
    # how much texture the frame holds, and its cut is not set yet.
    _measured = gray.copy()
    _measured.thumbnail((480, 480), Image.BILINEAR)
    checks["measure_w"], checks["measure_h"] = _measured.size
    _focus = measure_edge_width(gray)
    checks["edge_width_px"] = _focus.get("width")
    checks["edge_width_edges"] = _focus.get("edges")
    checks["edge_width_state"] = _focus.get("reason")
    blur = _laplacian_var(gray)
    checks["blur_score"] = round(blur, 1)
    # Glare is measured BEFORE the brightness refusals, because the two sentences do
    # different jobs: GLARE names the cause and says what to send ("send the original
    # photo"), while TOO_BRIGHT only says the photo is white and asks for a proper one.
    # A blown-out subject inside a normal frame is glare, and glare is the sentence
    # that helps. A uniformly bright upload is still TOO_BRIGHT - it is bright because
    # it is blank, not because of a flash - which is why the uniformity test guards it
    # rather than the order alone.
    small = subject.copy()
    small.thumbnail((200, 200), Image.BILINEAR)
    histogram = small.histogram()
    pixel_count = sum(histogram)
    hot = sum(histogram[250:])
    glare_pct = hot * 100.0 / (pixel_count or 1)
    checks["glare_pct"] = round(glare_pct, 1)
    if glare_pct > GLARE_PCT and subject_std >= FLAT_STD:
        return _fail("GLARE", checks)
    if subject_mean < DARK_MEAN:
        return _fail("TOO_DARK", checks)
    if subject_mean > BRIGHT_MEAN:
        return _fail("TOO_BRIGHT", checks)
    # Uniformity is judged on the subject, because a plain background is not a blank
    # photo. But a low subject reading alone is not enough to call a photograph blank:
    # a full-body shot, an off-centre subject or a simple studio setup all leave the
    # middle of the frame empty while the photograph is fine. So it is called blank only
    # when the frame has no structure either - no measurable edges at all, or a frame
    # that is itself uniform. That keeps the plain-wall portrait, and stops a real
    # photograph with an empty middle from being told it is blank.
    _no_edges = _focus.get("reason") != "OK"
    if subject_std < FLAT_STD and (_no_edges or std < FLAT_STD):
        return _fail("FLAT", checks)
    # NOTE: brightness-structural checks (glare/frame) BEFORE texture (blur) —
    # photo-of-photo re-captures are often soft; report the TRUE reason first.
    # Frame: dark uniform bands top+bottom (photo-of-photo / screenshot frame)
    band_h = max(1, int(h * FRAME_BAND))
    top = ImageStat.Stat(gray.crop((0, 0, w, band_h)))
    bot = ImageStat.Stat(gray.crop((0, h - band_h, w, h)))
    center = ImageStat.Stat(gray.crop((int(w * 0.25), int(h * 0.35), int(w * 0.75), int(h * 0.65))))
    checks.update({"frame_top": round(top.mean[0], 1), "frame_bottom": round(bot.mean[0], 1),
                   "center": round(center.mean[0], 1)})
    if top.mean[0] < FRAME_DARK and bot.mean[0] < FRAME_DARK and center.mean[0] > 70:
        return _fail("PHOTO_OF_PHOTO", checks)
    # Density is read before the blur decision, because the two signals together
    # say more than either alone: low blur with healthy density is focus loss,
    # healthy blur with low density is a compressed journey, and both low is
    # neither proven - a blurred photo compresses small too.
    density = None
    if img.format in ("JPEG", "MPO"):
        density = len(data) / ((w * h) / 1000.0)
        checks["jpeg_density"] = round(density, 1)
    blur_low = blur < BLUR_VAR
    density_low = density is not None and density < JPEG_DENSITY
    # THE FOCUS DECISION IS EDGE WIDTH, NOT VARIANCE. See photo_focus.EDGE_WIDTH_CUT:
    # variance counts texture, so it refuses a sharp portrait against a plain wall and
    # accepts a blurred garden, and no floor on it separates a deliberate soft-focus
    # portrait from an out-of-focus one. blur_score is still recorded beside it.
    edge_ok = _focus.get("reason") == "OK"
    if edge_ok:
        if exceeds_edge_cut(_focus):
            checks["reject_cause"] = "focus"
            checks["focus_decision"] = "refuse"
            return _fail("BLURRY", checks)
        checks["focus_decision"] = "accept"
    else:
        # Too few measurable edges to judge focus that way - a smooth composition, or a
        # photograph of something with no edges in it. The variance decision this check
        # used before applies in that case, unchanged, because a number we cannot compute
        # must not silently become a pass.
        checks["focus_decision"] = "variance_fallback"

    if blur_low and density_low:
        checks["reject_cause"] = "detail"
        return _fail("LOW_DETAIL", checks)
    if blur_low:
        if not edge_ok and blur < REVIEW_BLUR_FLOOR:
            checks["reject_cause"] = "focus"
            return _fail("BLURRY", checks)
        # Doubtful, not refused: the member keeps their registration and a person
        # decides. The member is told it is being checked, which is true; "out of
        # focus" would be a claim this number cannot support.
        checks["blur_review"] = True
        return {"ok": True, "reason": "REVIEW", "en": REASONS["REVIEW"][0],
                "te": REASONS["REVIEW"][1], "checks": checks}
    if density_low:
        checks["reject_cause"] = "compression"
        return _fail("COMPRESSED", checks)
    return _pass(checks)

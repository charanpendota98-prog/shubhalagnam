"""Near-duplicate photo fingerprint and comparison for profile photos.

Local only: Pillow, no recognition, no identity claim. A fingerprint holds

  sha256   digest of the uploaded bytes (identical file reuse)
  dh       three 64-bit gradient hashes at 100%, 80% and 62% of the aligned
           face region, so a recrop or a zoom of the same photo still lines up
  thumb    the face region as a 16x16 grey thumbnail, compared by Pearson
           correlation (survives re-encoding, resize, brightness, small blur)

The region is the face box the pipeline's own detector found (photo_face
returns it), padded by 35%. Without a box the centre-upper part of the frame is
used and the fingerprint is marked aligned=False: whole-frame hashing is
dominated by the background, and two different people photographed against one
studio backdrop then look identical.

compare() returns a verdict, not a decision: 'same_file', 'near_duplicate',
'similar' or 'different'. A duplicate is evidence for a staff reviewer, never
an automatic rejection: a genuine member may have re-registered, and a
false positive turns away a real person. Thresholds come from
scripts/calibrate_photo_dup.py; run it again after any change.
"""
from __future__ import annotations

import base64
import hashlib
import io
import math

# Rule constants, measured by scripts/calibrate_photo_dup.py:
#   same photo through re-encode/resize/8% crop/brightness/2deg/blur:
#     recall 0.913
#   different synthetic people, including one studio and one pose (worst case
#   for false positives): 0.65% flagged as near_duplicate, 11 of 1225 pairs
# The AND rule below is what produces those two numbers.
NEAR_DHASH = 5
NEAR_CORR = 0.975
SIMILAR_DHASH = 10
SIMILAR_CORR = 0.90
SCALES = (1.0, 0.8, 0.62)
THUMB = 16
_FACE_PAD = 0.35
_FALLBACK = (0.15, 0.10, 0.85, 0.65)   # left, top, right, bottom as fractions


def hamming(a: int, b: int) -> int:
    return bin((a ^ b) & 0xFFFFFFFFFFFFFFFF).count("1")


def _dhash(im) -> int:
    sub = im.convert("L").resize((9, 8))
    px = list(sub.tobytes())
    bits = 0
    for row in range(8):
        base = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if px[base + col] > px[base + col + 1] else 0)
    return bits


def _region(im, face_box):
    w, h = im.size
    if not face_box:
        l, t, r, b = _FALLBACK
        return im.crop((int(w * l), int(h * t), int(w * r), int(h * b)))
    x, y, bw, bh = face_box
    px, py = bw * _FACE_PAD, bh * _FACE_PAD
    return im.crop((max(0, int(x - px)), max(0, int(y - py)),
                    min(w, int(x + bw + px)), min(h, int(y + bh + py))))


def _thumb(im) -> bytes:
    return im.convert("L").resize((THUMB, THUMB)).tobytes()


def fingerprint(data: bytes, face_box=None) -> dict:
    """Fingerprint an image. Raises ValueError when the bytes are not an image.

    face_box is (x, y, w, h) in pixels of the frame as the detector saw it, so
    the image is NOT auto-rotated from EXIF when a box is given (the detector
    works on the raw frame and the coordinates must match)."""
    from PIL import Image, ImageOps

    if not data:
        raise ValueError("empty")
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception as exc:  # PIL raises several unrelated types for bad bytes
        raise ValueError("not an image") from exc
    if face_box:
        try:
            box = tuple(int(v) for v in face_box)
            if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
                box = None
        except (TypeError, ValueError):
            box = None
    else:
        box = None
    if box is None:
        try:
            im = ImageOps.exif_transpose(im) or im
        except Exception:
            pass
    w, h = im.size
    if w < 32 or h < 32:
        raise ValueError("too small")
    region = _region(im, box)
    if region.size[0] < 8 or region.size[1] < 8:
        region = im
        box = None
    hashes = []
    for scale in SCALES:
        rw, rh = region.size
        cw, ch = max(1, int(rw * scale)), max(1, int(rh * scale))
        left, top = (rw - cw) // 2, (rh - ch) // 2
        hashes.append(_dhash(region.crop((left, top, left + cw, top + ch))))
    return {
        "v": 1,
        "sha256": hashlib.sha256(data).hexdigest(),
        "w": w,
        "h": h,
        "aligned": bool(box),
        "dh": hashes,
        "thumb": base64.b64encode(_thumb(region)).decode("ascii"),
    }


def _thumb_values(fp) -> list | None:
    raw = fp.get("thumb") if isinstance(fp, dict) else None
    if not isinstance(raw, str) or not raw:
        return None
    try:
        data = base64.b64decode(raw.encode("ascii"), validate=True)
    except Exception:
        return None
    if len(data) != THUMB * THUMB:
        return None
    values = [float(v) for v in data]
    mean = sum(values) / len(values)
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / len(values)) or 1.0
    return [(v - mean) / sd for v in values]


def _correlation(a, b) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / len(a)


def _distances(a: dict, b: dict):
    try:
        hashes_a = [int(v) for v in a["dh"]]
        hashes_b = [int(v) for v in b["dh"]]
    except (KeyError, TypeError, ValueError):
        return None
    if not hashes_a or not hashes_b:
        return None
    d = min(hamming(x, y) for x in hashes_a for y in hashes_b)
    ta, tb = _thumb_values(a), _thumb_values(b)
    return d, (_correlation(ta, tb) if ta and tb else 0.0)


def compare(a: dict, b: dict) -> dict:
    """Distances and a verdict for two fingerprints. A malformed fingerprint
    gives 'unknown' rather than an exception or a false accusation."""
    unknown = {"verdict": "unknown", "dhash": 64, "corr": 0.0}
    if not isinstance(a, dict) or not isinstance(b, dict):
        return unknown
    pair = _distances(a, b)
    if pair is None:
        return unknown
    d, corr = pair
    if a.get("sha256") and a.get("sha256") == b.get("sha256"):
        verdict = "same_file"
    elif d <= NEAR_DHASH and corr >= NEAR_CORR:
        verdict = "near_duplicate"
    elif d <= SIMILAR_DHASH or corr >= SIMILAR_CORR:
        verdict = "similar"
    else:
        verdict = "different"
    return {"verdict": verdict, "dhash": d, "corr": round(corr, 3)}


VERDICT_RANK = {"different": 0, "similar": 1, "near_duplicate": 2, "same_file": 3, "unknown": 0}


def rank(verdict: str) -> int:
    return VERDICT_RANK.get(str(verdict or ""), 0)


def best_match(fp: dict, known: dict, exclude: str | None = None):
    """Strongest match for one fingerprint among known photos.

    known maps owner id -> fingerprint. Returns (owner, comparison) or
    (None, None). Ties go to the smaller dHash distance."""
    best = (None, None)
    for owner, other in (known or {}).items():
        if owner == exclude or not isinstance(other, dict):
            continue
        c = compare(fp, other)
        if c["verdict"] == "unknown":
            continue
        score = (rank(c["verdict"]), -c["dhash"], c["corr"])
        if best[1] is None or score > best[1]["_score"]:
            best = (owner, dict(c, _score=score))
    owner, comparison = best
    if comparison is not None:
        comparison.pop("_score", None)
    return owner, comparison


_LABELS_EN = {
    "same_file": "The same file is already on another profile",
    "near_duplicate": "A near-identical photo is already on another profile",
    "similar": "Visually similar to another profile photo",
    "different": "No matching photo found",
    "unknown": "Photo could not be compared",
}
# Telugu panel copy: staff read these in the same panel they work in, and an English
# sentence in a Telugu row is the same defect as an English button in a Telugu panel.
_LABELS_TE = {
    "same_file": "అదే ఫైల్ మరో ప్రొఫైల్‌లో ఇప్పటికే ఉంది",
    "near_duplicate": "దాదాపు ఒకేలా ఉన్న ఫోటో మరో ప్రొఫైల్‌లో ఉంది",
    "similar": "మరో ప్రొఫైల్ ఫోటోతో పోలి ఉంది",
    "different": "సరిపోలే ఫోటో లేదు",
    "unknown": "ఫోటోను పోల్చలేకపోయాం",
}


def verdict_label(verdict: str, lang: str = "en") -> str:
    """Staff-facing label. Never shown to a member as an accusation."""
    key = str(verdict or "")
    if str(lang).lower() in ("te", "telugu"):
        return _LABELS_TE.get(key, _LABELS_TE["unknown"])
    return _LABELS_EN.get(key, _LABELS_EN["unknown"])

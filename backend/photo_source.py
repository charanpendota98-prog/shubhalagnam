"""Where an uploaded photo came from, from the file's own metadata.

A stock portrait used once has no duplicate to match, so the duplicate detector
cannot see it at all: one account, one image, nothing to compare. What the upload
does carry is its own provenance - EXIF camera make and model, editing software,
a Copyright or Artist field, the stock-agency filename, the container format - and
that is the only signal available on first use.

What this module can do: notice a file that names its own origin, or that carries
the marks of a downloaded web asset rather than a camera roll.
What it cannot do: prove the person in the photo is not the member. Metadata is
forgeable in both directions - anyone can strip it or type a camera model into it -
so a clean result is not evidence of a real photo, and a flagged result is not
proof of a fake one. It is evidence for a staff reviewer.

The false positive that matters most: WhatsApp and most messaging apps re-encode
and strip EXIF, so "no EXIF at all" is the normal state of a genuine photograph
shared on a phone, especially in India. Absence of metadata is therefore worth
nothing on its own, and only an explicit origin marker is strong enough to put a
profile in front of a reviewer. Everything weaker is returned as a count.

Thresholds: none of the weights below are measured. There is no corpus of real
member photographs this module may read (that needs the owner's approval under the
audit charter), so the numbers are judgements and are labelled as such. The strong
tier deliberately requires the file to say where it came from rather than to look
a particular way, because a name in the file is checkable by a human and a look is
not.
"""
from __future__ import annotations

import io

# Band names and ordering are shared with trust_signals; kept local so this module
# stays importable on its own (the photo pipeline imports it directly).
_BANDS = ("clear", "watch", "review")

STOCK_HOSTS = (
    "shutterstock", "istock", "gettyimages", "getty", "dreamstime", "depositphotos",
    "freepik", "adobestock", "stockadobe", "unsplash", "pexels", "pixabay", "123rf",
    "alamy", "bigstock", "canstockphoto", "vectorstock", "stocksy", "rawpixel",
)
_EDITORS = ("photoshop", "lightroom", "gimp", "canva", "pixlr", "fotor", "affinity",
            "capture one", "darktable", "paint.net", "inkscape")
_CAMERA_MAKES = ("apple", "samsung", "xiaomi", "redmi", "oneplus", "oppo", "vivo", "realme",
                 "motorola", "nokia", "google", "huawei", "honor", "tecno", "infinix", "itel",
                 "sony", "canon", "nikon", "fujifilm", "panasonic", "olympus", "leica", "poco")


def _txt(value) -> str:
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", "ignore").strip("\x00 ").strip()
        except Exception:
            return ""
    return str(value or "").strip().strip("\x00").strip()


def _exif_strings(exif) -> dict:
    """Make, Model, Software, Artist, Copyright, and the original timestamp.

    EXIF tag numbers rather than Pillow's named constants: the tags are stable and
    a missing constant in an older Pillow should not turn a signal into an error.
    """
    out = {}
    for key, tag in (("make", 271), ("model", 272), ("software", 305),
                     ("artist", 315), ("copyright", 33432), ("datetime", 306)):
        try:
            out[key] = _txt(exif.get(tag))
        except Exception:
            out[key] = ""
    return out


def facts(data: bytes) -> dict:
    """What the file says about itself. Never raises: unreadable input is empty facts."""
    blank = {"format": "", "width": 0, "height": 0, "has_exif": False, "make": "", "model": "",
             "software": "", "artist": "", "copyright": "", "datetime": "", "icc": False,
             "mode": "", "bytes": len(data or b"")}
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(data))
        out = dict(blank)
        out["format"] = str(im.format or "").upper()
        out["width"], out["height"] = int(im.size[0]), int(im.size[1])
        out["mode"] = str(im.mode or "")
        try:
            out["icc"] = bool(im.info.get("icc_profile"))
        except Exception:
            out["icc"] = False
        try:
            exif = im.getexif()
            out["has_exif"] = bool(len(exif))
            out.update(_exif_strings(exif))
        except Exception:
            pass
        return out
    except Exception:
        return blank


def _stock_marker(text: str) -> str:
    low = str(text or "").lower()
    return next((host for host in STOCK_HOSTS if host in low), "")


def _editor_marker(text: str) -> str:
    low = str(text or "").lower()
    return next((name for name in _EDITORS if name in low), "")


def signals(data: bytes, filename: str = "") -> dict:
    """Evidence about where this image came from. Advisory: a reviewer decides.

    band "review" only when the file names its own origin (a stock-agency filename,
    or a Copyright/Artist field naming one). band "watch" for weaker marks that a
    reviewer should be able to count but that must not fill the queue: an editing
    suite in the Software tag, or a web-style container with no camera at all.
    """
    f = facts(data)
    reasons = []
    score = 0

    name = str(filename or "").strip()
    if name:
        host = _stock_marker(name)
        if host:
            score += 70
            reasons.append({"code": "STOCK_FILENAME", "detail": f"filename names {host}"})

    owner = _stock_marker(f.get("copyright", "")) or _stock_marker(f.get("artist", ""))
    if owner:
        score += 70
        reasons.append({"code": "STOCK_COPYRIGHT", "detail": f"copyright/artist names {owner}"})

    editor = _editor_marker(f.get("software", ""))
    if editor:
        score += 25
        reasons.append({"code": "EDITING_SOFTWARE", "detail": f"software tag says {editor}"})

    make = f.get("make", "").lower()
    model = f.get("model", "")
    camera = bool(make and any(brand in make for brand in _CAMERA_MAKES)) or bool(
        model and any(brand in model.lower() for brand in _CAMERA_MAKES))
    if camera:
        # A camera or phone in the EXIF is the strongest available evidence of an
        # original photograph, so it subtracts. It cannot be proof: it is forgeable.
        score -= 40
        reasons.append({"code": "CAMERA_EXIF", "detail": "EXIF names a camera or phone"})
    elif not f.get("has_exif") and not f.get("make") and not f.get("model"):
        # Deliberately no weight. WhatsApp and other messengers strip EXIF, so this
        # is the normal shape of a genuine upload and must never be read as a signal.
        reasons.append({"code": "NO_EXIF", "detail": "no metadata (normal for a forwarded photo)"})

    if f.get("format") in ("PNG", "WEBP", "GIF") and not camera:
        score += 10
        reasons.append({"code": "WEB_CONTAINER", "detail": f"{f.get('format')} with no camera metadata"})

    score = max(0, min(100, score))
    strong = any(r["code"] in ("STOCK_FILENAME", "STOCK_COPYRIGHT") for r in reasons)
    band = "review" if strong else ("watch" if score >= 20 else "clear")
    return {"score": score, "band": band, "reasons": reasons, "facts": f,
            "note": "Metadata only. Forgeable, uncalibrated, and never a decision on its own."}


def review_row(tsap_id: str, sig: dict) -> dict:
    """One staff row for a photo whose own metadata names a stock origin."""
    f = (sig or {}).get("facts") or {}
    detail = "; ".join(str(r.get("detail") or r.get("code")) for r in (sig or {}).get("reasons", [])[:4])
    return {
        "tsap_id": str(tsap_id or ""),
        "kind": "photo_source",
        "kind_label_en": "Photo names a stock or web origin",
        "kind_label_te": "ఫోటో స్టాక్ లేదా వెబ్ మూలాన్ని చూపిస్తోంది",
        "score": int((sig or {}).get("score") or 0),
        "band": "review",
        "reasons": [r.get("code") for r in (sig or {}).get("reasons", []) if r.get("code")],
        "categories": [],
        "detail": (detail or "metadata")[:300],
        "facts": {"format": f.get("format", ""), "width": f.get("width", 0), "height": f.get("height", 0),
                  "software": f.get("software", ""), "make": f.get("make", "")},
    }

"""A 4:5 portrait derivative of a member's photo, for the teaser frame.

The teaser frame is 356x445 - portrait 4:5. The stored photo is whatever the
member sent, in whatever shape: a landscape upload has to be cover-drawn into
that frame, which throws away 40% of its width, and the crop is decided in CSS
where nobody can see it. This module makes one portrait file per photo, so the
frame has something already shaped for it.

Two rules, and both exist because the alternative is worse than the defect:

  * NEVER UPSCALE. The derivative is written at the largest size the source can
    support, capped at TARGET_W x TARGET_H. A 480x360 upload produces a 288x360
    portrait, not a fabricated 720x900 one: an upscaled derivative would
    reintroduce exactly the softness this file exists to remove.
  * BEST EFFORT. Every failure returns None. The caller keeps photo_url, the
    upload succeeds, and the teaser falls back to the original. A teaser
    improvement must never be able to refuse a member.

The crop position uses the face box the upload path already computes, so the
head stays in the portrait rather than the frame centring on the chest. Without
a box the subject sits slightly above centre, which is where a portrait puts it.
"""
from __future__ import annotations

import io
from typing import Any, Optional

from PIL import Image

# 2x the 356x445 teaser frame, so the frame does not upscale this file at DPR2.
TARGET_W, TARGET_H = 720, 900
ASPECT = TARGET_W / TARGET_H  # 0.8, i.e. 4:5
QUALITY = 88
_SOURCE_FORMATS = ("JPEG", "PNG", "WEBP")


def _crop_box(w: int, h: int, face_box: Any = None) -> tuple[int, int, int, int]:
    """The largest 4:5 region of the frame, positioned on the face when known."""
    if w / h > ASPECT:  # wider than 4:5: keep the full height, crop the sides
        cw, ch = int(round(h * ASPECT)), h
    else:  # taller than 4:5: keep the full width, crop top and bottom
        cw, ch = w, int(round(w / ASPECT))
    cw, ch = max(1, min(cw, w)), max(1, min(ch, h))
    left = (w - cw) // 2
    top = (h - ch) // 3  # head slightly above centre
    if isinstance(face_box, (list, tuple)) and len(face_box) == 4:
        try:
            _fx, fy, _fw, fh = (float(v) for v in face_box)
            centre_y = fy + fh / 2.0
            top = int(round(centre_y - ch * 0.45))
        except (TypeError, ValueError):
            pass
    top = max(0, min(h - ch, top))
    return left, top, cw, ch


def derive_portrait(data: bytes, face_box: Any = None) -> Optional[bytes]:
    """Return a 4:5 JPEG for the teaser frame, or None if it cannot be made."""
    if not data:
        return None
    try:
        source = Image.open(io.BytesIO(data), formats=_SOURCE_FORMATS)
        source.load()
        image = source.convert("RGB")
        w, h = image.size
        if w < 8 or h < 8:
            return None
        left, top, cw, ch = _crop_box(w, h, face_box)
        portrait = image.crop((left, top, left + cw, top + ch))
        # Cap at the target and never go above 1.0: a small source stays small.
        scale = min(1.0, TARGET_W / cw, TARGET_H / ch)
        out_size = (max(1, int(round(cw * scale))), max(1, int(round(ch * scale))))
        if out_size != portrait.size:
            portrait = portrait.resize(out_size, Image.LANCZOS)
        buffer = io.BytesIO()
        portrait.save(buffer, format="JPEG", quality=QUALITY, optimize=True, progressive=True)
        return buffer.getvalue() or None
    except Exception:
        return None

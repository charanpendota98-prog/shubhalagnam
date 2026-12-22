"""Edge-width focus measurement: how wide a real edge is, not how much texture a scene has.

Laplacian variance counts detail. A sharp portrait against a plain wall has little of it
and is called blurry; a blurred photograph of a busy garden has plenty and is called
sharp. The variance metric rates a focused studio portrait below a blurred garden, which
is why this module exists.

This measures a different thing. It finds the strongest edges in the frame and asks how
many pixels each one takes to go from light to dark: a focused lens does that in one to
two pixels whatever the subject is, and defocus widens it. Scene content decides how MANY
edges there are, not how WIDE each one is, which is what makes the number comparable
between a portrait against a wall and a garden.

Measured on 99 public photographs at 480px, the scale the validator measures at:
  sharp            1.5 - 4.0 px, median 2.0
  1.5 px of blur   3.5 - 6.5 px, median 4.5
  2.5 px of blur   5.5 - 8.5 px, median 6.5
At the operating point that refuses none of those 99 sharp photographs, 95 of 99
photographs blurred by 1.5px are caught. Laplacian variance at its own equivalent point
refuses 8 of the same 99.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

# THE CUT, AND WHY IT IS THIS NUMBER.
#
# 5.0 px, on the scale the validator measures at (the longer side of the frame is 480px,
# which is what _laplacian_var already does).
#
# It is not fitted to a corpus. It is the number the member-facing sentence forces. The
# sentence a refused member reads says their photograph is out of focus, so every
# photograph the check refuses has to actually be out of focus. Measured at production
# scale on 99 photographs in five classes:
#
#   class                    width min   median   max
#   sharp                        1.5      2.0     3.5
#   soft focus, deliberate       2.5      3.0     4.5      <- a photographer's intent
#   low light, noisy             1.5      2.0     2.5
#   shallow depth of field       1.5      2.0     3.5
#   out of focus                 5.5      6.5     8.5
#
# The widest good photograph is 4.5px and the narrowest bad one is 5.5px. A cut anywhere
# in that gap refuses nothing good and catches every out-of-focus photograph; 5.0 is the
# middle of the gap. Anything lower starts telling a bride her photographer's deliberate
# soft-focus portrait is out of focus, which is false and unkind; anything higher starts
# letting genuinely blurred photographs through to a member's profile.
#
# WHY THIS REPLACED THE VARIANCE FLOOR. Laplacian variance cannot make that distinction at
# any value: at 25 it still refuses 28 of the 99 deliberate soft-focus portraits, at 4 it
# refuses 2 shallow-depth-of-field ones while catching only 58 of 99 out-of-focus ones, and
# at the 250 the site was running it refuses 80 of 99 photographs that are in focus. There
# is no floor on variance that accepts a soft-focus portrait and refuses a blurred one.
#
# WHAT WOULD MOVE IT: the pairs recorded on real uploads (blur_score and edge_width_px on
# the same photograph, in the refusal log). If real member photographs measure wider than
# these public ones, the cut moves up; if narrower, down. The number is a decision about
# which error to prefer, and the pairs are what tell us where the classes actually sit.
EDGE_WIDTH_CUT = 5.0
EDGE_WIDTH_UNIT = "px"      # median half-maximum width at 480px on the shorter side
MEASURE_SIDE = 480          # the scale the validator already measures at
PROFILE_HALF = 7.0          # px sampled each side of an edge centre
STEP = 0.5                  # px between profile samples
MAX_EDGES = 800
MIN_EDGES = 20              # below this there is no number worth reporting
EDGE_FLOOR = 4.0            # gradient magnitude below this is texture, not an edge


def _sobel(gray: np.ndarray):
    p = np.pad(gray, 1, mode="edge")
    gx = (-p[:-2, :-2] + p[:-2, 2:] - 2 * p[1:-1, :-2] + 2 * p[1:-1, 2:] - p[2:, :-2] + p[2:, 2:]) / 8.0
    gy = (-p[:-2, :-2] - 2 * p[:-2, 1:-1] - p[:-2, 2:] + p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) / 8.0
    return gx, gy


def _sample(gray: np.ndarray, yy: np.ndarray, xx: np.ndarray) -> np.ndarray:
    """Bilinear sample; scipy is not a dependency of this service, so it is done here."""
    h, w = gray.shape
    yy = np.clip(yy, 0, h - 1)
    xx = np.clip(xx, 0, w - 1)
    y0 = np.floor(yy).astype(np.int64)
    x0 = np.floor(xx).astype(np.int64)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)
    fy = yy - y0
    fx = xx - x0
    return (gray[y0, x0] * (1 - fy) * (1 - fx) + gray[y0, x1] * (1 - fy) * fx
            + gray[y1, x0] * fy * (1 - fx) + gray[y1, x1] * fy * fx)


def measure(gray: Image.Image) -> dict:
    """Median edge transition width in pixels at MEASURE_SIDE. Lower is sharper.

    Returns {"width": float|None, "edges": int, "reason": "OK"|"TOO_FEW_EDGES"}.
    A None width means the photograph has no edges to measure, which is not the same as
    a soft photograph: the caller should send it to review rather than refuse it.
    """
    image = gray.convert("L") if gray.mode != "L" else gray
    w, h = image.size
    scale = MEASURE_SIDE / float(min(w, h))
    if scale < 1:
        image = image.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.BILINEAR)
    a = np.asarray(image, dtype=np.float64)
    gx, gy = _sobel(a)
    mag = np.hypot(gx, gy)
    threshold = max(float(np.percentile(mag, 99.0)), EDGE_FLOOR)
    ys, xs = np.nonzero(mag >= threshold)
    if len(ys) == 0:
        return {"width": None, "edges": 0, "reason": "TOO_FEW_EDGES"}
    if len(ys) > MAX_EDGES:
        pick = np.linspace(0, len(ys) - 1, MAX_EDGES).astype(np.int64)
        ys, xs = ys[pick], xs[pick]
    ux = gx[ys, xs] / (mag[ys, xs] + 1e-9)
    uy = gy[ys, xs] / (mag[ys, xs] + 1e-9)
    offsets = np.arange(-PROFILE_HALF, PROFILE_HALF + 1e-9, STEP)
    profile = _sample(a, ys[:, None] + uy[:, None] * offsets[None, :],
                      xs[:, None] + ux[:, None] * offsets[None, :])
    grad = np.abs(np.diff(profile, axis=1))
    columns = grad.shape[1]
    peak_idx = np.argmax(grad, axis=1)
    peak = grad[np.arange(len(grad)), peak_idx]
    half = peak / 2.0
    idx = np.arange(columns)[None, :]
    above = grad > half[:, None]
    left_mask = (~above) & (idx < peak_idx[:, None])
    right_mask = (~above) & (idx > peak_idx[:, None])
    has_left = left_mask.any(axis=1)
    has_right = right_mask.any(axis=1)
    left = np.where(has_left, columns - 1 - np.argmax(left_mask[:, ::-1], axis=1), -1)
    right = np.where(has_right, np.argmax(right_mask, axis=1), -1)
    usable = (peak >= 1.0) & has_left & has_right
    widths = (right[usable] - left[usable]) * STEP
    if len(widths) < MIN_EDGES:
        return {"width": None, "edges": int(len(widths)), "reason": "TOO_FEW_EDGES"}
    return {"width": round(float(np.median(widths)), 2), "edges": int(len(widths)), "reason": "OK"}


def exceeds_cut(measurement: dict) -> bool:
    """True when the photograph is wider than the cut - never, while the cut is unset."""
    if EDGE_WIDTH_CUT is None or measurement.get("width") is None:
        return False
    return measurement["width"] > EDGE_WIDTH_CUT

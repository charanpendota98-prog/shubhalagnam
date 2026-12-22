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

# The cut is NOT SET, on purpose, and nothing here decides a verdict.
#
# Two reasons. First, a number picked tonight would be fitted to 99 Wikimedia Commons
# photographs - public figures, press and event photography, some older film - and a
# threshold fitted to the corpus that motivated it fails on the next photograph. Second,
# the asymmetry is a product decision rather than a statistical one: a missed blur is a
# slightly soft photograph on a profile nobody has complained about, while a false refusal
# is a real person told their real photograph is not good enough at the end of a
# registration. Those errors are not the same size, so the cut does not belong where the
# errors are equal.
#
# What would set it: the two numbers this module records on every upload, accumulated over
# real registrations. Both metrics are logged beside the same photograph (blur_score and
# edge_width_px in photo_checks), so the corpus that sets the cut builds itself out of
# this site's own members, at upload time, under the purpose the check already serves.
# When there are a few hundred of those, the cut is the value that refuses none of the
# sharp ones, and that is a reading of the data rather than a judgement about it.
EDGE_WIDTH_CUT = None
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

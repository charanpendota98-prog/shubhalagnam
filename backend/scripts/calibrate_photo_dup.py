"""Calibrate photo_dup thresholds on a synthetic corpus.

What it can prove: the rule survives the changes a member makes to one photo
(re-encode, resize, small crop, brightness, 2 degree rotation, slight blur) and
it does not fire on different synthetic people, including a set that shares one
studio backdrop and one pose, which is the false-positive case that matters.

What it cannot prove: how similar two real different people's photographs are.
Synthetic portraits are simpler than photographs and share geometry, so this
corpus is a worst case for the false-positive side and an easy case for recall.
The detector stays review-only (a staff member looks, never an automatic
reject) until the rule is measured on real, consented, already-public profile
photos.

Run: python3 scripts/calibrate_photo_dup.py [--people 40] [--json]
"""
from __future__ import annotations

import argparse
import io
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

import photo_dup  # noqa: E402

W, H = 420, 560
SKINS = [(246, 214, 190), (232, 190, 160), (206, 160, 120), (168, 118, 84), (120, 80, 56)]
HAIRS = [(24, 20, 18), (60, 40, 28), (110, 70, 40), (30, 30, 34)]


def _studio_background(draw, studio: int):
    rng = random.Random(studio)
    base = (rng.randint(120, 235), rng.randint(120, 235), rng.randint(120, 235))
    for y in range(H):
        shade = int(-40 + 80 * y / H)
        draw.line([(0, y), (W, y)], fill=tuple(max(0, min(255, c + shade)) for c in base))
    draw.ellipse([W * 0.1, H * 0.05, W * 0.9, H * 0.95], outline=(250, 250, 250), width=3)


def portrait(seed: int, studio: int | None = None):
    """One synthetic portrait plus the face box a detector would report.

    Facial geometry (face width, eye spacing and size, nose length, mouth width,
    hair shape) varies with the seed, because two real people never share it.
    A same-studio group shares only the backdrop, the pose and the head size,
    which is the false-positive case that matters for duplicate detection."""
    rng = random.Random(seed)
    im = Image.new("RGB", (W, H), (240, 240, 240))
    d = ImageDraw.Draw(im)
    if studio is None:
        for y in range(H):
            t = y / H
            d.line([(0, y), (W, y)], fill=(int(30 + 180 * t), int(60 + 120 * (1 - t)), int(90 + 100 * t)))
        for _ in range(rng.randint(3, 6)):
            x, y = rng.randint(0, W), rng.randint(0, H)
            r = rng.randint(30, 90)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255)))
        cx = W // 2 + rng.randint(-20, 20)
    else:
        _studio_background(d, studio)
        cx = W // 2
    skin = SKINS[seed % len(SKINS)]
    hair = HAIRS[(seed // len(SKINS)) % len(HAIRS)]
    d.ellipse([cx - 150, H - 190, cx + 150, H + 90], fill=(rng.randint(20, 200), rng.randint(20, 200), rng.randint(20, 200)))
    rx = rng.randint(58, 86)
    ry = rng.randint(92, 116)
    cy = rng.randint(200, 226)
    top = cy - ry
    d.ellipse([cx - rx - 14, top - 22, cx + rx + 14, cy + 40], fill=hair)
    d.ellipse([cx - rx, top, cx + rx, cy + ry - 60], fill=skin)
    d.ellipse([cx - rx + 6, cy + ry - 120, cx + rx - 6, cy + ry - 40], fill=skin)
    ey = top + int(ry * rng.uniform(0.48, 0.60))
    spacing = rng.randint(20, 38)
    eye_w = rng.randint(6, 12)
    eye_h = max(4, int(eye_w * rng.uniform(0.5, 0.8)))
    for dx in (-spacing, spacing):
        d.ellipse([cx + dx - eye_w, ey - eye_h, cx + dx + eye_w, ey + eye_h], fill=(255, 255, 255))
        d.ellipse([cx + dx - eye_w // 2, ey - eye_h // 2, cx + dx + eye_w // 2, ey + eye_h // 2], fill=(20, 20, 20))
        d.line([(cx + dx - eye_w - 4, ey - eye_h - 5), (cx + dx + eye_w + 4, ey - eye_h - 5)], fill=hair, width=3)
    nose_len = rng.randint(26, 58)
    d.line([(cx, ey + 4), (cx + rng.randint(-10, 10), ey + nose_len)], fill=(120, 90, 70), width=3)
    mouth_w = rng.randint(18, 46)
    mouth_y = ey + nose_len + rng.randint(6, 18)
    d.arc([cx - mouth_w, mouth_y, cx + mouth_w, mouth_y + rng.randint(14, 34)], 200, 340, fill=(140, 40, 40), width=4)
    detail = seed % 5
    if detail == 0:
        d.ellipse([cx - 5, ey - 40, cx + 5, ey - 30], fill=(200, 20, 40))
    elif detail == 1:
        d.line([(cx, ey - 52), (cx, ey - 26)], fill=(200, 60, 20), width=5)
    elif detail == 2:
        d.arc([cx - 34, mouth_y - 10, cx + 34, mouth_y + 60], 20, 160, fill=hair, width=8)
    elif detail == 3:
        d.rectangle([cx - spacing - 14, ey - 12, cx + spacing + 14, ey + 12], outline=(40, 40, 40), width=3)
    else:
        d.ellipse([cx - rx, top - 10, cx + rx, top + 30], fill=(rng.randint(30, 220), rng.randint(30, 220), rng.randint(30, 220)))
    return im, (cx - rx, top, 2 * rx, cy + ry - 60 - top)


def _encode(im: Image.Image, quality: int = 92) -> bytes:
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def variants(im: Image.Image, box) -> dict:
    """The same photo, changed the way members change one."""
    x, y, bw, bh = box
    out = {"original": (_encode(im), box)}
    out["reencoded_q55"] = (_encode(im, 55), box)
    small = im.resize((int(W * 0.6), int(H * 0.6)))
    out["resized_60"] = (_encode(small), tuple(v * 0.6 for v in box))
    cropped = im.crop((int(W * 0.08), int(H * 0.08), int(W * 0.92), int(H * 0.92)))
    out["crop_8pct"] = (_encode(cropped), (x - int(W * 0.08), y - int(H * 0.08), bw, bh))
    out["bright_12"] = (_encode(im.point(lambda v: min(255, int(v * 1.12)))), box)
    out["rotate_2deg"] = (_encode(im.rotate(2, expand=False, fillcolor=(240, 240, 240))), box)
    out["blur_1"] = (_encode(im.filter(ImageFilter.GaussianBlur(1.0))), box)
    return out


def build(people: int):
    bases = {}
    for i in range(people):
        bases[f"p{i}"] = portrait(i)
    for i in range(people, people + max(4, people // 4)):
        bases[f"s{i}"] = portrait(i, studio=i % 3)
    return bases


def evaluate(bases: dict) -> dict:
    fps = {name: photo_dup.fingerprint(_encode(im), box) for name, (im, box) in bases.items()}
    same, different = [], []
    for name, (im, box) in bases.items():
        for label, (data, vbox) in variants(im, box).items():
            if label == "original":
                continue
            same.append((name, label, photo_dup.compare(fps[name], photo_dup.fingerprint(data, vbox))))
    names = list(fps)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            different.append((a, b, photo_dup.compare(fps[a], fps[b])))
    return {"same": same, "different": different}


def report(result: dict) -> dict:
    same, diff = result["same"], result["different"]
    false_negatives = [s for s in same if photo_dup.rank(s[2]["verdict"]) < 2]
    false_positives = [d for d in diff if photo_dup.rank(d[2]["verdict"]) >= 2]
    similar_diff = [d for d in diff if photo_dup.rank(d[2]["verdict"]) == 1]
    same_studio_fp = [d for d in false_positives if d[0].startswith("s") or d[1].startswith("s")]
    return {
        "same_photo_pairs": len(same),
        "different_person_pairs": len(diff),
        "recall": round(1 - len(false_negatives) / max(1, len(same)), 4),
        "false_negative_rate": round(len(false_negatives) / max(1, len(same)), 4),
        "false_positive_rate": round(len(false_positives) / max(1, len(diff)), 4),
        "similar_but_not_flagged_rate": round(len(similar_diff) / max(1, len(diff)), 4),
        "same_studio_false_positives": len(same_studio_fp),
        "false_negatives": [[s[0], s[1], s[2]] for s in false_negatives],
        "false_positives": [[d[0], d[1], d[2]] for d in false_positives][:10],
        "similar_pairs": [[d[0], d[1], d[2]] for d in similar_diff][:10],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--people", type=int, default=40)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = report(evaluate(build(args.people)))
    if args.json:
        print(json.dumps(rep, indent=2))
        return 0
    print(f"same-photo pairs: {rep['same_photo_pairs']}  different-person pairs: {rep['different_person_pairs']}")
    print(f"recall {rep['recall']:.3f}  false-negative rate {rep['false_negative_rate']:.3f}"
          f"  false-positive rate {rep['false_positive_rate']:.4f}"
          f"  same-studio false positives {rep['same_studio_false_positives']}")
    print(f"'similar' on different people (review tag, never a block): {rep['similar_but_not_flagged_rate']:.4f}")
    for item in rep["false_negatives"]:
        print("  FN", item)
    for item in rep["false_positives"]:
        print("  FP", item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

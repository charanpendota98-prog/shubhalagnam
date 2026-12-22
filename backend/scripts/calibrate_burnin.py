#!/usr/bin/env python3
"""Measure the burned-in-text rule on a synthetic corpus.

The rule (photo_burnin.classify) turns the detector's regions into "what marking,
where" for a reviewer. This script builds the corpus it was measured on, runs the
detector over it, and prints what the rule does.

Every image is generated in memory from public-domain or drawn material. No
member photograph is read, copied or sampled: the only face in the corpus is the
NASA public-domain test fixture already in this repository.

    python3 scripts/calibrate_burnin.py --out /tmp/burnin.json
    python3 scripts/calibrate_burnin.py --out /tmp/burnin.json --report

Results append to the output file as JSON lines and are skipped on a rerun, so a
run that times out can be resumed. --report prints the summary only.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import photo_burnin  # noqa: E402
import photo_text  # noqa: E402

QUALITIES = (95, 85, 70, 50, 40)
FONT = HERE / 'tests/fixtures/fonts/NotoSansTelugu-Bold.ttf'
FIXTURE = HERE / 'tests/fixtures/nasa-astronaut.jpg'
SIZES = (1.0, 1.2, 1.5, 2.0, 2.5, 3.5, 5.0)   # overlay font size as a percentage of frame height


def _font(px: int):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(str(FONT), px)
    except Exception:
        return ImageFont.load_default()


def _save(im, quality: int) -> bytes:
    buf = io.BytesIO()
    im.convert('RGB').save(buf, format='JPEG', quality=quality)
    return buf.getvalue()


def _portrait(seed: int, patterned: bool = False):
    """A drawn portrait: a face-ish shape on a graded background."""
    import random
    from PIL import Image, ImageDraw
    rnd = random.Random(seed)
    w, h = 600, 800
    im = Image.new('RGB', (w, h), (214, 208, 200))
    d = ImageDraw.Draw(im)
    for y in range(h):
        shade = 200 - int(40 * y / h)
        d.line([(0, y), (w, y)], fill=(shade, shade - 6, shade - 12))
    if patterned:
        # a busy fabric-like background: arcs and dots, the shape of a printed
        # saree or a decorated backdrop, with no text in it
        for i in range(0, w, 26):
            d.arc([i, 40, i + 90, 260], 200, 340, fill=(150, 120, 90), width=3)
            d.arc([i - 30, 520, i + 70, 780], 20, 160, fill=(120, 100, 80), width=3)
        for _ in range(220):
            x, y = rnd.randrange(w), rnd.randrange(h)
            d.ellipse([x, y, x + 5, y + 5], fill=(180, 160, 130))
    d.ellipse([w * 0.28, h * 0.16, w * 0.72, h * 0.60], fill=(226, 192, 172))
    d.ellipse([w * 0.37, h * 0.30, w * 0.44, h * 0.345], fill=(55, 42, 38))
    d.ellipse([w * 0.56, h * 0.30, w * 0.63, h * 0.345], fill=(55, 42, 38))
    d.rectangle([w * 0.40, h * 0.70, w * 0.60, h * 0.98], fill=(64, 84, 132))
    px = im.load()
    for _ in range(w * h // 7):
        x, y = rnd.randrange(w), rnd.randrange(h)
        r, g, b = px[x, y]
        j = rnd.randint(-18, 18)
        px[x, y] = (max(0, min(255, r + j)), max(0, min(255, g + j)), max(0, min(255, b + j)))
    return im


def _card_photo(base):
    """The worst case for this rule: an honest member holding a printed card."""
    from PIL import Image, ImageDraw
    im = base.copy()
    w, h = im.size
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = int(w * 0.08), int(h * 0.60), int(w * 0.52), int(h * 0.93)
    d.rectangle([x0, y0, x1, y1], fill=(250, 246, 232), outline=(170, 140, 90), width=3)
    f = _font(int(h * 0.022))
    for i, line in enumerate(('Wedding Invitation', 'Synthetica One', 'with', 'Synthetica Two')):
        d.text((x0 + 12, y0 + 12 + i * int(h * 0.055)), line, font=f, fill=(90, 40, 40))
    return im


def _signboard(base):
    """An honest member photographed in front of a painted shop sign."""
    from PIL import Image, ImageDraw
    im = base.copy()
    w, h = im.size
    d = ImageDraw.Draw(im)
    d.rectangle([int(w * 0.04), int(h * 0.06), int(w * 0.96), int(h * 0.20)], fill=(248, 240, 214))
    f = _font(int(h * 0.045))
    d.text((int(w * 0.09), int(h * 0.09)), 'SRI LAKSHMI STORES', font=f, fill=(140, 30, 30))
    return im


def _overlay(base, kind: str, size_pct: float, alpha: int, text=None, colour=(255, 255, 255)):
    from PIL import Image, ImageDraw
    im = base.copy()
    w, h = im.size
    px = max(10, int(h * size_pct / 100.0))
    font = _font(px)
    layer = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fill = (colour[0], colour[1], colour[2], alpha)
    if kind == 'name_strip':
        d.text((int(w * 0.06), int(h * 0.90)), text or 'Synthetica One', font=font, fill=fill)
    elif kind == 'phone_strip':
        d.text((int(w * 0.20), int(h * 0.90)), text or '9876543210', font=font, fill=fill)
    elif kind == 'corner_mark':
        d.text((int(w * 0.66), int(h * 0.05)), text or 'STUDIO', font=font, fill=fill)
    elif kind == 'date_stamp':
        d.text((int(w * 0.72), int(h * 0.93)), text or '12.03.24', font=font, fill=fill)
    else:
        raise ValueError(kind)
    im = Image.alpha_composite(im.convert('RGBA'), layer).convert('RGB')
    return im


def _downscale(im, long_side=1024):
    from PIL import Image
    if max(im.size) <= long_side:
        return im
    im = im.copy()
    im.thumbnail((long_side, long_side))
    return im


def corpus():
    """Every image to measure, as (id, meta, PIL image)."""
    from PIL import Image
    astronaut = Image.open(FIXTURE).convert('RGB')
    drawn = _portrait(7)
    patterned = _portrait(11, patterned=True)
    bases = {'astronaut': astronaut, 'drawn': drawn}
    out = []
    # clean photos: the fixture, ten drawn portraits half of them on a busy
    # patterned background, and the same at every quality
    clean_bases = [('astronaut', astronaut), ('drawn', drawn), ('patterned', patterned)]
    for i in range(10):
        clean_bases.append(('drawn%d' % i, _portrait(100 + i, patterned=(i % 2 == 1))))
    for name, im in clean_bases:
        for q in QUALITIES:
            out.append(('%s-clean-q%d' % (name, q), {'group': 'clean', 'base': name, 'quality': q}, im))
    for q in (95, 85):
        out.append(('card-q%d' % q, {'group': 'card', 'base': 'astronaut', 'quality': q}, _card_photo(astronaut)))
        out.append(('card-drawn-q%d' % q, {'group': 'card', 'base': 'drawn', 'quality': q}, _card_photo(drawn)))
        out.append(('sign-q%d' % q, {'group': 'sign', 'base': 'astronaut', 'quality': q}, _signboard(astronaut)))
        out.append(('sign-drawn-q%d' % q, {'group': 'sign', 'base': 'drawn', 'quality': q}, _signboard(drawn)))
    # overlays at three sizes, opaque, at one quality: what size is caught
    for name, im in bases.items():
        for kind in ('name_strip', 'phone_strip', 'corner_mark', 'date_stamp'):
            for size in SIZES:
                out.append(('%s-%s-s%.1f-q85' % (name, kind, size),
                            {'group': 'size', 'base': name, 'kind': kind, 'size': size, 'quality': 85},
                            _overlay(im, kind, size, 255)))
    # the same size in other conditions: dark text on a pale wall, and Telugu
    for name, im in bases.items():
        out.append(('%s-dark-name-q85' % name,
                    {'group': 'contrast', 'base': name, 'kind': 'name_strip', 'size': 2.5, 'quality': 85},
                    _overlay(im, 'name_strip', 2.5, 255, colour=(20, 20, 20))))
        out.append(('%s-telugu-name-q85' % name,
                    {'group': 'contrast', 'base': name, 'kind': 'name_strip', 'size': 2.5, 'quality': 85},
                    _overlay(im, 'name_strip', 2.5, 255, text='సింథటికా వన్')))
    # semi-transparent overlays, the watermark case: how faint can it get
    for name, im in bases.items():
        for kind in ('corner_mark', 'date_stamp'):
            for alpha in (60, 35, 25, 15):
                out.append(('%s-%s-a%d-q85' % (name, kind, alpha),
                            {'group': 'alpha', 'base': name, 'kind': kind, 'size': 3.5,
                             'quality': 85, 'alpha': alpha},
                            _overlay(im, kind, 3.5, int(255 * alpha / 100.0))))
    # quality sweep at the middle size, plus a WhatsApp-style downscale
    for kind in ('name_strip', 'phone_strip', 'corner_mark', 'date_stamp'):
        for q in QUALITIES:
            out.append(('astronaut-%s-s3.5-q%d' % (kind, q),
                        {'group': 'quality', 'base': 'astronaut', 'kind': kind, 'size': 3.5, 'quality': q},
                        _overlay(astronaut, kind, 3.5, 255)))
        out.append(('astronaut-%s-s3.5-wa' % kind,
                    {'group': 'quality', 'base': 'astronaut', 'kind': kind, 'size': 3.5, 'quality': 55, 'wa': True},
                    _downscale(_overlay(astronaut, kind, 3.5, 255))))
    return out


def measure(items, out_path):
    done = set()
    if os.path.exists(out_path):
        for line in open(out_path, encoding='utf-8'):
            try:
                done.add(json.loads(line)['id'])
            except Exception:
                pass
    import cv2
    import numpy as np
    with open(out_path, 'a', encoding='utf-8') as handle:
        for name, meta, im in items:
            if name in done:
                continue
            data = _save(im, meta.get('quality', 85))
            arr = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
            payload = photo_text._detect(arr)
            result = photo_burnin.classify(payload)
            row = dict(meta, id=name, found=result['found'], result_kind=result['kind'],
                       regions=len(payload.get('regions') or []),
                       raw=payload.get('regions') or [],
                       detail=result['detail_en'])
            handle.write(json.dumps(row) + '\n')
            handle.flush()
            print('%-34s found=%-5s kind=%-14s regions=%d' % (name, result['found'], result['kind'], row['regions']))


def report(out_path):
    rows = [json.loads(l) for l in open(out_path, encoding='utf-8')]
    clean = [r for r in rows if r['group'] == 'clean']
    card = [r for r in rows if r['group'] == 'card']
    sign = [r for r in rows if r['group'] == 'sign']
    contrast = [r for r in rows if r['group'] == 'contrast']
    size = [r for r in rows if r['group'] == 'size']
    alpha = [r for r in rows if r['group'] == 'alpha']
    qual = [r for r in rows if r['group'] == 'quality']

    def rate(group, key=lambda r: True):
        subset = [r for r in group if key(r)]
        if not subset:
            return 'n/a'
        hit = sum(1 for r in subset if r['found'])
        return '%d/%d' % (hit, len(subset))

    print('\n=== false positives on clean photos ===')
    print('all clean bases, every quality: %s flagged' % rate(clean))
    for base in sorted({r['base'] for r in clean}):
        print('  %-12s %s' % (base, rate(clean, lambda r, b=base: r['base'] == b)))
    for r in clean:
        if r['found']:
            print('  FLAGGED CLEAN: %-22s kind=%s regions=%d  %s' % (r['id'], r['result_kind'], r['regions'], r['detail']))
    print('\n=== the honest member holding a printed card ===')
    print('card photos: %s flagged' % rate(card))
    for r in card:
        print('  %-22s found=%-5s kind=%s regions=%d' % (r['id'], r['found'], r['result_kind'], r['regions']))
    print('\n=== an honest member in front of a shop sign ===')
    print('sign photos: %s flagged' % rate(sign))
    for r in sign:
        print('  %-22s found=%-5s kind=%s regions=%d' % (r['id'], r['found'], r['result_kind'], r['regions']))
    print('\n=== dark text on a pale wall, and Telugu text (s2.5, q85) ===')
    for r in contrast:
        print('  %-22s found=%-5s kind=%s' % (r['id'], r['found'], r['result_kind']))
    print('\n=== is the reported position right (opaque, q85) ===')
    for kind in ('name_strip', 'phone_strip', 'corner_mark', 'date_stamp'):
        want = {'name_strip': 'bottom_strip', 'phone_strip': 'bottom_strip',
                'corner_mark': 'edge_mark', 'date_stamp': 'bottom_strip'}[kind]
        subset = [r for r in size if r['kind'] == kind]
        right = sum(1 for r in subset if r['result_kind'] == want)
        print('  %-12s %d/%d reported as %s' % (kind, right, len(subset), want))
    print('\n=== what size is caught (opaque, q85) ===')
    for kind in ('name_strip', 'phone_strip', 'corner_mark', 'date_stamp'):
        for base in ('astronaut', 'drawn'):
            cells = []
            for s in SIZES:
                subset = [r for r in size if r['kind'] == kind and r['base'] == base and r['size'] == s]
                cells.append('%s%%:%s' % (s, 'yes' if subset and subset[0]['found'] else 'no'))
            print('  %-12s %-12s %s' % (kind, base, '  '.join(cells)))
    print('\n=== how faint can the mark be (s3.5, q85) ===')
    for kind in ('corner_mark', 'date_stamp'):
        for a in (60, 35, 25, 15):
            subset = [r for r in alpha if r['kind'] == kind and r['alpha'] == a]
            hit = sum(1 for r in subset if r['found'])
            print('  %-12s %2d%% opacity: %d/%d caught' % (kind, a, hit, len(subset)))
    print('\n=== across JPEG quality and a WhatsApp-style downscale (s3.5) ===')
    for kind in ('name_strip', 'phone_strip', 'corner_mark', 'date_stamp'):
        cells = []
        for r in qual:
            if r['kind'] != kind:
                continue
            cells.append('%s:%s' % ('wa' if r.get('wa') else 'q%d' % r['quality'], 'yes' if r['found'] else 'no'))
        print('  %-12s %s' % (kind, '  '.join(cells)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='/tmp/burnin.json')
    ap.add_argument('--report', action='store_true')
    args = ap.parse_args()
    if not args.report:
        measure(corpus(), args.out)
    report(args.out)


if __name__ == '__main__':
    main()

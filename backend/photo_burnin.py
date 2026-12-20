"""Classify the text-like regions a photo carries, for a staff reviewer.

Detection only, and never a decision. A member's photo can legitimately contain
text: a studio's mark, a date stamp from the camera, a printed card in the
background. The rule here says what kind of marking was found and where it sits,
so a reviewer knows whether to look at the bottom strip, a corner, or across the
face, instead of scanning the whole frame.

The thresholds were measured on a synthetic corpus by
scripts/calibrate_burnin.py: clean portraits, and the same portraits with a name
or a phone number along the bottom, a corner mark, and a date stamp, at several
sizes and JPEG qualities down to the WhatsApp range. Run that script again after
any change; it prints the false-positive rate on clean photos, which is the
number that matters, because a rule that flags an honest member's photograph is
worse than no rule at all.

Nothing here recognizes characters. A region is a shape with a position, an
area, an aspect ratio and a count of separated blobs; that is all this rule and
the detector ever learn about what the text says.
"""
from __future__ import annotations

# A text line is many separated glyphs laid out along a line: a name, a phone
# number, a caption. Below this many blobs it is a mark, not a line.
LINE_MIN_BLOBS = 9
# Long and thin. A short word such as a logo stays under this.
LINE_MIN_ASPECT = 2.2
# A line covering less than this share of the frame is too small to read at the
# sizes a member's photo is shown at, so it is not worth a reviewer's attention.
LINE_MIN_AREA_PCT = 0.25
# Any marking worth mentioning covers at least this much of the frame.
MARK_MIN_AREA_PCT = 0.10
# Where a marking sits, measured from the region's own edges rather than its
# centre: the detector's box is expanded around the glyphs, which moves a centre
# toward the middle of the frame and made a corner mark read as an overlay.
# Bottom strip: the region's lower edge reaches into the bottom band and it is
# wide enough to be a caption. Edge: it touches any border of the frame.
STRIP_BOTTOM = 0.85
EDGE_BAND = 0.10

KIND_EN = {
    'bottom_strip': 'Text along the bottom of the photo',
    'edge_mark': 'A mark at the edge of the photo',
    'inside_frame': 'Text inside the photo, away from the edges',
    'none': 'No text-like marking found',
}
KIND_TE = {
    'bottom_strip': 'ఫోటో కింది భాగంలో అక్షరాలు',
    'edge_mark': 'ఫోటో అంచున ఒక గుర్తు',
    'inside_frame': 'ఫోటో లోపల, అంచులకు దూరంగా అక్షరాలు',
    'none': 'అక్షరాల లాంటి గుర్తు ఏదీ కనిపించలేదు',
}


def _region(row: dict, frame_w: int, frame_h: int) -> dict:
    """One detected region as the reviewer's rule sees it."""
    x0, y0 = int(row.get('x', 0)), int(row.get('y', 0))
    x1, y1 = int(row.get('x1', x0)), int(row.get('y1', y0))
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    long_, short = max(w, h), min(w, h)
    area_pct = (w * h) * 100.0 / float(max(1, frame_w * frame_h))
    aspect = long_ / float(short)
    cx, cy = (x0 + x1) / 2.0 / frame_w, (y0 + y1) / 2.0 / frame_h
    blobs = int(row.get('blobs') or 0)
    score = float(row.get('score') or 0.0)
    # Two separate questions. Where a region sits is geometry and is always
    # answerable. Whether it looks like a line of text or a single mark needs
    # the blob count, and a date stamp with eight glyphs sits below any line
    # bar, so it must never decide the position.
    line = (blobs >= LINE_MIN_BLOBS and aspect >= LINE_MIN_ASPECT)
    if y1 >= STRIP_BOTTOM * frame_h:
        kind = 'bottom_strip'
    elif min(x0, y0, frame_w - x1, frame_h - y1) <= EDGE_BAND * min(frame_w, frame_h):
        kind = 'edge_mark'
    else:
        kind = 'inside_frame'
    worth = area_pct >= (LINE_MIN_AREA_PCT if line else MARK_MIN_AREA_PCT)
    if not worth:
        kind = ''
    return {'kind': kind, 'is_line': line, 'area_pct': round(area_pct, 2),
            'aspect': round(aspect, 2), 'blobs': blobs, 'score': round(score, 3),
            'cx': round(cx, 3), 'cy': round(cy, 3), 'w': w, 'h': h, 'box': [x0, y0, x1, y1]}


def classify(payload: dict) -> dict:
    """What marking, if any, and where. Evidence for a person, never a decision.

    payload is the detector's own output: {'regions': [...], 'w': int, 'h': int}.
    A malformed payload says so rather than guessing at a finding.
    """
    if not isinstance(payload, dict):
        return {'kind': 'none', 'found': False, 'regions': [], 'detail_en': 'The text result was unreadable.',
                'detail_te': 'అక్షరాల ఫలితం చదవలేకపోయాం.', 'degraded': True}
    frame_w, frame_h = payload.get('w'), payload.get('h')
    rows = payload.get('regions')
    if not isinstance(frame_w, int) or not isinstance(frame_h, int) or frame_w <= 0 or frame_h <= 0 \
            or not isinstance(rows, list):
        return {'kind': 'none', 'found': False, 'regions': [], 'detail_en': 'The text result was unreadable.',
                'detail_te': 'అక్షరాల ఫలితం చదవలేకపోయాం.', 'degraded': True}
    seen = [_region(r, frame_w, frame_h) for r in rows if isinstance(r, dict)]
    worth = [r for r in seen if r['kind']]
    if not worth:
        return {'kind': 'none', 'found': False, 'regions': seen,
                'detail_en': KIND_EN['none'], 'detail_te': KIND_TE['none'], 'degraded': False}
    best = max(worth, key=lambda r: (r['is_line'], r['area_pct']))
    kind = best['kind']
    shape_en = 'a line of text' if best['is_line'] else 'a single mark or a short word'
    shape_te = 'అక్షరాల వరుస' if best['is_line'] else 'ఒకే గుర్తు లేదా చిన్న పదం'
    # What was seen, never what it might mean: no "watermark", no "fake", no
    # "possible". A reviewer reads this and then decides; the sentence must not
    # decide for them.
    detail_en = '%s, about %.1f%% of the frame, looks like %s.' % (KIND_EN[kind], best['area_pct'], shape_en)
    detail_te = '%s, ఫ్రేమ్‌లో సుమారు %.1f%%, %sలా ఉంది.' % (KIND_TE[kind], best['area_pct'], shape_te)
    return {'kind': kind, 'found': True, 'regions': seen, 'detail_en': detail_en,
            'detail_te': detail_te, 'degraded': False}

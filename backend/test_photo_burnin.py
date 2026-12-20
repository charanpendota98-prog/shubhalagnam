"""The burned-in-text rule: what it says, and what it refuses to say.

The rule reads the text detector's regions and tells a reviewer what kind of
marking a photo carries and where it sits. It never decides anything about the
member, so the cases here pin two things: the position it reports is the
position the region actually has, and a payload it cannot read produces "cannot
say", never a finding.

All images are the repository's public-domain fixture or drawn in memory.
"""
import io
import json
import os
from contextlib import contextmanager

os.environ['APP_ENV'] = 'development'
os.environ['TSAP_AUTH_MODE'] = 'enforce'
os.environ['EMAIL_MODE'] = 'mock'

import photo_burnin as B  # noqa: E402

FRAME = {'w': 600, 'h': 800}


def region(x, y, x1, y1, blobs=12, score=0.9):
    return {'score': score, 'w': float(x1 - x), 'h': float(y1 - y),
            'blobs': blobs, 'x': x, 'y': y, 'x1': x1, 'y1': y1}


def payload(*regions):
    return dict(FRAME, regions=list(regions))


def test_a_name_along_the_bottom_is_reported_as_the_bottom():
    out = B.classify(payload(region(40, 720, 300, 748)))
    assert out['found'] is True and out['kind'] == 'bottom_strip', out
    assert out['detail_en'] and out['detail_te'], out


def test_a_mark_in_a_corner_is_reported_at_the_edge():
    out = B.classify(payload(region(420, 40, 540, 62)))
    assert out['kind'] == 'edge_mark', out


def test_text_away_from_the_edges_says_so():
    out = B.classify(payload(region(180, 330, 400, 360)))
    assert out['kind'] == 'inside_frame', out


def test_a_date_stamp_with_few_glyphs_still_gets_its_position():
    # Eight separated marks is a date, not a line of text. The position must not
    # depend on that count, or a date stamp reads as "somewhere in the frame".
    out = B.classify(payload(region(430, 744, 540, 772, blobs=8)))
    assert out['kind'] == 'bottom_strip', out
    assert 'single mark' in out['detail_en'], out['detail_en']


def test_a_speck_below_the_floor_is_not_a_finding():
    out = B.classify(payload(region(10, 10, 30, 18, blobs=2)))
    assert out['found'] is False and out['kind'] == 'none', out


def test_no_regions_is_no_finding():
    out = B.classify(payload())
    assert out['found'] is False and out['regions'] == [], out


def test_an_unreadable_payload_says_it_could_not_be_read():
    for bad in (None, {}, {'w': 0, 'h': 0, 'regions': []}, {'w': 600, 'h': 800, 'regions': 'x'}):
        out = B.classify(bad)
        assert out['found'] is False and out['degraded'] is True, (bad, out)


def test_the_rule_returns_evidence_and_never_a_decision():
    out = B.classify(payload(region(40, 720, 300, 748)))
    # No field may read as a verdict on the member: this is a hint for a person.
    assert not any(k in out for k in ('reject', 'ok', 'approved', 'decision', 'action')), sorted(out)
    assert set(out) == {'kind', 'found', 'regions', 'detail_en', 'detail_te', 'degraded'}, sorted(out)


def test_the_detector_still_places_regions_where_the_rule_can_read_them():
    """The rule depends on the detector emitting a box. It did not before."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from pathlib import Path
    import photo_text
    fixture = Path(__file__).parent / 'tests/fixtures/nasa-astronaut.jpg'
    font_path = Path(__file__).parent / 'tests/fixtures/fonts/NotoSansTelugu-Bold.ttf'
    base = Image.open(fixture).convert('RGB')
    w, h = base.size
    layer = Image.new('RGBA', base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((int(w * 0.06), int(h * 0.90)), 'Synthetica One',
           font=ImageFont.truetype(str(font_path), int(h * 0.035)), fill=(255, 255, 255, 255))
    stamped = Image.alpha_composite(base.convert('RGBA'), layer).convert('RGB')
    for name, image, want in (('clean', base, False), ('stamped', stamped, True)):
        buf = io.BytesIO()
        image.save(buf, 'JPEG', quality=85)
        arr = cv2.imdecode(np.frombuffer(buf.getvalue(), dtype=np.uint8), cv2.IMREAD_COLOR)
        data = photo_text._detect(arr)
        for row in data['regions']:
            assert all(k in row for k in ('x', 'y', 'x1', 'y1')), (name, row)
        out = B.classify(data)
        assert out['found'] is want, (name, out)
        if want:
            assert data['regions'], 'the detector found nothing on the stamped photo'
            assert out['kind'] == 'bottom_strip', out


# ------------------------------------------------------------------ the review path

from pathlib import Path  # noqa: E402

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('photo-burnin')

from fastapi.testclient import TestClient  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {'X-Admin-Key': H.ADMIN_KEY}
KEYS = ('MANA_VIVAHA_SANDBOX', 'MANA_VIVAHA_SANDBOX_FACE_BYPASS', 'APP_ENV', 'MANA_VIVAHA_ENV',
        'NODE_ENV', 'SITE_URL', 'MANA_VIVAHA_SITE_URL', 'NEXT_PUBLIC_SITE_URL', 'APP_URL', 'CORS_ORIGINS')


@contextmanager
def sandbox():
    saved = {k: os.environ.get(k) for k in KEYS}
    try:
        for k in KEYS:
            os.environ.pop(k, None)
        os.environ['MANA_VIVAHA_SANDBOX'] = '1'
        os.environ['MANA_VIVAHA_SANDBOX_FACE_BYPASS'] = '1'
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _fixture():
    from PIL import Image
    return Image.open(Path(__file__).parent / 'tests/fixtures/nasa-astronaut.jpg').convert('RGB')


def _marked():
    """A short mark the upload gate passes but a reviewer should still see."""
    from PIL import ImageDraw, ImageFont
    im = _fixture()
    w, h = im.size
    d = ImageDraw.Draw(im)
    d.text((int(w * 0.10), int(h * 0.86)), 'AB',
           font=ImageFont.truetype(str(Path(__file__).parent / 'tests/fixtures/fonts/NotoSansTelugu-Bold.ttf'),
                                   int(h * 0.05)), fill=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=88)
    return buf.getvalue()


def _clean():
    buf = io.BytesIO()
    _fixture().save(buf, 'JPEG', quality=88)
    return buf.getvalue()


def register(idx, photo_bytes):
    payload = {
        'full_name': ['Synthetica One', 'Synthetica Two'][idx - 1],
        'gender': 'Bride' if idx % 2 else 'Groom',
        'religion': 'Hindu', 'consent_confirmed': 'true',
        'photo_consent_confirmed': 'true', 'photo_private': 'false',
        'age': 29, 'dob': '1997-01-01', 'height': "5'6\"",
        'caste': 'Kapu', 'sub_caste': '', 'gothram': 'Kashyapa',
        'star': 'Ashwini', 'rasi': 'Mesha', 'marital_status': 'Pelli Kaledu',
        'children': 'None', 'district': 'Hyderabad', 'state': 'TS',
        'education': 'B.Tech', 'job': 'Engineer', 'salary': '5-8 LPA',
        'father_name': 'Synthetic Father', 'mother_name': 'Synthetic Mother',
        'about_myself': 'Synthetic profile written only to exercise the burned-in-text hint in an isolated store.',
        'phone': '9%09d' % (710000000 + idx), 'password': 'Password123!',
    }
    return client.post('/api/register', data=payload,
                       files={'photo_file': ('p%d.jpg' % idx, photo_bytes, 'image/jpeg')})


def test_a_mark_the_gate_passes_still_reaches_the_reviewer():
    M.DB_USERS[:] = []
    M._reindex_users()
    with sandbox():
        made = register(1, _marked())
    assert made.status_code == 200, made.text
    profile = M._find_user(made.json()['tsap_id'])
    hints = profile.get('photo_staff_hints') or {}
    assert hints.get('text_hint'), hints
    assert hints['text_hint']['kind'] == 'bottom_strip', hints['text_hint']
    assert hints['text_hint']['detail_en'] and hints['text_hint']['detail_te'], hints['text_hint']
    # The member-readable checks must not carry it, and neither may the response.
    assert 'text_hint' not in (profile.get('photo_checks') or {}), sorted(profile.get('photo_checks') or {})
    assert 'text_hint' not in json.dumps(made.json()), made.json()


def test_the_reviewer_row_carries_the_hint_in_both_languages():
    rows = client.get('/api/admin/photos/pending', headers=ADMIN).json()['queue']
    row = next(r for r in rows if r['text_hint_en'])
    assert row['text_hint_kind'] == 'bottom_strip', row
    assert row['text_hint_te'] and 'ఫోటో' in row['text_hint_te'], row
    # A hint, never a decision: no reject reason, no status, no action.
    assert not any(k in row for k in ('text_reject', 'text_action', 'text_status')), sorted(row)


def test_a_clean_photo_shows_the_reviewer_nothing():
    with sandbox():
        made = register(2, _clean())
    assert made.status_code == 200, made.text
    profile = M._find_user(made.json()['tsap_id'])
    assert 'text_hint' not in (profile.get('photo_staff_hints') or {}), profile.get('photo_staff_hints')
    rows = client.get('/api/admin/photos/pending', headers=ADMIN).json()['queue']
    row = next(r for r in rows if r['tsap_id'] == made.json()['tsap_id'])
    assert row['text_hint_en'] == '' and row['text_hint_te'] == '', row


def test_a_result_the_rule_cannot_read_produces_no_hint_at_all():
    assert M._text_hint_of({'hint': B.classify(None)}) is None
    assert M._text_hint_of({'hint': B.classify({'w': 0, 'h': 0, 'regions': []})}) is None
    assert M._text_hint_of({}) is None
    assert M._text_hint_of({'hint': {'found': False}}) is None


def test_the_stored_hint_has_no_field_that_could_read_as_a_verdict():
    profile = next(u for u in M.DB_USERS if (u.get('photo_staff_hints') or {}).get('text_hint'))
    hint = profile['photo_staff_hints']['text_hint']
    assert set(hint) <= {'kind', 'detail_en', 'detail_te', 'area_pct', 'box'}, sorted(hint)


if __name__ == '__main__':
    passed = failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                passed += 1
                print('  ✅ %s' % name)
            except AssertionError as exc:
                failed += 1
                print('  ❌ %s  → %s' % (name, exc))
    print('\n%d passed, %d failed' % (passed, failed))
    raise SystemExit(1 if failed else 0)

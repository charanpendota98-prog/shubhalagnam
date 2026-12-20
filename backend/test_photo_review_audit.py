"""Every photo/selfie review click leaves one audit line; a refused click leaves none."""
import json
import os
from pathlib import Path
from unittest.mock import patch
os.environ['TSAP_AUTH_MODE'] = 'enforce'
from test_storage import isolate_test_stores
isolate_test_stores('photo-review-audit')
from fastapi.testclient import TestClient
from PIL import Image
import hardening as H
import main as M

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {'X-Admin-Key': H.ADMIN_KEY}
AUDIT = Path(os.environ['CONTROL_AUDIT_FILE'])


def lines():
    if not AUDIT.exists():
        return []
    return [json.loads(row) for row in AUDIT.read_text(encoding='utf-8').splitlines() if row.strip()]


def reviews():
    return [e for e in lines() if e.get('action') == 'control_photo_review']


def profile():
    u = {'tsap_id': 'AUDIT-ONLY', 'full_name': 'Synthetic Person', 'photo_private': True,
         'photo_url': '/photos/audit-photo-A.jpg', 'photo_urls': ['/photos/audit-photo-A.jpg'],
         'photo_status': 'pending'}
    M.DB_USERS[:] = [u]
    M._reindex_users()
    Path(M.PHOTO_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
    Image.new('RGB', (40, 50), (100, 120, 140)).save(Path(M.PHOTO_MEDIA_DIR) / 'audit-photo-A.jpg')
    return u


def queued():
    r = client.get('/api/admin/photos/pending', headers=ADMIN)
    assert r.status_code == 200, r.text
    return next(it for it in r.json()['queue'] if it['kind'] == 'photo')


def decide(it, decision='approved', **extra):
    return client.post('/api/admin/photos/review', headers=ADMIN, json={
        'tsap_id': it['tsap_id'], 'kind': 'photo', 'revision': it['revision'],
        'decision': decision, **extra})


def test_approved_click_writes_exactly_one_line():
    profile(); it = queued()
    before = len(reviews())
    with patch.object(M, '_regenerate_profile_card', return_value=True), \
         patch.object(M, '_persist_core_state', return_value=True):
        assert decide(it).status_code == 200
    got = reviews()
    assert len(got) == before + 1, got
    e = got[-1]
    assert e['action'] == 'control_photo_review'
    assert e['actor'] in ('owner', 'staff'), e
    assert e['at']
    assert e['meta']['tsap_id'] == 'AUDIT-ONLY'
    assert e['meta']['kind'] == 'photo'
    assert e['meta']['decision'] == 'approved'
    assert e['meta']['revision'] == it['revision']
    assert e['meta']['status'] == 'approved'


def test_rejected_click_records_the_reason_and_status():
    profile(); it = queued()
    with patch.object(M, '_regenerate_profile_card', return_value=True), \
         patch.object(M, '_persist_core_state', return_value=True):
        assert decide(it, 'rejected', reason='Group photo', reason_te='గ్రూప్ ఫోటో').status_code == 200
    e = reviews()[-1]
    assert e['meta']['decision'] == 'rejected'
    assert e['meta']['status'] == 'rejected'
    assert e['meta']['reason'] == 'Group photo'


def test_a_503_writes_no_line_and_leaves_the_row_pending():
    u = profile(); it = queued()
    before = len(reviews())
    with patch.object(M, '_regenerate_profile_card', return_value=True), \
         patch.object(M, '_persist_core_state', return_value=False):
        assert decide(it).status_code == 503
    assert len(reviews()) == before, "a failed save must not be recorded as a decision"
    assert u['photo_status'] == 'pending'


def test_a_refused_click_writes_no_line():
    profile(); it = queued()
    before = len(reviews())
    assert decide({**it, 'revision': ''}).status_code == 409
    assert decide(it, 'maybe').status_code == 400
    assert decide({**it, 'tsap_id': 'NOBODY'}).status_code == 404
    assert len(reviews()) == before, "only a durable decision may be audited"


def test_selfie_click_is_audited_with_its_own_kind():
    u = profile()
    u['selfie_url'] = '/photos/audit-selfie-A.jpg'
    u['selfie_status'] = 'pending'
    Image.new('RGB', (40, 50), (90, 110, 130)).save(Path(M.PHOTO_MEDIA_DIR) / 'audit-selfie-A.jpg')
    r = client.get('/api/admin/photos/pending', headers=ADMIN)
    it = next(x for x in r.json()['queue'] if x['kind'] == 'selfie')
    with patch.object(M, '_persist_core_state', return_value=True):
        assert client.post('/api/admin/photos/review', headers=ADMIN, json={
            'tsap_id': it['tsap_id'], 'kind': 'selfie', 'revision': it['revision'],
            'decision': 'approved'}).status_code == 200
    e = reviews()[-1]
    assert e['meta']['kind'] == 'selfie' and e['meta']['status'] == 'approved'


if __name__ == '__main__':
    tests = [v for k, v in list(globals().items()) if k.startswith('test_') and callable(v)]
    for test in tests:
        test(); print('PASS', test.__name__)
    print(f'RESULT: {len(tests)} passed / 0 failed')

#!/usr/bin/env python3
"""The rejection stamp is written after the decision, inside the lock, and only there.

A reviewer's click writes the decision, then emails the member, then stamps the record
with what was sent. The decision write must come first so a retry after a crash meets the
revision check and gets 409 instead of reaching the mail code; the stamp write must come
after the email, because the stamp records what the email said. Both happen inside
_PHOTO_REVIEW_LOCK, so the concurrency invariant holds.

This pins the ORDER rather than a count of writes. A count drifts the next time someone
adds a write for a good reason; the order is the thing that actually matters. An approval
writes once: its stamp is not what stops a second approval email, the revision check is.

All media and profiles are isolated.
"""
import os
import threading

os.environ['TSAP_AUTH_MODE'] = 'enforce'
from test_storage import isolate_test_stores
isolate_test_stores('photo-mail-stamp-order')
from fastapi.testclient import TestClient
from PIL import Image
from pathlib import Path
from unittest.mock import patch
import copy
import hardening as H
import main as M

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {'X-Admin-Key': H.ADMIN_KEY}


def profile():
    u = {'tsap_id': 'STAMP-ORDER', 'full_name': 'Synthetic Person', 'photo_private': True,
         'photo_url': '/photos/stamp-photo-A.jpg', 'photo_urls': ['/photos/stamp-photo-A.jpg'],
         'photo_status': 'pending'}
    M.DB_USERS[:] = [u]
    M._reindex_users()
    Path(M.PHOTO_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
    Image.new('RGB', (40, 50), (100, 120, 140)).save(Path(M.PHOTO_MEDIA_DIR) / 'stamp-photo-A.jpg')
    return u


def queued():
    r = client.get('/api/admin/photos/pending', headers=ADMIN)
    assert r.status_code == 200, r.text
    return next(it for it in r.json()['queue'] if it['kind'] == 'photo')


def decide(it, decision='approved', **extra):
    return client.post('/api/admin/photos/review', headers=ADMIN, json={
        'tsap_id': it['tsap_id'], 'kind': it['kind'], 'revision': it['revision'],
        'decision': decision, **extra})


def _lock_is_held_elsewhere():
    """True when another thread cannot take the review lock, i.e. this one holds it."""
    got = []

    def probe():
        took = M._PHOTO_REVIEW_LOCK.acquire(timeout=0.2)
        got.append(took)
        if took:
            M._PHOTO_REVIEW_LOCK.release()

    t = threading.Thread(target=probe)
    t.start()
    t.join()
    return got == [False]


def test_a_rejection_writes_the_decision_then_emails_then_stamps():
    u = profile()
    it = queued()
    order = []

    def persist():
        order.append('persist')
        assert _lock_is_held_elsewhere(), 'a persist must happen inside the review lock'
        return True

    def send(_u):
        order.append('mail')
        return {'ok': True, 'to': 'member@example.com', 'detail': 'sent'}

    with patch.object(M, '_regenerate_profile_card', return_value=True), \
         patch.object(M, '_persist_core_state', side_effect=persist), \
         patch.object(M.photo_reject_mail, 'send_reject_email', side_effect=send):
        r = decide(it, 'rejected', reason='Unclear')

    assert r.status_code == 200, r.text
    assert order == ['persist', 'mail', 'persist'], order
    assert u['photo_status'] == 'rejected'
    stamp = u.get('photo_reject_mail') or {}
    assert stamp.get('state') == 'sent' and stamp.get('to') == 'member@example.com', stamp


def test_an_approval_writes_the_decision_once():
    u = profile()
    it = queued()
    with patch.object(M, '_regenerate_profile_card', return_value=True), \
         patch.object(M, '_persist_core_state', return_value=True) as persist, \
         patch.object(M.photo_approve_mail, 'send_approve_email',
                      return_value={'ok': True, 'to': 'member@example.com', 'detail': 'sent'}):
        r = decide(it, 'approved')
    assert r.status_code == 200, r.text
    assert persist.call_count == 1, persist.call_count
    assert u['photo_status'] == 'approved'


def test_a_retry_after_the_decision_never_reaches_the_mail_code():
    u = profile()
    it = queued()
    sent = []
    with patch.object(M, '_regenerate_profile_card', return_value=True), \
         patch.object(M, '_persist_core_state', return_value=True), \
         patch.object(M.photo_approve_mail, 'send_approve_email',
                      side_effect=lambda _u: (sent.append(1), {'ok': True, 'to': 'x@example.com'})[1]):
        assert decide(it, 'approved').status_code == 200
        assert decide(it, 'approved').status_code == 409
    assert len(sent) == 1, 'the revision check, not the stamp, must stop the second email'


if __name__ == '__main__':
    import pytest
    raise SystemExit(pytest.main([__file__, '-q']))

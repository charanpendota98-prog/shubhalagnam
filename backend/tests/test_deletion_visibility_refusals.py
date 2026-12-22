"""Deleting an account must end its sessions and kill its outstanding contact QR.

Neither had a test: the QR invalidation and the session revocation could both be
deleted with the suite green, and a QR that still resolves after a member deletes
is the thing a member would call a data leak.
"""
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('deletion-visibility-refusals')
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-deletion-secret-' + 'x' * 32)
from fastapi.testclient import TestClient  # noqa: E402

import contact_reveal  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app)


def _member(tsap_id: str, phone: str) -> dict:
    return {'tsap_id': tsap_id, 'full_name': tsap_id, 'phone': phone,
            'credits': 3, 'plan': 'FREE', 'status': 'approved',
            'is_approved': True, 'is_active': True}


@pytest.fixture
def deleting_member(monkeypatch):
    users_before = list(M.DB_USERS)
    interests_before = list(M.DB_INTERESTS)
    viewer = _member('MV-DEL-VIEWER', '9876500080')
    target = _member('MV-DEL-TARGET', '9876500081')
    M.DB_USERS[:] = [viewer, target]
    M._reindex_users()
    M.DB_INTERESTS[:] = [{'from_id': viewer['tsap_id'], 'to_id': target['tsap_id'],
                          'status': 'accepted'}]
    yield viewer, target
    M.DB_USERS[:] = users_before
    M.DB_INTERESTS[:] = interests_before
    M._reindex_users()


def _delete(member: dict):
    return CLIENT.post('/api/user/delete-account',
                       headers={'x-tsap-token': H.sign_token(member['tsap_id'])},
                       json={'tsap_id': member['tsap_id'], 'intent': 'delete',
                             'reason': 'other'})


def test_a_contact_qr_issued_before_deletion_does_not_resolve(deleting_member):
    viewer, target = deleting_member
    issued = contact_reveal.issue_token(viewer['tsap_id'], target['tsap_id'])
    assert issued['ok'] is True, issued
    assert _delete(target).status_code == 200
    # The interest row is revoked by the same request; pass the still-accepted row
    # so the token invalidation is the only thing that can refuse this resolve.
    still_accepted = [{'from_id': viewer['tsap_id'], 'to_id': target['tsap_id'],
                       'status': 'accepted'}]
    resolved = contact_reveal.resolve_token(issued['token'], viewer['tsap_id'],
                                            still_accepted, lambda a, b: False)
    assert resolved['ok'] is False, resolved


def test_a_session_signed_before_deletion_stops_verifying(deleting_member):
    _, target = deleting_member
    token = H.sign_token(target['tsap_id'])
    assert H.verify_token(token) is not None
    assert _delete(target).status_code == 200
    assert H.verify_token(token) is None

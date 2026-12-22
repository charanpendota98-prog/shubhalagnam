"""Only the member who owns a pay order may verify it.

The route calls require_owner with the order's owner, and nothing tested that a
second member's token is refused: removing the call left the suite green, so any
caller who knows an order id could drive its verification.
"""
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('pay-verify-ownership')
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-ownership-secret-' + 'x' * 32)
from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import paypro as P  # noqa: E402

CLIENT = TestClient(M.app)


@pytest.fixture
def owned_order(monkeypatch):
    users_before = list(M.DB_USERS)
    owner = {'tsap_id': 'MV-OWNER-A', 'full_name': 'Owner', 'phone': '9876500060',
             'credits': 3, 'plan': 'FREE', 'status': 'approved',
             'is_approved': True, 'is_active': True}
    other = {'tsap_id': 'MV-OTHER-B', 'full_name': 'Other', 'phone': '9876500061',
             'credits': 3, 'plan': 'FREE', 'status': 'approved',
             'is_approved': True, 'is_active': True}
    M.DB_USERS[:] = [owner, other]
    M._reindex_users()
    po = {'id': 'pay_ord_owner', 'tsap_id': 'MV-OWNER-A', 'status': 'created',
          'final_amount': 99, 'amount': 99, 'purpose': 'credits', 'ref': 'S_99',
          'rzp_order_id': 'order_owner', 'created_at': P._now(), 'offer_code': ''}
    monkeypatch.setattr(P, 'PAY_ORDERS', [po])
    monkeypatch.setattr(P, 'RECEIPTS', {})
    monkeypatch.setattr(P, 'PAYMENT_INDEX', {})
    yield owner, other, po
    M.DB_USERS[:] = users_before
    M._reindex_users()


def _verify(tsap_id: str):
    return CLIENT.post('/api/pay/verify', headers={'x-tsap-token': H.sign_token(tsap_id)},
                       json={'order_id': 'pay_ord_owner', 'razorpay_order_id': 'order_owner',
                             'razorpay_payment_id': 'pay_owner', 'razorpay_signature': 'deadbeef'})


def test_another_members_token_cannot_verify_the_order(owned_order):
    _, other, _ = owned_order
    response = _verify(other['tsap_id'])
    assert response.status_code == 403, response.text
    assert response.json()['detail']['reason'] == 'not_record_owner', response.text


def test_the_owner_is_refused_for_the_signature_not_the_ownership(owned_order):
    owner, _, _ = owned_order
    response = _verify(owner['tsap_id'])
    assert response.status_code == 400, response.text

"""A Razorpay signature that does not match must never fulfil.

test_capture_provider_binding always signs correctly: it proves what happens to a
well-signed capture, never that an unsigned or mis-signed one is refused. The
phonepe and ccavenue webhooks already have forged-signature tests; this is the
same refusal for the checkout verify path.
"""
import hashlib
import hmac
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('pay-verify-signature-refusal')
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-signature-secret-' + 'x' * 32)
import main as M  # noqa: E402
import paypro as P  # noqa: E402


@pytest.fixture
def order(monkeypatch):
    monkeypatch.setattr(P, 'pay_config', lambda: {'mode': 'razorpay'})
    monkeypatch.setattr(P, '_secret', lambda: 'signature-secret')
    monkeypatch.setattr(M, '_persist_core_state', lambda: True)
    monkeypatch.setattr(P, '_persist', lambda: True)
    users_before, payments_before = list(M.DB_USERS), list(M.DB_PAYMENTS)
    user = {'tsap_id': 'MV-SIG', 'credits': 3, 'plan': 'FREE'}
    M.DB_USERS[:] = [user]
    M.DB_PAYMENTS[:] = []
    M._reindex_users()
    po = {'id': 'FICTIONAL-ORDER', 'tsap_id': 'MV-SIG', 'status': 'created',
          'final_amount': 99, 'amount': 99, 'purpose': 'credits', 'ref': 'S_99',
          'rzp_order_id': 'order_sig', 'created_at': P._now(), 'offer_code': ''}
    monkeypatch.setattr(P, 'PAY_ORDERS', [po])
    monkeypatch.setattr(P, 'RECEIPTS', {})
    monkeypatch.setattr(P, 'PAYMENT_INDEX', {})
    yield po, user
    M.DB_USERS[:] = users_before
    M.DB_PAYMENTS[:] = payments_before
    M._reindex_users()


def _sign(secret: bytes, payload: bytes) -> str:
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def test_a_signature_over_a_different_payment_is_refused(order, monkeypatch):
    po, user = order
    monkeypatch.setattr(P, 'fulfill_order', lambda *a: pytest.fail('mis-signed capture fulfilled'))
    wrong = _sign(b'signature-secret', b'order_sig|pay_someone_else')
    result = P.verify_payment('FICTIONAL-ORDER', 'order_sig', 'pay_sig', wrong)
    assert result['success'] is False and result['reason'] == 'bad_signature', result
    assert user['credits'] == 3 and po['status'] == 'created', (user, po)


def test_a_signature_from_the_wrong_secret_is_refused(order, monkeypatch):
    po, user = order
    monkeypatch.setattr(P, 'fulfill_order', lambda *a: pytest.fail('forged capture fulfilled'))
    forged = _sign(b'not-our-secret', b'order_sig|pay_sig')
    result = P.verify_payment('FICTIONAL-ORDER', 'order_sig', 'pay_sig', forged)
    assert result['success'] is False and result['reason'] == 'bad_signature', result
    assert user['credits'] == 3 and po['status'] == 'created', (user, po)


def test_an_empty_signature_is_refused(order, monkeypatch):
    po, user = order
    monkeypatch.setattr(P, 'fulfill_order', lambda *a: pytest.fail('unsigned capture fulfilled'))
    result = P.verify_payment('FICTIONAL-ORDER', 'order_sig', 'pay_sig', '')
    assert result['success'] is False, result
    assert user['credits'] == 3 and po['status'] == 'created', (user, po)

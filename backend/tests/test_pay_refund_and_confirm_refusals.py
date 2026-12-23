"""Refund and manual confirm must refuse what they were written to refuse.

Three refusals had no test: the admin gate on the refund route, the UTR format on
manual confirm, and refunding an order that was never paid. Each guard could be
deleted with the suite staying green.
"""
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('pay-refund-confirm-refusals')
# dev_mode() must be off for the admin gate to be real: no WA_TEST_FAST, auth enforced.
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-refund-secret-' + 'x' * 32,
                  ADMIN_KEY='isolated-admin-key-' + 'x' * 32)
os.environ.pop('WA_TEST_FAST', None)
from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import paypro as P  # noqa: E402

CLIENT = TestClient(M.app)


@pytest.fixture
def unpaid_order(monkeypatch):
    users_before = list(M.DB_USERS)
    M.DB_USERS[:] = [{'tsap_id': 'MV-REFUND', 'full_name': 'Refund Member',
                      'phone': '9876500070', 'credits': 3, 'plan': 'FREE',
                      'status': 'approved', 'is_approved': True, 'is_active': True}]
    M._reindex_users()
    po = {'id': 'pay_ord_refund', 'tsap_id': 'MV-REFUND', 'status': 'created',
          'final_amount': 99, 'amount': 99, 'purpose': 'credits', 'ref': 'S_99',
          'rzp_order_id': 'order_refund', 'created_at': P._now(), 'offer_code': ''}
    monkeypatch.setattr(P, 'PAY_ORDERS', [po])
    monkeypatch.setattr(P, 'RECEIPTS', {})
    monkeypatch.setattr(P, 'PAYMENT_INDEX', {})
    yield po
    M.DB_USERS[:] = users_before
    M._reindex_users()


def test_refund_without_the_admin_key_is_refused(unpaid_order):
    response = CLIENT.post('/api/admin/payments/pay_ord_refund/refund',
                           json={'reason': 'customer_request', 'note': 'UPI return 123456789012'})
    assert response.status_code == 403, response.text


def test_refund_with_the_admin_key_still_refuses_an_unpaid_order(unpaid_order):
    response = CLIENT.post('/api/admin/payments/pay_ord_refund/refund',
                           headers={'x-admin-key': H.ADMIN_KEY},
                           json={'reason': 'customer_request', 'note': 'UPI return 123456789012'})
    assert response.status_code == 400, response.text


def test_confirm_refuses_a_malformed_utr(unpaid_order):
    result = P.confirm_manual('pay_ord_refund', '123')
    assert result['success'] is False and result['reason'] == 'utr_invalid', result


def test_refund_refuses_an_order_that_was_never_paid(unpaid_order):
    result = P.refund_order('pay_ord_refund', 'customer_request', 'UPI return 123456789012')
    assert result['success'] is False and result['reason'] == 'not_paid', result

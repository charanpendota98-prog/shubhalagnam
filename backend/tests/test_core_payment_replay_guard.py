"""A payment the core history already records as paid must never be credited twice.

The checkout ledger is written after the core snapshot, so a crash between the
two leaves the ledger saying "created" while the core history says paid. These
tests seed exactly that state - no fault harness, just the two stores as the
crash leaves them - and present the same payment again through the verify path
and through the provider webhook.

What they require: a duplicate answer, no second set of credits, and a ledger
that ends up paid so an admin refund does not answer not_paid to a member who
did pay.
"""
import copy
import hashlib
import hmac
import json
import logging
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('core-payment-replay-guard')
os.environ.update(
    APP_ENV='test',
    TSAP_AUTH_MODE='enforce',
    TSAP_AUTH_SECRET='isolated-replay-secret-' + 'x' * 32,
)
import main as M  # noqa: E402
import paypro as P  # noqa: E402

ORDER_ID = 'pay_ord_replay'
PAYMENT_ID = 'pay_replay_once'
UID = 'MV-REPLAY'


@pytest.fixture
def crashed_checkout(monkeypatch):
    """The state a crash between the two writes leaves behind.

    The core history says the payment is paid and the member holds the plan;
    the checkout ledger still says the order was never paid.
    """
    # Checkout configured for this test only: other suites build their child
    # environments from os.environ, and a leaked key would send them to the
    # provider.
    monkeypatch.setenv('RAZORPAY_KEY_ID', 'rzp_test_replay')
    monkeypatch.setenv('RAZORPAY_KEY_SECRET', 'replay-secret')
    users_before = copy.deepcopy(M.DB_USERS)
    payments_before = copy.deepcopy(M.DB_PAYMENTS)
    user = {'tsap_id': UID, 'full_name': 'Replay Member', 'gender': 'Groom',
            'phone': '9876500050', 'credits': 8, 'plan': 'S_99',
            'status': 'approved', 'is_approved': True, 'is_active': True}
    M.DB_USERS[:] = [user]
    M._reindex_users()
    M.DB_PAYMENTS[:] = [{'order_id': ORDER_ID, 'pay_order_id': ORDER_ID, 'tsap_id': UID,
                         'user_id': UID, 'amount': 99, 'original_amount': 99,
                         'purpose': 'credits', 'kind': 'credits', 'ref': 'S_99',
                         'plan': 'S_99', 'status': 'paid', 'payment_id': PAYMENT_ID,
                         'paid_via': 'razorpay', 'paid_at': '2026-12-22T09:00:00'}]
    order = {'id': ORDER_ID, 'tsap_id': UID, 'purpose': 'credits', 'ref': 'S_99',
             'amount': 99, 'final_amount': 99, 'status': 'created', 'payment_id': '',
             'rzp_order_id': 'order_replay', 'created_at': P._now(), 'offer_code': '',
             'receipt': None}
    monkeypatch.setattr(P, 'PAY_ORDERS', [order])
    monkeypatch.setattr(P, 'RECEIPTS', {})
    monkeypatch.setattr(P, 'PAYMENT_INDEX', {})
    yield order, user
    M.DB_USERS[:] = users_before
    M.DB_PAYMENTS[:] = payments_before
    M._reindex_users()


def signature() -> str:
    return hmac.new(b'replay-secret', b'order_replay|' + PAYMENT_ID.encode(),
                    hashlib.sha256).hexdigest()


def captured_event() -> dict:
    return {'event': 'payment.captured', 'payload': {'payment': {'entity': {
        'id': PAYMENT_ID, 'order_id': 'order_replay', 'amount': 9900,
        'currency': 'INR', 'status': 'captured'}}}}


def test_verify_answers_duplicate_for_a_payment_the_core_already_records(crashed_checkout):
    _, user = crashed_checkout
    result = P.verify_payment(ORDER_ID, 'order_replay', PAYMENT_ID, signature())
    assert result['success'] is True, result
    assert result.get('duplicate') is True, result
    assert result['receipt']['payment_id'] == PAYMENT_ID, result
    assert user['credits'] == 8, user


def test_webhook_answers_duplicate_for_a_payment_the_core_already_records(crashed_checkout):
    _, user = crashed_checkout
    result = P.handle_razorpay_webhook(captured_event())
    assert result.get('ok') is True, result
    assert result.get('duplicate') is True, result
    assert user['credits'] == 8, user


def test_duplicate_answer_leaves_the_ledger_paid(crashed_checkout):
    order, _ = crashed_checkout
    P.verify_payment(ORDER_ID, 'order_replay', PAYMENT_ID, signature())
    assert order['status'] == 'paid', order
    assert order['payment_id'] == PAYMENT_ID, order
    on_disk = json.loads(Path(P.PERSIST_FILE).read_text(encoding='utf-8'))
    assert on_disk['orders'][0]['status'] == 'paid', on_disk['orders']
    assert PAYMENT_ID in on_disk['payment_index'], on_disk['payment_index']


def test_ledger_repair_failure_is_logged_and_does_not_change_the_answer(crashed_checkout, monkeypatch, caplog):
    order, user = crashed_checkout
    monkeypatch.setattr(P, '_persist', lambda: False)
    with caplog.at_level(logging.ERROR, logger='tsap'):
        result = P.verify_payment(ORDER_ID, 'order_replay', PAYMENT_ID, signature())
    assert result['success'] is True, result
    assert result.get('duplicate') is True, result
    assert user['credits'] == 8, user
    assert order['status'] == 'created', order
    assert any('ledger repair failed' in record.getMessage() for record in caplog.records), caplog.text

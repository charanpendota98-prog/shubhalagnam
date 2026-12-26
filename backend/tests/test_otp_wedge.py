"""A stranger's guesses must not spend a member's OTP budget, and no failure may delete the code.

The defect this holds: one DB_OTPS[phone] record was the code, the throttle and the attempt
counter at once, the counter was keyed on the phone number anyone can type, and every failure
path deleted the whole record. Measured on the pre-fix tree: an unauthenticated caller sent a
code for a member's phone, guessed six times, and the member's own correct code then answered
400 "Request a login OTP first" - while the abuse row said "0123" and nothing else, so support
read it as the member's own doing. Repeatable, and the same record backs password reset.

These tests drive the routes as two different clients (a different User-Agent is a different
client identity) and assert the member's code survives the stranger's guesses.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('otp-wedge')
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-otp-wedge-' + 'x' * 32,
                  MEMBER_COOKIE_SESSIONS='0', TSAP_RATE_LIMIT='0')
from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app)
PHONE = '9876500123'
STRANGER = {'user-agent': 'stranger-client/1.0'}
MEMBER = {'user-agent': 'member-phone/1.0'}


def seed():
    M.DB_USERS[:] = [{'tsap_id': 'MV-OTP-ONE', 'full_name': 'Probe Member', 'phone': PHONE,
                      'credits': 0, 'plan': 'FREE', 'status': 'approved', 'is_approved': True,
                      'is_active': True, 'phone_verified': False}]
    M._reindex_users()
    M.DB_OTPS.clear()
    M.VERIFIED_PHONES.clear()
    H.ABUSE['events'].clear()
    for key in list(H.ABUSE):
        if isinstance(H.ABUSE[key], int):
            H.ABUSE[key] = 0


def delivery_ok(store):
    def send(phone, code, users):
        store['code'] = code
        return {'ok': True, 'channel': 'test'}
    return send


def send_code(headers, purpose='login'):
    return CLIENT.post('/api/otp/send', json={'phone': PHONE, 'purpose': purpose}, headers=headers)


def verify_code(code, headers):
    return CLIENT.post('/api/otp/verify', json={'phone': PHONE, 'code': code}, headers=headers)


def test_a_strangers_guesses_do_not_spend_the_members_budget():
    seed()
    store = {}
    M.otp_channel_send = delivery_ok(store)
    assert send_code(STRANGER).status_code == 200
    code = store['code']
    for _ in range(5):
        assert verify_code('0000', STRANGER).status_code == 400
    answer = verify_code(code, MEMBER)
    assert answer.status_code == 200, f"the member's own code was refused after a stranger's guesses: {answer.text}"
    assert next(u for u in M.DB_USERS if u['phone'] == PHONE)['phone_verified'] is True


def test_the_stranger_is_locked_out_and_the_member_is_not():
    seed()
    store = {}
    M.otp_channel_send = delivery_ok(store)
    assert send_code(STRANGER).status_code == 200
    code = store['code']
    statuses = [verify_code('0000', STRANGER).status_code for _ in range(6)]
    assert statuses[:5] == [400] * 5 and statuses[5] == 429, statuses
    assert verify_code('0000', STRANGER).status_code == 429, 'a locked-out client must stay locked out'
    assert verify_code(code, MEMBER).status_code == 200, 'the member must still be able to verify'


def test_distributed_guessing_spends_the_code_and_the_member_can_reissue():
    seed()
    store = {}
    M.otp_channel_send = delivery_ok(store)
    assert send_code(STRANGER).status_code == 200
    first_code = store['code']
    for n in range(21):
        verify_code('0000', {'user-agent': f'distributed-{n}/1.0'})
    spent = verify_code(first_code, MEMBER)
    assert spent.status_code == 429, f'a code must not survive unlimited distributed guessing: {spent.status_code}'
    assert M.DB_OTPS.get(PHONE) is not None, 'the record must not be deleted; the member still needs to reissue'
    again = send_code(MEMBER)
    assert again.status_code == 200, f'the member must be able to reissue: {again.text}'
    assert verify_code(store['code'], MEMBER).status_code == 200


def test_a_failed_delivery_keeps_the_attempt_history_without_starting_the_cooldown():
    """The hourly budget counts a failed attempt; the cooldown follows a delivered code only.

    Deleting the record on a failed delivery is the fail-open: anyone who could make delivery
    fail cleared the hourly cap. Keeping it must not also lock out a member whose code never
    arrived, so the cooldown stamp is written only after delivery answers ok.
    """
    seed()
    store = {}

    def undelivered(phone, code, users):
        store['code'] = code
        return {'ok': False, 'detail': 'no_channel'}

    M.otp_channel_send = undelivered
    failed = send_code(MEMBER)
    assert failed.status_code == 503, failed.status_code
    assert M.DB_OTPS.get(PHONE) is not None, 'a failed delivery cleared the attempt history'
    assert len(M.DB_OTPS[PHONE].get('history') or []) == 1, M.DB_OTPS.get(PHONE)
    # The stored code never reached the member: whatever is stored, it cannot verify.
    never_delivered = verify_code(store['code'], MEMBER)
    assert never_delivered.status_code in (400, 429), \
        f'a code that was never delivered verified: {never_delivered.status_code}'
    # An immediate retry is not refused; the cooldown has not started.
    retry = send_code(MEMBER)
    assert retry.status_code != 429, f'a failed delivery started the cooldown: {retry.text}'


def test_failed_deliveries_still_spend_the_hourly_budget():
    """Making delivery fail must not clear the hourly cap: the record counts every attempt."""
    seed()
    M.otp_channel_send = lambda phone, code, users: {'ok': False, 'detail': 'no_channel'}
    for _ in range(M._OTP_PHONE_HOURLY):
        assert send_code(MEMBER).status_code == 503
    capped = send_code(MEMBER)
    assert capped.status_code == 429, \
        f'the hourly cap was cleared by making delivery fail: {capped.status_code}'
    assert M.DB_OTPS.get(PHONE) is not None, 'the capped record must stay for the member to reissue'


def test_a_delivered_but_unsaved_code_is_not_reported_as_never_sent():
    seed()
    store = {}
    M.otp_channel_send = delivery_ok(store)
    real = M._persist_core_state
    M._persist_core_state = lambda: False
    try:
        answer = send_code(MEMBER)
    finally:
        M._persist_core_state = real
    assert answer.status_code == 503
    body = answer.json()
    text = str(body.get('detail') or body)
    assert 'already' in text.lower(), f'the member must be told a code may already have arrived: {text}'
    assert M.DB_OTPS.get(PHONE) is not None, 'the record must survive a failed persist'
    assert verify_code(store['code'], MEMBER).status_code == 200, 'the delivered code must still verify'


def test_a_wrong_guess_names_the_client_and_the_purpose():
    seed()
    store = {}
    M.otp_channel_send = delivery_ok(store)
    assert send_code(STRANGER).status_code == 200
    verify_code('0000', STRANGER)
    rows = [row for row in H.ABUSE['events'] if row['kind'] in ('otp_bad_code', 'otp_attempt_failed')]
    assert rows, f'a wrong guess wrote no trace: {list(H.ABUSE["events"])}'
    data = rows[-1].get('data') or {}
    assert data.get('purpose') == 'login', data
    assert data.get('client'), data
    assert rows[-1].get('where') == '0123'


def test_a_successful_send_is_counted():
    seed()
    M.otp_channel_send = delivery_ok({})
    assert send_code(MEMBER).status_code == 200
    assert H.ABUSE.get('otp_sent') == 1, f'otp_sent must count a delivered code: {H.ABUSE.get("otp_sent")}'


def test_the_reset_path_gets_the_same_protection():
    seed()
    store = {}
    M.otp_channel_send = delivery_ok(store)
    assert CLIENT.post('/api/auth/forgot', json={'phone': PHONE}, headers=STRANGER).status_code == 200
    code = store['code']
    for _ in range(5):
        CLIENT.post('/api/auth/reset', json={'phone': PHONE, 'code': '0000',
                                             'new_password': 'Str0ngPass!2026'}, headers=STRANGER)
    answer = CLIENT.post('/api/auth/reset', json={'phone': PHONE, 'code': code,
                                                  'new_password': 'Str0ngPass!2026'}, headers=MEMBER)
    assert answer.status_code == 200, f"the member's own reset code was refused after a stranger's guesses: {answer.text}"


def test_the_gate_refusal_is_traced():
    """A refusal that writes nothing down is indistinguishable from nobody trying."""
    seed()
    real = M._is_production_environment
    M._is_production_environment = lambda: True
    try:
        answer = send_code(MEMBER)
    finally:
        M._is_production_environment = real
    assert answer.status_code == 503
    rows = [row for row in H.ABUSE['events'] if row['kind'] == 'otp_gate_off']
    assert rows, f'the gate refused and wrote nothing down: {list(H.ABUSE["events"])}'
    assert (rows[-1].get('data') or {}).get('client'), rows[-1]
    assert H.ABUSE.get('otp_gate_off') == 1, H.ABUSE.get('otp_gate_off')


def test_the_hourly_cap_answers_with_a_number_and_both_languages():
    """The cooldown 429 carried retry_after; the hourly cap answered without one and in Telugu only.

    Measured rather than read: the cap is lowered for this test so the refusal is reachable in
    two sends, and the body is asserted to carry a positive retry_after and both languages.
    """
    seed()
    M.otp_channel_send = delivery_ok({})
    real = M._OTP_PHONE_HOURLY
    M._OTP_PHONE_HOURLY = 1
    try:
        assert send_code(MEMBER).status_code == 200
        # Clear the per-client cooldown so the next refusal can only be the hourly cap; the
        # hourly history stays, which is what the cap counts.
        M.DB_OTPS[PHONE]['sends_by_client'] = {}
        answer = send_code(MEMBER)
    finally:
        M._OTP_PHONE_HOURLY = real
    assert answer.status_code == 429, answer.text
    body = answer.json()
    assert isinstance(body.get('retry_after'), int) and body['retry_after'] > 0, body
    assert body.get('message_en'), f'the hourly cap answers in Telugu only: {body}'
    assert body.get('message_telugu'), body


def test_five_failed_deliveries_still_spend_the_hourly_budget():
    """The cap is reached by failing delivery, not only by succeeding at it.

    The record surviving a failure is asserted above at the store; this asserts the same
    property where a caller can see it. On the pre-fix tree the pop made the hourly cap fail
    open: measured with this file against main at 0e08aba8, six failing sends answered
    [503, 503, 503, 503, 503, 503], because every failure deleted the history it should have
    counted. Here the history is kept, so the sixth attempt is the cap rather than a fresh send.
    """
    seed()
    M.otp_channel_send = lambda phone, code, users: {'ok': False, 'detail': 'no_channel'}
    codes = [send_code(MEMBER).status_code for _ in range(6)]
    assert codes[:5] == [503] * 5, codes
    assert codes[5] == 429, f'a failed delivery must still spend the hourly budget: {codes}'

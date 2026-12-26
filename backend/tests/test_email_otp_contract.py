"""The email code family gets the same contract as the phone code.

Measured on the branch tree before this change:
 - a failed delivery restored the pre-send record, so the attempt never entered the address's
   hourly history and the 5/hour budget could be cleared by making delivery fail;
 - the record was written and persisted before send_email with no delivered flag, so a code
   that never left the server could verify;
 - the cooldown and the 5/hour budget were keyed on the address, so a stranger who knew a
   member's address could burn both and block that member's own recovery mail;
 - six wrong guesses deleted the member's live code along with its history.

These tests drive the routes as two different clients (a different User-Agent is a different
client identity) and assert the four properties instead of the row's presence.
"""
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('email-otp-contract')
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-email-otp-' + 'x' * 32,
                  MEMBER_COOKIE_SESSIONS='0', TSAP_RATE_LIMIT='0')
from fastapi.testclient import TestClient  # noqa: E402

import email_channel  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app)
ADDR = 'member.recovery@example.com'
KEY = M._EMAIL_KEY_PREFIX + ADDR
STRANGER = {'user-agent': 'stranger-client/1.0'}
MEMBER = {'user-agent': 'member-phone/1.0'}
PASSWORD = 'Old-pass-2026!'
NEW_PASSWORD = 'Fresh-pass-2026!'


def seed():
    M.DB_USERS[:] = [{
        'tsap_id': 'MV-EMAIL-ONE', 'full_name': 'Probe Member', 'phone': '9876500123',
        'email': ADDR, 'email_verified': True,
        'password_hash': M._hash_password_blocking(PASSWORD),
        'credits': 0, 'plan': 'FREE', 'status': 'approved', 'is_approved': True,
        'is_active': True, 'phone_verified': True,
    }]
    M._reindex_users()
    for key in [k for k in list(M.DB_OTPS) if str(k).startswith('email:') or k == '_email_global']:
        M.DB_OTPS.pop(key, None)
    M._EMAIL_IP_HITS.clear()
    H.ABUSE['events'].clear()
    for name in list(H.ABUSE):
        if isinstance(H.ABUSE[name], int):
            H.ABUSE[name] = 0


def deliver_to(store, ok=True):
    """Capture the code the way a provider would see it; ok=False is a delivery failure."""
    def send(to, subject, text):
        match = re.search(r'\b(\d{8})\b', text or '')
        store['code'] = match.group(1) if match else ''
        store['to'] = to
        return {'ok': ok, 'channel': 'email', 'detail': 'test' if ok else 'provider_down'}
    return send


def request_code(headers=None):
    return CLIENT.post('/api/auth/forgot-email', json={'email': ADDR}, headers=headers or MEMBER)


def reset_with(code, headers=None):
    return CLIENT.post('/api/auth/reset-email',
                       json={'email': ADDR, 'code': code, 'new_password': NEW_PASSWORD},
                       headers=headers or MEMBER)


def test_a_failed_delivery_keeps_the_hourly_attempt_history():
    """Making delivery fail must not clear the per-address 5/hour budget."""
    seed()
    M.email_channel.send_email = deliver_to({}, ok=False)
    for _ in range(M._EMAIL_HOURLY if hasattr(M, '_EMAIL_HOURLY') else 5):
        assert request_code().status_code == 503
    capped = request_code()
    assert capped.status_code == 429, (
        f'the hourly cap was cleared by making delivery fail: {capped.status_code}')
    assert M.DB_OTPS.get(KEY) is not None, 'the capped record must stay for the member to reissue'


def test_an_immediate_retry_after_a_failed_delivery_is_not_refused():
    """A member whose code never arrived must not wait out a cooldown."""
    seed()
    M.email_channel.send_email = deliver_to({}, ok=False)
    assert request_code().status_code == 503
    retry = request_code()
    assert retry.status_code != 429, f'a failed delivery started the cooldown: {retry.text}'


def test_a_code_that_was_never_delivered_cannot_verify():
    """Whatever is stored, a code that never left the server must not verify."""
    seed()
    store = {}
    M.email_channel.send_email = deliver_to(store, ok=False)
    assert request_code().status_code == 503
    assert store.get('code'), 'the test transport saw no code to try'
    answer = reset_with(store['code'])
    assert answer.status_code in (400, 429), (
        f'a code that was never delivered verified: {answer.status_code} {answer.text[:160]}')
    probe = next(u for u in M.DB_USERS if u['tsap_id'] == 'MV-EMAIL-ONE')
    assert M._check_password_blocking(PASSWORD, probe['password_hash']), \
        'the password changed on an undelivered code'


def test_a_strangers_wrong_guesses_do_not_destroy_the_members_code():
    """The counter belongs to the client: the stranger locks out, the member still verifies."""
    seed()
    store = {}
    M.email_channel.send_email = deliver_to(store)
    assert request_code(STRANGER).status_code == 200
    code = store['code']
    statuses = [reset_with('00000000', STRANGER).status_code for _ in range(6)]
    assert statuses[:5] == [400] * 5 and statuses[5] == 429, statuses
    answer = reset_with(code, MEMBER)
    assert answer.status_code == 200, (
        f"the member's own code was destroyed by a stranger's guesses: {answer.text[:160]}")


def test_distributed_guessing_spends_the_code_and_the_member_can_reissue():
    """A code must not survive unlimited guessing, and spending it must not delete the record."""
    seed()
    store = {}
    M.email_channel.send_email = deliver_to(store)
    assert request_code(STRANGER).status_code == 200
    first_code = store['code']
    for n in range(21):
        reset_with('00000000', {'user-agent': f'distributed-{n}/1.0'})
        # The per-IP guard is deliberately unchanged and shared, so it is cleared between calls
        # here: this test measures the code's own budget, not the network's.
        M._EMAIL_IP_HITS.clear()
    spent = reset_with(first_code, MEMBER)
    assert spent.status_code == 429, (
        f'a code survived unlimited distributed guessing: {spent.status_code}')
    assert M.DB_OTPS.get(KEY) is not None, 'the record must not be deleted; the member still reissues'
    again = request_code(MEMBER)
    assert again.status_code == 200, f'the member must be able to reissue: {again.text}'
    assert reset_with(store['code'], MEMBER).status_code == 200


def test_the_cooldown_belongs_to_the_client_not_the_address():
    """A stranger's send must not block the member's own recovery mail."""
    seed()
    store = {}
    M.email_channel.send_email = deliver_to(store)
    assert request_code(STRANGER).status_code == 200
    answer = request_code(MEMBER)
    assert answer.status_code == 200, (
        f'a stranger blocked the member address for a minute: {answer.text[:160]}')
    held = request_code(STRANGER)
    assert held.status_code == 429, f'the sender was not held to its own cooldown: {held.text[:120]}'


def test_a_failed_delivery_still_counts_in_the_global_daily_cap():
    """The global 90/day counter is left counting every attempt, delivered or not."""
    seed()
    M.email_channel.send_email = deliver_to({}, ok=False)
    before = int((M.DB_OTPS.get('_email_global') or {}).get('count', 0))
    assert request_code().status_code == 503
    after = int(M.DB_OTPS['_email_global']['count'])
    assert after == before + 1, (before, after)

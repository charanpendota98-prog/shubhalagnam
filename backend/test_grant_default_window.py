"""A named grant ends, and a blank days field means 30 days, not forever.

The member's own screen lets her name one person and, if she wants, a number of
days. Leaving that box empty used to mean a grant with no expiry at all - a
default she never saw, and the widest one on offer. The decision is that a grant
that never ends has to be something she asked for in words, so:

  * blank means GRANT_DEFAULT_DAYS (30);
  * an explicit number is honoured from 1 to GRANT_MAX_DAYS (365);
  * zero, a negative number and anything above the maximum are refused, not
    silently turned into the default;
  * the row always carries an expiry, so the list she reads shows an end date.

Rows already stored without an expiry keep it. This changes what a new grant is,
not what an old one was, and the last check below pins that.

Synthetic members in an isolated store; no real record and no production database.
"""
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores('grant-default-window')
os.environ.update(TSAP_AUTH_MODE='prod', TSAP_AUTH_SECRET=secrets.token_hex(32),
                  APP_ENV='test', MEMBER_COOKIE_SESSIONS='0',
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))

import main as M
import profile_grants as G
from fastapi.testclient import TestClient
import hardening as H

OWNER, GRANTED = 'SYNWIN1', 'SYNWIN2'
M.DB_USERS[:] = [
    {'tsap_id': OWNER, 'phone': '9000077001', 'full_name': 'Synthetic Owner', 'gender': 'Bride',
     'status': 'approved', 'is_approved': True, 'is_active': True, 'dob': '1996-04-12',
     'birth_time': '04:35 AM', 'birth_place': 'Warangal', 'star': 'Rohini', 'rasi': 'Vrishabha',
     'gothram': 'Kashyapa', 'photo_private': True, 'privacy_mode': 'private',
     'email': 'ownerwin@example.invalid'},
    {'tsap_id': GRANTED, 'phone': '9000077002', 'full_name': 'Synthetic Granted', 'gender': 'Groom',
     'status': 'approved', 'is_approved': True, 'is_active': True,
     'email': 'grantedwin@example.invalid'},
]
M._reindex_users()
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H_OWNER = {'X-TSAP-Token': H.sign_token(OWNER)}

_real_now = G._now
checks = []


def check(label, actual, expected):
    checks.append((label, actual == expected, actual, expected))
    return actual


def days_left(record):
    when = datetime.fromisoformat(str(record.get('expires_at') or '').replace('Z', '+00:00'))
    return (when - _real_now()).total_seconds() / 86400.0


def near(label, actual, expected, tolerance=0.02):
    ok = actual is not None and abs(actual - expected) <= tolerance
    checks.append((label, ok, actual, expected))
    return ok


def refused(label, **kwargs):
    try:
        G.grant(OWNER, GRANTED, 'birth_details', **kwargs)
        check(label, 'granted', 'refused')
    except ValueError as error:
        check(label, 'refused', 'refused')
        return str(error)
    return ''


# ── the default is a window, not forever ────────────────────────────────────
blank = G.grant(OWNER, GRANTED, 'birth_details')
check('a blank days field stores an expiry at all', bool(blank.get('expires_at')), True)
near('a blank days field means 30 days', days_left(blank), G.GRANT_DEFAULT_DAYS)
check('the default is 30 days', G.GRANT_DEFAULT_DAYS, 30)
check('the maximum is 365 days', G.GRANT_MAX_DAYS, 365)

near('an explicit 1 day is 1 day', days_left(G.grant(OWNER, GRANTED, 'birth_details', days=1)), 1)
near('an explicit 30 days is 30 days', days_left(G.grant(OWNER, GRANTED, 'birth_details', days=30)), 30)
near('an explicit 365 days is 365 days', days_left(G.grant(OWNER, GRANTED, 'birth_details', days=365)), 365)
near('a numeric string is read as days', days_left(G.grant(OWNER, GRANTED, 'birth_details', days='30')), 30)
near('an empty string means the default', days_left(G.grant(OWNER, GRANTED, 'birth_details', days='')), 30)

message = refused('366 days is refused rather than clamped', days=366)
check('the refusal says what the range is', 'between 1 and 365' in message, True)
refused('zero days is refused', days=0)
refused('a negative number of days is refused', days=-5)
refused('a word is refused', days='soon')

# ── the window is real: the clock moves, the file does not ──────────────────
granted = G.grant(OWNER, GRANTED, 'birth_details', days=30)
G._now = lambda: _real_now() + timedelta(days=29)
check('still inside the window on day 29', G.active_grant(OWNER, GRANTED, 'birth_details') is not None, True)
G._now = lambda: _real_now() + timedelta(days=31)
check('outside the window on day 31', G.active_grant(OWNER, GRANTED, 'birth_details'), None)
G._now = _real_now

# ── the endpoint the member's page calls ────────────────────────────────────
body = client.post('/api/profile/%s/grants' % OWNER, headers=H_OWNER,
                   json={'viewer_id': GRANTED, 'field': 'photo'})
check('the page can grant without a number of days', body.status_code, 200)
near('and the grant it gets back ends in 30 days', days_left(body.json()['grant']), 30)
check('the end date is on the row the page lists',
      bool((body.json()['grant'] or {}).get('expires_at')), True)
check('a grant above the maximum is a 400, not a silent 365',
      client.post('/api/profile/%s/grants' % OWNER, headers=H_OWNER,
                  json={'viewer_id': GRANTED, 'field': 'photo', 'days': 366}).status_code, 400)
check('a grant for a year is accepted',
      client.post('/api/profile/%s/grants' % OWNER, headers=H_OWNER,
                  json={'viewer_id': GRANTED, 'field': 'photo', 'days': 365}).status_code, 200)
listed = [row for row in G.grants_for_owner(OWNER) if row.get('active')]
check('every live grant the member sees has an end date',
      all(str(row.get('expires_at') or '') for row in listed), True)

# ── an old row is not rewritten by this change ──────────────────────────────
# A grant stored before this rule existed keeps the expiry it was stored with, so
# nobody's access is silently shortened and nobody's is silently extended.
with G._LOCK:
    state = G._load()
    state.setdefault('grants', []).append({
        'id': 'legacy-forever', 'owner_id': OWNER, 'viewer_id': 'SYNWIN9', 'field': 'birth_details',
        'created_at': G._iso(), 'expires_at': '', 'revoked_at': '', 'note': 'stored before this rule'})
    G._save(state)
check('a grant stored with no expiry stays live', G.active_grant(OWNER, 'SYNWIN9', 'birth_details') is not None, True)
check('and a new grant for the same viewer gets an expiry',
      bool(G.grant(OWNER, 'SYNWIN9', 'birth_details').get('expires_at')), True)

failures = [row for row in checks if not row[1]]
print({'checks': len(checks), 'passed': len(checks) - len(failures), 'failures': failures})
assert not failures

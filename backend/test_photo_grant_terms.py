"""The three grant terms a member is promised, proved instead of described.

A member who keeps her photo to chosen people is promised three numbers and one
rule about them:

  1. she approves one viewer for 1 to 30 days, and 7 days is the default;
  2. the signed link that carries the photo is good for 1 minute to 1 hour, and
     30 minutes is the default;
  3. taking the grant back kills a link that was already handed out, because
     serving the photo re-checks the grant on the request itself.

Before this file each of those was true of one layer and not of the next. The
signed-link clamp lived at the route while the token function defaulted to an
hour and accepted seven days, so a caller that did not clamp minted a bearer URL
seven times longer than the promise. The approval window was clamped in the
function but a request for zero days became the seven-day default instead of the
one-day floor. And revocation was asserted once, inside a larger end-to-end
scenario, without ever proving the refused link still had time left on it - so
"revocation killed it" and "it had expired" were indistinguishable in the
evidence.

Every check below is on the wire or on a decoded token, never on the argument a
caller passed. The refusal bodies are compared as bytes, because a difference
between a revoked viewer and a stranger is itself the disclosure.
"""
import base64
import json
import os
import secrets
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores('photo-grant-terms')
os.environ.update(
    TSAP_AUTH_MODE='prod',
    TSAP_AUTH_SECRET=secrets.token_hex(32),
    APP_ENV='test',
    # The gate runs this suite with cookie sessions off, so an owner probe that
    # only sets a cookie would be an anonymous request here. Every caller below
    # sends its own token header instead.
    MEMBER_COOKIE_SESSIONS='0',
    ADMIN_KEY=secrets.token_hex(32),
    STAFF_KEY=secrets.token_hex(32),
    TSAP_API_KEY=secrets.token_hex(32),
)

import main as M
import ecosystem3 as E
import hardening as H
import profile_grants as G
from fastapi.testclient import TestClient
from PIL import Image

OWNER, VIEWER, STRANGER = 'SYNGT1', 'SYNGT2', 'SYNGT3'
PHOTO = 'grant-terms-synthetic.png'

owner = dict(tsap_id=OWNER, full_name='Synthetic owner', status='approved', is_approved=True,
             is_active=True, photo_private=True, privacy_mode='private',
             photo_status='approved', photo_url='/photos/' + PHOTO,
             photo_urls=['/photos/' + PHOTO])
viewer = dict(tsap_id=VIEWER, full_name='Synthetic viewer', status='approved',
              is_approved=True, is_active=True)
stranger = dict(tsap_id=STRANGER, full_name='Synthetic stranger', status='approved',
                is_approved=True, is_active=True)
M.DB_USERS[:] = [owner, viewer, stranger]
M._reindex_users()
M.DB_BLOCKS.clear()

root = Path(M.PHOTO_MEDIA_DIR)
root.mkdir(parents=True, exist_ok=True)
Image.new('RGB', (24, 24), (61, 82, 103)).save(root / PHOTO)
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H_OWNER = {'X-TSAP-Token': H.sign_token(OWNER)}
H_VIEWER = {'X-TSAP-Token': H.sign_token(VIEWER)}
H_STRANGER = {'X-TSAP-Token': H.sign_token(STRANGER)}

checks = []


def check(label, actual, expected):
    checks.append((label, actual == expected, actual, expected))
    return actual


def near(label, actual, expected, tolerance=0.02):
    ok = actual is not None and abs(actual - expected) <= tolerance
    checks.append((label, ok, actual, expected))
    return ok


def payload_of(token):
    body = str(token).split('.')[0]
    padded = body + '=' * (-len(body) % 4)
    return json.loads(base64.urlsafe_b64decode(padded.encode('ascii')).decode('utf-8'))


def seconds_left(token):
    """What the link itself says it has left, read out of the token we were given."""
    return int(payload_of(token)['exp']) - int(time.time())


def days_left(record):
    when = E._parse_iso(record.get('expires_at'))
    return (when - datetime.utcnow()).total_seconds() / 86400.0


def forged(filename, viewer_id, owner_id, expires_in):
    """A token signed with the real key but an expiry of our choosing.

    Used only to prove the verifier enforces the token's own exp, which cannot be
    observed otherwise inside a test that runs in a second.
    """
    payload = {'fn': filename, 'v': viewer_id, 'o': owner_id,
               'exp': int(time.time()) + expires_in}
    body = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(',', ':')).encode('utf-8')).decode('ascii').rstrip('=')
    import hashlib
    import hmac
    sig = hmac.new(E._photo_signing_key(), body.encode('ascii'), hashlib.sha256).hexdigest()
    return body + '.' + sig


def reset_grants():
    with E._LOCK:
        state = E._ensure_loaded()
        state['photo_access_grants'] = [
            row for row in state['photo_access_grants'] if row.get('owner_id') != OWNER]
        assert E.save_state()


def pending_request():
    reset_grants()
    ok, status, record = E.request_photo_access(VIEWER, OWNER)
    assert ok and status == 'pending', (ok, status)
    return record['id']


def approve(days=None, grant_id=None):
    gid = grant_id or pending_request()
    ok, message, record = E.respond_photo_access(OWNER, gid, 'approved', days=days)
    assert ok, message
    return record


def photo(headers=None, token=None):
    params = {'access_token': token} if token else {}
    return client.get('/photos/' + PHOTO, headers=headers, params=params)


# ── 1. the approval window: 1 to 30 days, 7 by default ──────────────────────
# Each approval starts from a fresh request, because re-approving a live grant is
# how the same viewer renews and would otherwise return the old expiry.
near('approval with no duration is 7 days', days_left(approve()), 7)
near('approval for 1 day is 1 day', days_left(approve(days=1)), 1)
near('approval for 30 days is 30 days', days_left(approve(days=30)), 30)
near('approval for 31 days is clamped to 30', days_left(approve(days=31)), 30)
near('approval for 9999 days is clamped to 30', days_left(approve(days=9999)), 30)
near('approval for a string "21" is 21 days', days_left(approve(days='21')), 21)
# Below the floor the member gets the floor, not the default. Asking for zero and
# receiving a week would be a longer disclosure than she asked for.
near('approval for 0 days is clamped to 1, not to the 7-day default',
     days_left(approve(days=0)), 1)
near('approval for -4 days is clamped to 1', days_left(approve(days=-4)), 1)

# Junk is refused, and the refusal must leave the request unapproved: a 400 that
# still granted would be the worst of both answers.
junk_id = pending_request()
ok, message, record = E.respond_photo_access(OWNER, junk_id, 'approved', days='abc')
check('non-numeric days refused', (ok, message), (False, 'days must be a whole number'))
with E._LOCK:
    row = next(r for r in E._ensure_loaded()['photo_access_grants'] if r['id'] == junk_id)
check('refused days leaves the request pending, not approved', row.get('status'), 'pending')
check('refused days grants nothing', E.has_photo_access(VIEWER, OWNER), False)

# The same terms at the endpoint a member's own page calls.
reset_grants()
request_id = client.post('/api/photo/access/request', headers=H_VIEWER,
                         json={'viewer_id': VIEWER, 'owner_id': OWNER}).json()['grant']['id']
body = client.post('/api/photo/access/respond', headers=H_OWNER,
                   json={'owner_id': OWNER, 'grant_id': request_id, 'decision': 'approved'})
check('endpoint approval without days succeeds', body.status_code, 200)
near('endpoint approval without days is 7 days', days_left(body.json()['grant']), 7)
body = client.post('/api/photo/access/respond', headers=H_OWNER,
                   json={'owner_id': OWNER, 'grant_id': request_id, 'decision': 'approved',
                         'days': 4000})
near('endpoint approval for 4000 days is clamped to 30', days_left(body.json()['grant']), 30)
check('endpoint approval with junk days is a 400', client.post(
    '/api/photo/access/respond', headers=H_OWNER,
    json={'owner_id': OWNER, 'grant_id': request_id, 'decision': 'approved',
          'days': 'soon'}).status_code, 400)

# ── 2. the signed link: 1 minute to 1 hour, 30 minutes by default ───────────
# The function itself, because a caller that forgets to clamp must still get a
# link inside the promise.
near('token with no ttl is 30 minutes', seconds_left(E.create_signed_photo_token(PHOTO, VIEWER, OWNER)), 1800, 2)
check('token at the floor is 60 seconds',
      seconds_left(E.create_signed_photo_token(PHOTO, VIEWER, OWNER, ttl_seconds=1)), 60)
check('token below the floor is 60 seconds',
      seconds_left(E.create_signed_photo_token(PHOTO, VIEWER, OWNER, ttl_seconds=-100)), 60)
check('token of 0 seconds is the floor, not the default',
      seconds_left(E.create_signed_photo_token(PHOTO, VIEWER, OWNER, ttl_seconds=0)), 60)
check('token at the ceiling is 3600 seconds',
      seconds_left(E.create_signed_photo_token(PHOTO, VIEWER, OWNER, ttl_seconds=3600)), 3600)
check('token above the ceiling is 3600 seconds',
      seconds_left(E.create_signed_photo_token(PHOTO, VIEWER, OWNER, ttl_seconds=86400)), 3600)
try:
    E.create_signed_photo_token(PHOTO, VIEWER, OWNER, ttl_seconds='later')
    check('non-numeric ttl refused', 'no error raised', 'ValueError')
except ValueError:
    check('non-numeric ttl refused', 'ValueError', 'ValueError')

# The endpoint, and the number it reports back to the caller. If the reported
# lifetime and the token's own exp disagree, the page shows the member one number
# and hands out a link with another.
approve(days=7)
issued = client.post('/api/photo/access/signed-url', headers=H_VIEWER,
                     json={'viewer_id': VIEWER, 'owner_id': OWNER})
check('signed-url succeeds for a granted viewer', issued.status_code, 200)
default_link = issued.json()['signed_url']
default_token = default_link.split('access_token=')[1]
check('signed-url reports 30 minutes by default', issued.json()['expires_in_seconds'], 1800)
near('the token lives as long as the response says', seconds_left(default_token), 1800, 2)
check('the default link opens the photo', photo(token=default_token).status_code, 200)
check('signed-url floor is 60 seconds', client.post(
    '/api/photo/access/signed-url', headers=H_VIEWER,
    json={'viewer_id': VIEWER, 'owner_id': OWNER, 'ttl_seconds': 1}
).json()['expires_in_seconds'], 60)
check('signed-url ceiling is 3600 seconds', client.post(
    '/api/photo/access/signed-url', headers=H_VIEWER,
    json={'viewer_id': VIEWER, 'owner_id': OWNER, 'ttl_seconds': 86400}
).json()['expires_in_seconds'], 3600)
check('signed-url with junk ttl is a 400', client.post(
    '/api/photo/access/signed-url', headers=H_VIEWER,
    json={'viewer_id': VIEWER, 'owner_id': OWNER, 'ttl_seconds': 'later'}
).status_code, 400)
# A link that has run out is refused even while the grant behind it is live, so
# the token's own window is real and not decorative.
check('an expired token is refused with a live grant',
      photo(token=forged(PHOTO, VIEWER, OWNER, -5)).status_code, 404)

# ── 3. revocation kills a link that was already handed out ──────────────────
# The grant is re-read on the request that serves the file. This is the promise
# to the member: a link she has already given out stops working when she takes
# the grant back, without waiting for the link to expire.
grant_id = approve(days=7).get('id')
live = client.post('/api/photo/access/signed-url', headers=H_VIEWER,
                   json={'viewer_id': VIEWER, 'owner_id': OWNER}).json()['signed_url']
live_token = live.split('access_token=')[1]
check('the link works while the grant is live', photo(token=live_token).status_code, 200)
left_before = seconds_left(live_token)
assert E.respond_photo_access(OWNER, grant_id, 'revoked')[0]
refused = photo(token=live_token)
check('the same link is refused after the owner revokes', refused.status_code, 404)
left_after = seconds_left(live_token)
# The evidence that this is the grant and not the clock: the token still had time
# on it when it was refused, and the refusal did not consume it.
check('the link still had more than 25 minutes left when it was refused', left_after > 1500, True)
check('refusing the link did not shorten its own life', left_after <= left_before, True)
check('a stranger is refused with the same bytes as the revoked viewer',
      photo(token='never-issued-token').content, refused.content)

# Re-approving the same viewer makes that link work again, and that is bounded by
# the link's own hour rather than by the grant: the token names the viewer and the
# owner, and the grant is re-checked, not replayed. A token whose own window has
# passed stays dead whatever the grant does.
assert E.respond_photo_access(OWNER, grant_id, 'approved')[0]
check('re-approving revives the link the same viewer already holds',
      photo(token=live_token).status_code, 200)
check('an expired token stays dead after re-approval',
      photo(token=forged(PHOTO, VIEWER, OWNER, -5)).status_code, 404)

# The grant's own expiry is re-checked too: a window that closed refuses the link
# while the link itself is still valid.
live_token = client.post('/api/photo/access/signed-url', headers=H_VIEWER,
                         json={'viewer_id': VIEWER, 'owner_id': OWNER}).json()['signed_url'].split('access_token=')[1]
with E._LOCK:
    row = next(r for r in E._ensure_loaded()['photo_access_grants'] if r['id'] == grant_id)
    row['expires_at'] = (datetime.utcnow() - timedelta(seconds=30)).isoformat()
    assert E.save_state()
check('a closed approval window refuses a link that is still valid',
      photo(token=live_token).status_code, 404)
check('the refused link still had time left', seconds_left(live_token) > 1500, True)

# ── 4. the member's own per-viewer grant, which is the promise she was given ─
# The photo route consults two things: the photo-access request she approved, and
# her per-viewer photo setting. Taking the second one back has to kill the link as
# surely as taking back the first, because the second is the one she controls from
# her own page.
reset_grants()
assert E.respond_photo_access(OWNER, pending_request(), 'approved')[0]
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
check('her setting is per-viewer', G.setting(OWNER, G.FIELD_PHOTO), G.MODE_PER_VIEWER)
check('her setting alone does not let the viewer in', photo(headers=H_VIEWER).status_code, 404)
G.grant(OWNER, VIEWER, G.FIELD_PHOTO, days=7)
check('her grant lets that viewer in', photo(headers=H_VIEWER).status_code, 200)
own_link = client.post('/api/photo/access/signed-url', headers=H_VIEWER,
                       json={'viewer_id': VIEWER, 'owner_id': OWNER}).json()['signed_url']
own_token = own_link.split('access_token=')[1]
check('a signed link opens it for the signed-in granted viewer',
      photo(headers=H_VIEWER, token=own_token).status_code, 200)
# A link on its own is not enough for a member who keeps her photo to chosen
# viewers: the route reads the viewer from the session, not from the token, so a
# link that leaks out of a message opens nothing for whoever finds it. This is the
# same rule the rest of member media follows, and it is the reason the link's own
# hour is the second line of defence rather than the first.
check('the same link alone, with no session, is refused',
      photo(token=own_token).status_code, 404)
G.revoke(OWNER, VIEWER, G.FIELD_PHOTO)
check('taking her own grant back kills a link already handed out',
      photo(headers=H_VIEWER, token=own_token).status_code, 404)
check('that link still had more than 25 minutes left when it was refused',
      seconds_left(own_token) > 1500, True)
check('and the refusal is byte-identical to a stranger\'s',
      photo(headers=H_VIEWER, token=own_token).content,
      photo(headers=H_VIEWER, token='never-issued-token').content)
check('a stranger holding a link to her photo gets nothing',
      photo(headers=H_STRANGER).status_code, 404)
check('a link naming another viewer does not open it for this one',
      photo(headers=H_STRANGER, token=own_token).status_code, 404)
G.grant(OWNER, VIEWER, G.FIELD_PHOTO, days=7)
check('she can let the same viewer back in',
      photo(headers=H_VIEWER, token=own_token).status_code, 200)

failures = [row for row in checks if not row[1]]
print(json.dumps({'checks': len(checks), 'passed': len(checks) - len(failures),
                  'failures': failures}, indent=2))
assert not failures

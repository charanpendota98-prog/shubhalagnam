"""A signed photo link leaves a row, and the response keeps the file out of an index.

The signed link is the one member-media path that can serve a photo with no session
behind it: a member who keeps her photo private and approves one viewer's request
gets a URL that viewer can open. Because there is no session, the member's own log
is the only place that read can appear - nothing else records it. So every bearer
access writes a row naming the profile, the viewer the link was minted for, the
field and the time, and the response says no-store and noindex so a link that
leaks into a forwarded message or a referrer log cannot end up in a search index.

Two things this pins that are easy to get wrong later:

  * one read is one row. A member in per-viewer mode already gets a row from
    photo_view_allowed on the way in, so the bearer hook must not add a second one
    for the same read.
  * the row is the same seven keys as every other row. The grant is named by
    (owner, viewer, field) plus the surface, because a member has at most one live
    grant per triple; no field value is ever added to make the row "clearer".

Synthetic members in an isolated store. No real record, no production database.
"""
import os
import secrets
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores('signed-link-audit')
os.environ.update(TSAP_AUTH_MODE='prod', TSAP_AUTH_SECRET=secrets.token_hex(32),
                  APP_ENV='test', MEMBER_COOKIE_SESSIONS='0',
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))

import main as M
import ecosystem3 as E
import hardening as H
import profile_grants as G
from fastapi.testclient import TestClient
from PIL import Image

OWNER, VIEWER, STRANGER = 'SYNLA1', 'SYNLA2', 'SYNLA3'
PHOTO = 'signed-link-audit.png'
ROW_KEYS = {'id', 'at', 'event', 'owner_id', 'viewer_id', 'field', 'surface'}

owner = dict(tsap_id=OWNER, full_name='Synthetic owner', status='approved', is_approved=True,
             is_active=True, photo_private=True, privacy_mode='private',
             photo_status='approved', photo_url='/photos/' + PHOTO,
             photo_urls=['/photos/' + PHOTO])
M.DB_USERS[:] = [owner,
                 dict(tsap_id=VIEWER, full_name='Synthetic viewer', status='approved',
                      is_approved=True, is_active=True),
                 dict(tsap_id=STRANGER, full_name='Synthetic stranger', status='approved',
                      is_approved=True, is_active=True)]
M._reindex_users()
M.DB_BLOCKS.clear()
Path(M.PHOTO_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
Image.new('RGB', (22, 22), (44, 66, 88)).save(Path(M.PHOTO_MEDIA_DIR) / PHOTO)
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H_VIEWER = {'X-TSAP-Token': H.sign_token(VIEWER)}

checks = []


def check(label, actual, expected):
    checks.append((label, actual == expected, actual, expected))
    return actual


def rows():
    """What the member's own screen would show, flushed the way reading it does."""
    G.flush_views()
    return G.log_for_owner(OWNER, limit=200)


def seen():
    """The ids already in the log, so a check can ask what a read ADDED."""
    return {str(row.get("id")) for row in rows()}


def added(before):
    return [row for row in rows() if str(row.get("id")) not in before]


def photo(token=None, headers=None):
    params = {'access_token': token} if token else {}
    return client.get('/photos/' + PHOTO, headers=headers, params=params)


def minted():
    ok, _, grant = E.request_photo_access(VIEWER, OWNER)
    assert ok
    assert E.respond_photo_access(OWNER, grant['id'], 'approved')[0]
    return client.post('/api/photo/access/signed-url', headers=H_VIEWER,
                       json={'viewer_id': VIEWER, 'owner_id': OWNER}).json()['signed_url'].split('access_token=')[1]


# ── one bearer read, one row that names it ─────────────────────────────────
before = seen()
token = minted()
served = photo(token=token)
check('a link the member approved serves the photo with no session', served.status_code, 200)
check('the response is not cacheable anywhere', served.headers.get('cache-control'), 'private, no-store')
check('the response keeps the file out of an index',
      'noindex' in str(served.headers.get('x-robots-tag') or ''), True)
logged = added(before)
check('exactly one row is written for the read', len(logged), 1)
row = logged[0] if logged else {}
check('the row says the photo was opened', row.get('event'), 'view_allowed')
check('the row names the field', row.get('field'), 'photo')
check('the row names the profile', row.get('owner_id'), OWNER)
check('the row names the viewer the link was minted for', row.get('viewer_id'), VIEWER)
check('the row says it came through a link', row.get('surface'), 'signed_link')
check('the row carries a time', isinstance(row.get('at'), str) and 'T' in str(row.get('at')), True)
check('the row has no key beyond the seven every row has', set(row), ROW_KEYS)
check('the row carries no field value',
      any(str(value) in str(row.values()) for value in (owner.get('full_name'), owner.get('dob'),
                                                        owner.get('birth_place'))), False)

# Every access, not the first: two opens are two rows, because the member's question
# is "when did they look" and a count cannot answer it.
photo(token=token)
check('a second read writes a second row', len(added(before)), 2)

# ── a refused link writes nothing ───────────────────────────────────────────
spent = seen()
check('a forged token is refused', photo(token='never-issued-token').status_code, 404)
assert E.respond_photo_access(OWNER, [r for r in E._ensure_loaded()['photo_access_grants']
                                     if r['owner_id'] == OWNER and r['status'] == 'approved'][0]['id'],
                              'revoked')[0]
check('the link is refused once the grant is revoked', photo(token=token).status_code, 404)
check('a refused read writes no row', added(spent), [])

# ── one read is one row: the per-viewer member ─────────────────────────────
# Her own setting writes a row inside photo_view_allowed. The bearer hook must not
# add a second one for the same served read.
owner.update(photo_private=True, privacy_mode='private')
assert M._persist_core_state()
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
G.grant(OWNER, VIEWER, G.FIELD_PHOTO, days=7)
start = seen()
per_viewer_token = minted()
served = photo(token=per_viewer_token, headers=H_VIEWER)
check('the per-viewer member still serves her granted viewer', served.status_code, 200)
per_viewer_rows = [r for r in added(start) if r.get('field') == 'photo']
check('a per-viewer read through a link is one row, not two', len(per_viewer_rows), 1)
check('and that row is the gate\'s own, not a second bearer row',
      per_viewer_rows[0].get('surface') if per_viewer_rows else None, 'photo')

# ── the session rule still holds where the photo is public ─────────────────
# A public-mode member's photo is served to a signed-in member only; the token is
# not consulted there, so a link does not make it readable without a session.
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PUBLIC)
owner.update(photo_private=False, privacy_mode='public')
assert M._persist_core_state()
public_start = seen()
public_token = minted()
check('a public-mode member\'s photo is refused to an anonymous link holder',
      photo(token=public_token).status_code, 404)
check('and that refusal writes no row', added(public_start), [])
check('a signed-in member still sees it',
      photo(headers=H_VIEWER).status_code, 200)

failures = [row for row in checks if not row[1]]
print({'checks': len(checks), 'passed': len(checks) - len(failures), 'failures': failures})
assert not failures

"""A public-mode member's photo read writes a row, one per view.

The promise the log makes is that she can see who saw her photo. A member in
public mode is the one most likely to be looked at, and until this patch her photo
could be opened by any signed-in member with no row written at all: the log was
complete for the members who restricted their photo and silent for the members who
did not.

Three surfaces, three sentences, so the member can tell them apart:

  * "photo"          a member she keeps the photo to was let in by her grant;
  * "photo_public"   any signed-in member opened a photo she keeps public;
  * "signed_link"    the viewer she approved opened it through the link.

One row per read, deliberately: two opens in the same minute by the same viewer are
two rows. The member's question is "when did they look", and a count cannot answer
it. A later change that dedupes these into one row per viewer would lose a view, so
this file pins the second row explicitly.

Also pinned here: the audit counter that answers "how many live grants still have no
end date", because closing those legacy rows is a migration decision and the decision
needs a number.

Synthetic members in an isolated store. No real record, no production database.
"""
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores('photo-view-log')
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

OWNER, VIEWER, OTHER = 'SYNVL1', 'SYNVL2', 'SYNVL3'
PHOTO = 'photo-view-log.png'
ROW_KEYS = {'id', 'at', 'event', 'owner_id', 'viewer_id', 'field', 'surface'}

owner = dict(tsap_id=OWNER, full_name='Synthetic owner', status='approved', is_approved=True,
             is_active=True, photo_private=False, privacy_mode='public',
             photo_status='approved', photo_url='/photos/' + PHOTO,
             photo_urls=['/photos/' + PHOTO])
M.DB_USERS[:] = [owner,
                 dict(tsap_id=VIEWER, full_name='Synthetic viewer', status='approved',
                      is_approved=True, is_active=True),
                 dict(tsap_id=OTHER, full_name='Synthetic other', status='approved',
                      is_approved=True, is_active=True)]
M._reindex_users()
M.DB_BLOCKS.clear()
Path(M.PHOTO_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
Image.new('RGB', (26, 26), (71, 32, 96)).save(Path(M.PHOTO_MEDIA_DIR) / PHOTO)
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H_VIEWER = {'X-TSAP-Token': H.sign_token(VIEWER)}
H_OTHER = {'X-TSAP-Token': H.sign_token(OTHER)}
H_OWNER = {'X-TSAP-Token': H.sign_token(OWNER)}

checks = []


def check(label, actual, expected):
    checks.append((label, actual == expected, actual, expected))
    return actual


def rows():
    G.flush_views()
    return G.log_for_owner(OWNER, limit=200)


def seen():
    return {str(row.get('id')) for row in rows()}


def added(before):
    return [row for row in rows() if str(row.get('id')) not in before]


def photo(headers=None, token=None):
    params = {'access_token': token} if token else {}
    return client.get('/photos/' + PHOTO, headers=headers, params=params)


# ── a public photo, read by a signed-in member ─────────────────────────────
start = seen()
served = photo(headers=H_VIEWER)
check('a public photo is served to a signed-in member', served.status_code, 200)
public_rows = added(start)
check('the read writes exactly one row', len(public_rows), 1)
row = public_rows[0] if public_rows else {}
check('the row says the photo was opened', row.get('event'), 'view_allowed')
check('the row names the field', row.get('field'), 'photo')
check('the row names the profile', row.get('owner_id'), OWNER)
check('the row names the viewer', row.get('viewer_id'), VIEWER)
check('the row says it was an ordinary view, not a link', row.get('surface'), 'photo_public')
check('the row carries a time', isinstance(row.get('at'), str) and 'T' in str(row.get('at')), True)
check('the row has no key beyond the seven every row has', set(row), ROW_KEYS)
check('the row carries no field value',
      any(str(value) in str(row.values()) for value in (owner.get('full_name'), owner.get('phone'))), False)

# ── one row per view, not one per viewer ───────────────────────────────────
# Two opens in the same minute are two rows. A dedupe here would answer "did they
# look" and lose "how often", which is the question the member is actually asking.
photo(headers=H_VIEWER)
check('a second read by the same viewer in the same minute is a second row', len(added(start)), 2)
photo(headers=H_OTHER)
check('a different viewer adds a row naming that viewer', len(added(start)), 3)
check('the third row names the other viewer',
      [r.get('viewer_id') for r in added(start) if r.get('viewer_id') == OTHER], [OTHER])

# ── reads that write nothing ───────────────────────────────────────────────
before = seen()
check('an anonymous caller is refused the file', photo().status_code, 404)
check('a refused read writes no row', added(before), [])
check('the member reading her own photo is served', photo(headers=H_OWNER).status_code, 200)
check('the member reading her own photo writes no row', added(before), [])

# ── a member who keeps the photo to chosen viewers is unchanged ────────────
# Her read is recorded by photo_view_allowed on the way in; the new hook must not
# add a second row for the same read.
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
G.grant(OWNER, VIEWER, G.FIELD_PHOTO, days=7)
start = seen()
check('a per-viewer member still serves her granted viewer', photo(headers=H_VIEWER).status_code, 200)
per_viewer = [r for r in added(start) if r.get('field') == 'photo']
check('and that read is one row, not two', len(per_viewer), 1)
check('the row is the gate\'s own, on the photo surface',
      per_viewer[0].get('surface') if per_viewer else None, 'photo')
start = seen()
check('an ungranted member is still refused', photo(headers=H_OTHER).status_code, 404)
check('a refusal writes no allowed row',
      [r for r in added(start) if r.get('event') == 'view_allowed'], [])

# ── a link read keeps its own surface ─────────────────────────────────────
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PUBLIC)
owner.update(photo_private=True, privacy_mode='private')
assert M._persist_core_state()
ok, _, grant = E.request_photo_access(VIEWER, OWNER)
assert ok
assert E.respond_photo_access(OWNER, grant['id'], 'approved')[0]
token = client.post('/api/photo/access/signed-url', headers=H_VIEWER,
                    json={'viewer_id': VIEWER, 'owner_id': OWNER}).json()['signed_url'].split('access_token=')[1]
start = seen()
check('the link serves the photo', photo(token=token).status_code, 200)
link_rows = added(start)
check('a link read is one row', len(link_rows), 1)
check('and it keeps its own surface', link_rows[0].get('surface') if link_rows else None, 'signed_link')

# ── the legacy-grant count the migration decision needs ───────────────────
check('a store with no legacy rows counts zero', G.grants_without_expiry(), 0)
with G._LOCK:
    state = G._load()
    state.setdefault('grants', []).append({
        'id': 'legacy-count-1', 'owner_id': OWNER, 'viewer_id': 'SYNVL9', 'field': 'birth_details',
        'created_at': G._iso(), 'expires_at': '', 'revoked_at': '', 'note': 'stored before the rule'})
    state['grants'].append({
        'id': 'legacy-count-2', 'owner_id': OWNER, 'viewer_id': 'SYNVL8', 'field': 'birth_details',
        'created_at': G._iso(), 'expires_at': '', 'revoked_at': G._iso(), 'note': 'already revoked'})
    G._save(state)
check('live grants with no end date are counted', G.grants_without_expiry(), 1)
check('a revoked grant with no end date is not counted', G.grants_without_expiry() != 2, True)
check('the count is published in the operator health payload',
      G.audit_health().get('grants_without_expiry'), 1)

failures = [row for row in checks if not row[1]]
print({'checks': len(checks), 'passed': len(checks) - len(failures), 'failures': failures})
assert not failures

"""A member's voice note follows the one media decision, and every listen leaves a row.

The member makes one decision about her media, not one per file type: a member who
keeps her photo to chosen viewers keeps her voice note to the same viewers. This file
proves that on both routes that can disclose a recording - the file and the metadata -
and proves that the listen is recorded, which it never was on any surface.

Three surfaces, three sentences in her log:
  * "voice"        a signed-in member heard a note she keeps public;
  * "voice"        a member she granted heard a note she keeps to chosen viewers (the
                   row the gate writes on the way in, not a second one);
  * "voice_denied" someone asked for it without a grant.

The voice opt-in (voice_private) keeps its own meaning: it decides whether there is
anything to hear at all. The media decision decides who may hear it once there is.

Synthetic members in an isolated store. No real record, no production database.
"""
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores('voice-visibility-model')
os.environ.update(TSAP_AUTH_MODE='prod', TSAP_AUTH_SECRET=secrets.token_hex(32),
                  APP_ENV='test', MEMBER_COOKIE_SESSIONS='0',
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))

import main as M
import hardening as H
import profile_grants as G
from fastapi.testclient import TestClient

OWNER, VIEWER = 'SYNVG1', 'SYNVG2'
CLIP = 'voice-visibility-model.mp3'
ROW_KEYS = {'id', 'at', 'event', 'owner_id', 'viewer_id', 'field', 'surface'}

owner = dict(tsap_id=OWNER, full_name='Synthetic owner', status='approved', is_approved=True,
             is_active=True, voice_private=False, voice_url='/voice/' + CLIP,
             voice_at='2026-12-21T00:00:00')
M.DB_USERS[:] = [owner,
                 dict(tsap_id=VIEWER, full_name='Synthetic viewer', status='approved',
                      is_approved=True, is_active=True)]
M._reindex_users()
M.DB_BLOCKS.clear()
Path(M.VOICE_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
(Path(M.VOICE_MEDIA_DIR) / CLIP).write_bytes(b'ID3' + b'synthetic-audio' * 40)
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H_VIEWER = {'X-TSAP-Token': H.sign_token(VIEWER)}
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


def clip(headers=None):
    return client.get('/voice/' + CLIP, headers=headers)


def meta(headers=None):
    return client.get('/api/voice/' + OWNER, headers=headers)


# ── public media: a signed-in member hears it, and the listen is recorded ──
start = seen()
check('a member hears a note she keeps public', clip(H_VIEWER).status_code, 200)
public_rows = added(start)
check('the listen writes exactly one row', len(public_rows), 1)
row = public_rows[0] if public_rows else {}
check('the row names the voice field', row.get('field'), 'voice')
check('the row says the note was heard', row.get('event'), 'view_allowed')
check('the row names the member', row.get('owner_id'), OWNER)
check('the row names the listener', row.get('viewer_id'), VIEWER)
check('the row says it was a voice read', row.get('surface'), 'voice')
check('the row carries a time', isinstance(row.get('at'), str) and 'T' in str(row.get('at')), True)
check('the row has no key beyond the seven every row has', set(row), ROW_KEYS)
check('the row carries no field value',
      any(str(value) in str(row.values()) for value in (owner.get('full_name'), CLIP)), False)
check('the response keeps the recording out of an index',
      'noindex' in str(clip(H_VIEWER).headers.get('x-robots-tag') or ''), True)
check('the metadata is served to a member', meta(H_VIEWER).status_code, 200)

# One row per listen: two listens are two rows, and that is deliberate.
start = seen()
clip(H_VIEWER)
clip(H_VIEWER)
check('two more listens write two more rows', len(added(start)), 2)

# The member's own listen is not an event in her own log.
start = seen()
check('the member hears her own note', clip(H_OWNER).status_code, 200)
check('and that writes no row', added(start), [])

# ── she keeps her media to chosen viewers: the voice note follows ─────────
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
start = seen()
check('an ungranted member no longer hears the note', clip(H_VIEWER).status_code, 404)
check('and the metadata is refused too', meta(H_VIEWER).status_code, 404)
denied = [r for r in added(start) if r.get('field') == 'voice' and r.get('event') == 'view_denied']
check('the refusal is recorded against the voice field', len(denied) >= 1, True)
check('the denied row names the member who asked', denied[0].get('viewer_id') if denied else None, VIEWER)

G.grant(OWNER, VIEWER, G.FIELD_PHOTO, days=7)
start = seen()
check('the member she granted hears it again', clip(H_VIEWER).status_code, 200)
granted_rows = [r for r in added(start) if r.get('field') == 'voice' and r.get('event') == 'view_allowed']
check('that listen is one row, not two', len(granted_rows), 1)
check('and it is on the voice surface', granted_rows[0].get('surface') if granted_rows else None, 'voice')
check('the metadata follows the same grant', meta(H_VIEWER).status_code, 200)

G.revoke(OWNER, VIEWER, G.FIELD_PHOTO)
check('taking the grant back closes the note again', clip(H_VIEWER).status_code, 404)
check('and closes the metadata', meta(H_VIEWER).status_code, 404)

# ── the opt-in still decides whether there is anything to hear ────────────
G.grant(OWNER, VIEWER, G.FIELD_PHOTO, days=7)
owner['voice_private'] = True
assert M._persist_core_state()
check('a note she has not opted in to is refused even to a granted member',
      clip(H_VIEWER).status_code, 404)
check('and its metadata is refused too', meta(H_VIEWER).status_code, 404)
check('she still hears her own note', clip(H_OWNER).status_code, 200)
owner['voice_private'] = False
assert M._persist_core_state()
check('opting back in restores it for the granted member', clip(H_VIEWER).status_code, 200)

# ── the member can ask the question the log exists to answer ──────────────
body = client.get('/api/profile/%s/grants/log' % OWNER, headers=H_OWNER, params={'field': 'voice'})
check('the log can be narrowed to voice', body.status_code, 200)
voice_only = (body.json() or {}).get('log') or []
check('and every row it returns is a voice row',
      all(row.get('field') == 'voice' for row in voice_only), True)
check('the narrowed log is not empty', len(voice_only) > 0, True)
check('an unknown field is still refused',
      client.get('/api/profile/%s/grants/log' % OWNER, headers=H_OWNER,
                 params={'field': 'salary'}).status_code, 400)

failures = [row for row in checks if not row[1]]
print({'checks': len(checks), 'passed': len(checks) - len(failures), 'failures': failures})
assert not failures

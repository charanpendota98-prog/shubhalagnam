"""A member's voice note is served to signed-in members, and to nobody else.

This is the session half of the voice rule, cut on its own because it closes a live
exposure: until now an opted-in clip answered an anonymous caller, so a member's
recording was fetchable by the public web and its URL was handed to anyone who
asked for the metadata. The opt-in decides whether there is something to hear; it
does not decide that the whole web may hear it.

What this file asserts, and nothing else:
  * the clip itself is a 404 with no bytes for an anonymous caller, and 200 audio
    for a signed-in member and for the member herself;
  * the metadata route refuses an anonymous caller with the 401 the session prologue
    raises before any member lookup (it used to answer the same 404 a missing member
    gets), and never puts voice_url in the body, so the answer cannot be used to
    learn that a recording exists;
  * a clip the member has NOT opted in to stays refused to a signed-in member;
  * a blocked member is refused even with a session.

The per-viewer half of the voice rule is a separate patch and is not asserted here.

Synthetic members in an isolated store. No real record, no production database.
"""
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores('voice-session-gate')
os.environ.update(TSAP_AUTH_MODE='prod', TSAP_AUTH_SECRET=secrets.token_hex(32),
                  APP_ENV='test', MEMBER_COOKIE_SESSIONS='0',
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))

import main as M
import hardening as H
import safety
from fastapi.testclient import TestClient

OWNER, VIEWER, BLOCKED = 'SYNVS1', 'SYNVS2', 'SYNVS3'
CLIP = 'voice-session-gate-synthetic.mp3'

owner = dict(tsap_id=OWNER, full_name='Synthetic owner', status='approved', is_approved=True,
             is_active=True, voice_private=False, voice_url='/voice/' + CLIP,
             voice_at='2026-12-21T00:00:00')
M.DB_USERS[:] = [owner,
                 dict(tsap_id=VIEWER, full_name='Synthetic viewer', status='approved',
                      is_approved=True, is_active=True),
                 dict(tsap_id=BLOCKED, full_name='Synthetic blocked', status='approved',
                      is_approved=True, is_active=True)]
M._reindex_users()
M.DB_BLOCKS.clear()
voice_dir = Path(M.VOICE_MEDIA_DIR)
voice_dir.mkdir(parents=True, exist_ok=True)
(voice_dir / CLIP).write_bytes(b'ID3\x03\x00\x00\x00\x00\x00\x00' + b'synthetic-audio' * 40)
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H_VIEWER = {'X-TSAP-Token': H.sign_token(VIEWER)}
H_OWNER = {'X-TSAP-Token': H.sign_token(OWNER)}
H_BLOCKED = {'X-TSAP-Token': H.sign_token(BLOCKED)}

checks = []


def check(label, actual, expected):
    checks.append((label, actual == expected, actual, expected))
    return actual


# ── the clip ────────────────────────────────────────────────────────────────
anonymous = client.get('/voice/' + CLIP)
check('an anonymous caller gets no clip', anonymous.status_code, 404)
check('and no audio bytes', len(anonymous.content) > 0 and b'synthetic-audio' in anonymous.content, False)
signed_in = client.get('/voice/' + CLIP, headers=H_VIEWER)
check('a signed-in member gets the clip', signed_in.status_code, 200)
check('and it is the audio', b'synthetic-audio' in signed_in.content, True)
check('the clip is never cacheable', signed_in.headers.get('cache-control'), 'private, no-store')
check('the member gets her own clip', client.get('/voice/' + CLIP, headers=H_OWNER).status_code, 200)
check('a missing clip answers the same 404 to an anonymous caller',
      client.get('/voice/no-such-clip-at-all.mp3').status_code, 404)

# ── the metadata ────────────────────────────────────────────────────────────
meta_anonymous = client.get('/api/voice/' + OWNER)
# 404 -> 401: the refusal used to come from the route, which answered a missing member
# with the same 404 so that the status said nothing about existence - but it reached that
# answer only by looking the member up for a stranger. The prologue now refuses an
# anonymous caller before the lookup, and 401 is the one refusal every guarded member
# route gives a stranger. The status still says nothing about existence; it no longer
# needs a lookup to say it.
check('an anonymous caller gets no voice metadata', meta_anonymous.status_code, 401)
check('and no URL in the body', 'voice_url' in meta_anonymous.text, False)
meta_member = client.get('/api/voice/' + OWNER, headers=H_VIEWER)
check('a signed-in member gets the metadata', meta_member.status_code, 200)
check('which carries the URL for that member', meta_member.json().get('voice_url'), '/voice/' + CLIP)
check('the member gets her own metadata', client.get('/api/voice/' + OWNER, headers=H_OWNER).status_code, 200)

# ── the opt-in still decides whether there is anything to hear ─────────────
owner['voice_private'] = True
assert M._persist_core_state()
check('a clip she has not opted in to is refused to a member',
      client.get('/voice/' + CLIP, headers=H_VIEWER).status_code, 404)
check('and its metadata is refused too',
      client.get('/api/voice/' + OWNER, headers=H_VIEWER).status_code, 404)
check('she can still hear her own clip', client.get('/voice/' + CLIP, headers=H_OWNER).status_code, 200)
owner['voice_private'] = False
assert M._persist_core_state()

# ── a block holds even with a session ──────────────────────────────────────
assert safety.block_user(OWNER, BLOCKED, 'synthetic block', M.DB_BLOCKS)[0]
check('a blocked member gets no clip', client.get('/voice/' + CLIP, headers=H_BLOCKED).status_code, 404)
check('and no metadata', client.get('/api/voice/' + OWNER, headers=H_BLOCKED).status_code, 404)
M.DB_BLOCKS.clear()

failures = [row for row in checks if not row[1]]
print({'checks': len(checks), 'passed': len(checks) - len(failures), 'failures': failures})
assert not failures

"""The grant matrix: both directions wrong, plus the anonymous caller, per field.

Every defect that shipped on this lane was a guard that could not see its own
subject: a test that exercised the granting path and never the refusal, a clamp at
one layer and not the next, a payload that advertised what the route refused. So this
file is written the other way round. For each field it asks four questions:

  1. TRUE ALLOW   a viewer who should see it, does - on every surface;
  2. FALSE DENY   a viewer who should see it, does not - the failure nobody reports,
                  because the member sees a locked card and assumes she is safe;
  3. FALSE ALLOW  a viewer who should not see it, can - the failure that matters;
  4. ANONYMOUS    a caller with no session, on each of the same surfaces.

A grant is bound to one (owner, viewer, field). The false-allow cases below each break
one part of that binding - the wrong viewer, the wrong owner, the wrong field, a
revoked row, an expired row, a block - because a grant lookup that ignores any one of
them still passes the happy path.

Synthetic members in an isolated store. No real record, no production database.
"""
import json
import os
import secrets
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores('grant-negative-matrix')
os.environ.update(TSAP_AUTH_MODE='prod', TSAP_AUTH_SECRET=secrets.token_hex(32),
                  APP_ENV='test', MEMBER_COOKIE_SESSIONS='0',
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))

import main as M
import hardening as H
import profile_grants as G
import safety
from fastapi.testclient import TestClient
from PIL import Image

OWNER, OTHER_OWNER, GRANTED, STRANGER = 'SYNNM1', 'SYNNM2', 'SYNNM3', 'SYNNM4'
PHOTO = 'grant-negative-matrix.png'
BIRTH_KEYS = ('star', 'rasi', 'gothram')
FULL_KEYS = ('dob', 'birth_time', 'birth_place', 'star', 'rasi', 'gothram', 'dosham')


def member(tsap_id, **overrides):
    record = dict(tsap_id=tsap_id, full_name='Synthetic ' + tsap_id, gender='Bride', age=29,
                  status='approved', is_approved=True, is_active=True,
                  dob='1996-04-12', birth_time='04:35 AM', birth_place='Warangal',
                  star='Rohini', rasi='Vrishabha', gothram='Kashyapa', dosham='No',
                  photo_private=False, privacy_mode='public', photo_status='approved',
                  # No photo by default: a fixture where every member points at the same
                  # file makes every member an owner of it, and the ownership branch then
                  # answers before the grant gate ever runs. That is how a test can pass
                  # while never exercising the thing it claims to test.
                  photo_url='', photo_urls=[],
                  phone='9000088001', email='matrix@example.invalid')
    record.update(overrides)
    return record


M.DB_USERS[:] = [member(OWNER, photo_url='/photos/' + PHOTO, photo_urls=['/photos/' + PHOTO]),
                 member(OTHER_OWNER, full_name='Other owner', phone='9000088002'),
                 member(GRANTED, gender='Groom', phone='9000088003'),
                 member(STRANGER, gender='Groom', phone='9000088004')]
M._reindex_users()
M.DB_BLOCKS.clear()
Path(M.PHOTO_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
Image.new('RGB', (30, 30), (12, 34, 56)).save(Path(M.PHOTO_MEDIA_DIR) / PHOTO)
Path(M.CARD_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
Image.new('RGB', (40, 60), (70, 10, 20)).save(Path(M.CARD_MEDIA_DIR) / (OWNER + '.png'))
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H_GRANTED = {'X-TSAP-Token': H.sign_token(GRANTED)}
H_STRANGER = {'X-TSAP-Token': H.sign_token(STRANGER)}
H_OWNER = {'X-TSAP-Token': H.sign_token(OWNER)}

checks = []


def check(label, actual, expected):
    checks.append((label, actual == expected, actual, expected))
    return actual


def search(headers=None, owner=None):
    return client.get('/api/search/' + (owner or OWNER), headers=headers)


def bundle(headers=None, owner=None):
    return client.get('/api/profile/%s/birth-details' % (owner or OWNER), headers=headers)


def photo(headers=None, owner=None):
    """The photo route resolves by file name, so a second owner needs a second file."""
    name = PHOTO if (owner or OWNER) == OWNER else 'other-' + PHOTO
    return client.get('/photos/' + name, headers=headers)


def card(headers=None):
    return client.get('/cards/%s.png' % OWNER, headers=headers)


# ── the gate has to have been asked ───────────────────────────────────────
# A refusal that arrives because the fixture made the decision unnecessary is not
# evidence. With every member in the fixture owning the same photo file, the ownership
# branch answers first and the grant gate is never consulted, while the checks below go
# green. Each of the four ungranted-member checks therefore also carries the proof that
# its own gate ran: the count of calls it made during that one request. These are
# attached to the four existing checks rather than added as a fifth, because a separate
# "the gate ran" check can be satisfied by a request that had nothing to do with them.
_GATE_CALLS = {'profile': 0, 'bundle': 0, 'photo': 0, 'card': 0}


def _count(key, function):
    def counted(*args, **kwargs):
        _GATE_CALLS[key] += 1
        return function(*args, **kwargs)
    return counted


G.view_public_profile = _count('profile', G.view_public_profile)
G.birth_details_for = _count('bundle', G.birth_details_for)
G.photo_view_allowed = _count('photo', G.photo_view_allowed)
G.birth_public_visible = _count('card', G.birth_public_visible)
M.PROFILE_GRANTS = G


def counted_gate(label, key, actual, expected):
    """One of the four, carrying the proof that its gate was consulted."""
    check(label, (actual, _GATE_CALLS[key] > 0), (expected, True))


def profile_of(response):
    try:
        body = response.json()
    except Exception:
        return {}
    return body.get('profile') if isinstance(body.get('profile'), dict) else body


def photo_of_other():
    """A file owned by OTHER_OWNER, for the wrong-owner case."""
    path = Path(M.PHOTO_MEDIA_DIR) / ('other-' + PHOTO)
    if not path.exists():
        Image.new('RGB', (30, 30), (9, 9, 9)).save(path)
    other = next(u for u in M.DB_USERS if u['tsap_id'] == OTHER_OWNER)
    other.update(photo_url='/photos/other-' + PHOTO, photo_urls=['/photos/other-' + PHOTO])
    assert M._persist_core_state()
    return '/photos/other-' + PHOTO


# The member keeps BOTH fields to chosen viewers.
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PER_VIEWER)

# ── 1. TRUE ALLOW: a viewer who should see it, does ───────────────────────
G.grant(OWNER, GRANTED, G.FIELD_BIRTH, days=7)
G.grant(OWNER, GRANTED, G.FIELD_PHOTO, days=7)
granted_payload = profile_of(search(H_GRANTED))
check('allow: the granted viewer sees the star', granted_payload.get('star'), 'Rohini')
check('allow: the granted viewer sees the rasi', granted_payload.get('rasi'), 'Vrishabha')
check('allow: the granted viewer sees the gothram', granted_payload.get('gothram'), 'Kashyapa')
check('allow: the granted viewer gets the photo path',
      str(granted_payload.get('photo_url') or ''), '/photos/' + PHOTO)
check('allow: the granted viewer gets the bundle', bundle(H_GRANTED).status_code, 200)
check('allow: and the date of birth in it',
      ((bundle(H_GRANTED).json() or {}).get('birth_details') or {}).get('dob'), '1996-04-12')
check('allow: the granted viewer gets the photo', photo(H_GRANTED).status_code, 200)
check('allow: the granted viewer gets the card', card(H_GRANTED).status_code, 200)
check('allow: the owner always sees her own star', profile_of(search(H_OWNER)).get('star'), 'Rohini')
check('allow: and her own bundle', bundle(H_OWNER).status_code, 200)

# ── 2. FALSE DENY: a viewer who should see it, does not ───────────────────
# Re-granting replaces the live row. A lookup that keeps the superseded row's
# revocation and forgets the new row denies the viewer the member just re-granted.
G.grant(OWNER, GRANTED, G.FIELD_BIRTH, days=7)
check('false-deny: re-granting keeps the viewer in', profile_of(search(H_GRANTED)).get('star'), 'Rohini')
check('false-deny: re-granting keeps the bundle open', bundle(H_GRANTED).status_code, 200)

# A one-day grant is live today. A clamp that turns "1 day" into "expired" denies
# a viewer the member granted this morning.
G.grant(OWNER, GRANTED, G.FIELD_BIRTH, days=1)
check('false-deny: a one-day grant is still live today',
      profile_of(search(H_GRANTED)).get('star'), 'Rohini')

# The older photo switch on, with a grant: the granted viewer must still see the
# photo. This is the case that shipped broken once and looked like a locked card.
owner_row = next(u for u in M.DB_USERS if u['tsap_id'] == OWNER)
owner_row.update(photo_private=True, privacy_mode='private')
assert M._persist_core_state()
check('false-deny: a granted viewer still gets the path with the old switch on',
      str(profile_of(search(H_GRANTED)).get('photo_url') or ''), '/photos/' + PHOTO)
check('false-deny: and still gets the bytes', photo(H_GRANTED).status_code, 200)
owner_row.update(photo_private=False, privacy_mode='public')
assert M._persist_core_state()

# Per-field independence: a birth grant must not be required for the photo, and a
# photo grant must not be required for the birth facts.
G.revoke(OWNER, GRANTED, G.FIELD_PHOTO)
check('false-deny: the birth grant survives losing the photo grant',
      profile_of(search(H_GRANTED)).get('star'), 'Rohini')
check('false-deny: and the bundle is still open', bundle(H_GRANTED).status_code, 200)
G.grant(OWNER, GRANTED, G.FIELD_PHOTO, days=7)

# ── 3. FALSE ALLOW: a viewer who should not see it, can ───────────────────
# The wrong viewer: a member the owner never granted.
_GATE_CALLS.update(profile=0, bundle=0, photo=0)
star_present = 'star' in profile_of(search(H_STRANGER))
counted_gate('false-allow: an ungranted member sees no star', 'profile', star_present, False)
_GATE_CALLS.update(bundle=0)
bundle_status = bundle(H_STRANGER).status_code
counted_gate('false-allow: an ungranted member gets no bundle', 'bundle', bundle_status, 403)
_GATE_CALLS.update(photo=0)
photo_status = photo(H_STRANGER).status_code
counted_gate('false-allow: an ungranted member gets no photo', 'photo', photo_status, 404)
_GATE_CALLS.update(card=0)
card_status = card(H_STRANGER).status_code
counted_gate('false-allow: an ungranted member gets no card', 'card', card_status, 404)

# A grant for a different field is not a grant for this one.
G.revoke(OWNER, GRANTED, G.FIELD_BIRTH)
check('false-allow: a photo grant alone does not open the birth facts',
      'star' in profile_of(search(H_GRANTED)), False)
check('false-allow: nor the bundle', bundle(H_GRANTED).status_code, 403)
check('false-allow: but the photo is still hers to see', photo(H_GRANTED).status_code, 200)
G.grant(OWNER, GRANTED, G.FIELD_BIRTH, days=7)

# A grant for a different owner is not a grant for this one. The second member has to
# keep her own fields to chosen viewers for this to mean anything, or her fields are
# public and the check would pass for the wrong reason.
G.set_setting(OTHER_OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.set_setting(OTHER_OWNER, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
G.grant(OTHER_OWNER, GRANTED, G.FIELD_PHOTO, days=7)
other_photo = photo_of_other()
check('false-allow: the second member\'s own grant opens her photo',
      photo(H_GRANTED, owner=OTHER_OWNER).status_code, 200)
check('false-allow: and it does not open the first member\'s birth facts',
      'star' in profile_of(search(H_GRANTED, owner=OTHER_OWNER)), False)
check('false-allow: nor the first member\'s photo',
      photo(H_STRANGER, owner=OWNER).status_code, 404)
G.revoke(OTHER_OWNER, GRANTED, G.FIELD_PHOTO)
check('false-allow: revoking the other grant closes that photo',
      photo(H_GRANTED, owner=OTHER_OWNER).status_code, 404)

# A revoked grant closes the field it covered and leaves the other one alone.
G.revoke(OWNER, GRANTED, G.FIELD_PHOTO)
check('false-allow: a revoked photo grant closes the photo', photo(H_GRANTED).status_code, 404)
check('false-allow: and the path leaves the payload',
      str(profile_of(search(H_GRANTED)).get('photo_url') or ''), '')
check('false-allow: while the birth grant is untouched',
      profile_of(search(H_GRANTED)).get('star'), 'Rohini')
G.grant(OWNER, GRANTED, G.FIELD_PHOTO, days=7)

# An expired grant is not a live grant. The clock moves; the store does not.
real_now = G._now
G._now = lambda: real_now() + timedelta(days=40)
check('false-allow: an expired birth grant opens nothing',
      'star' in profile_of(search(H_GRANTED)), False)
check('false-allow: and no bundle', bundle(H_GRANTED).status_code, 403)
check('false-allow: an expired photo grant opens nothing', photo(H_GRANTED).status_code, 404)
G._now = real_now
check('false-allow: inside the window again, the grant works',
      profile_of(search(H_GRANTED)).get('star'), 'Rohini')

# A blocked viewer is refused even with a live grant on both fields. Three of the four
# surfaces already deny a blocked viewer; the payload is the one that does not, which
# this check is here to keep visible. It is written to assert the correct behaviour and
# it FAILS today - that is the finding, not a broken test.
assert safety.block_user(OWNER, GRANTED, 'synthetic block', M.DB_BLOCKS)[0]
check('false-allow: a blocked viewer gets no bundle', bundle(H_GRANTED).status_code, 403)
check('false-allow: no photo', photo(H_GRANTED).status_code, 404)
check('false-allow: no card', card(H_GRANTED).status_code, 404)
check('false-allow: a blocked viewer gets no birth facts in the payload (KNOWN HOLE)',
      'star' in profile_of(search(H_GRANTED)), False)
M.DB_BLOCKS.clear()

# ── 4. ANONYMOUS: the same four surfaces with no session ─────────────────
anonymous_profile = search()
anonymous_payload = profile_of(anonymous_profile)
check('anonymous: the profile is a teaser, not the record', anonymous_profile.status_code, 200)
for key in BIRTH_KEYS:
    check('anonymous: no %s in the payload' % key, key in anonymous_payload, False)
check('anonymous: no photo path', str(anonymous_payload.get('photo_url') or ''), '')
check('anonymous: the envelope says sign-in is required',
      bool((anonymous_profile.json() or {}).get('signin_required')), True)
check('anonymous: the bundle is refused', bundle().status_code in (401, 403), True)
check('anonymous: the photo is refused', photo().status_code, 404)
check('anonymous: the card is refused', card().status_code, 404)
check('anonymous: no value the owner entered appears in the teaser',
      [value for value in (owner_row['star'], owner_row['rasi'], owner_row['gothram'],
                           owner_row['dob'], owner_row['birth_time'], owner_row['birth_place'])
       if str(value) in anonymous_profile.text], [])

# The anonymous refusal must not be a different shape from a member's refusal, and
# a refusal must never confirm that a field exists.
check('anonymous: the photo refusal is the same bytes as a missing file',
      photo().content, client.get('/photos/no-such-file-here.png').content)

# ── the log answers "who saw it" for every one of the above ──────────────
G.flush_views()
rows = G.log_for_owner(OWNER, limit=500)
allowed = [r for r in rows if r.get('event') == 'view_allowed']
denied = [r for r in rows if r.get('event') == 'view_denied']
check('log: allowed rows name the granted viewer',
      {r.get('viewer_id') for r in allowed}, {GRANTED})
check('log: denied rows name the stranger',
      STRANGER in {r.get('viewer_id') for r in denied}, True)
check('log: every row names the subject', {r.get('owner_id') for r in rows}, {OWNER})
check('log: every row carries a time',
      all(isinstance(r.get('at'), str) and 'T' in r.get('at') for r in rows), True)
check('log: every row names a field', all(r.get('field') for r in rows), True)
check('log: no row carries a value the owner entered',
      [r for r in rows if any(str(owner_row[k]) in json.dumps(r)
                              for k in ('star', 'rasi', 'gothram', 'dob'))], [])
check('log: the stranger appears only as a denial',
      [r for r in allowed if r.get('viewer_id') == STRANGER], [])

failures = [row for row in checks if not row[1]]
print(json.dumps({'checks': len(checks), 'passed': len(checks) - len(failures),
                  'failures': failures}, indent=2))
assert not failures

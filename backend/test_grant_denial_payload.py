"""The denial is a payload fact, not a component fact, and both sides leave a row.

The failure this file exists to catch is a page that renders a masked value where it
should render nothing: "9x....30" or "1996-**-**" looks like working software and is
still a disclosure of the shape of the field. So every check below reads the served
response, not the screen:

  * a denied viewer's profile payload has no birth keys at all - absent, not blank,
    not masked - and no photo path;
  * a granted viewer's payload, same route, same moment, carries them;
  * the full birth bundle is a 403 to the denied viewer and a 200 to the granted one,
    and the 403 body carries none of the owner's values;
  * the photo file is the same 404 a missing file gets, byte for byte;
  * each of those reads writes exactly one row naming the viewer, the subject, the
    field and the time, and no row contains a field value.

Synthetic members in an isolated store. No real record, no production database.
"""
import json
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores('grant-denial-payload')
os.environ.update(TSAP_AUTH_MODE='prod', TSAP_AUTH_SECRET=secrets.token_hex(32),
                  APP_ENV='test', MEMBER_COOKIE_SESSIONS='0',
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))

import main as M
import hardening as H
import profile_grants as G
from fastapi.testclient import TestClient
from PIL import Image

OWNER, GRANTED, DENIED = 'SYNDP1', 'SYNDP2', 'SYNDP3'
PHOTO = 'grant-denial-payload.png'
BIRTH_KEYS = ('star', 'rasi', 'gothram')
FULL_KEYS = ('dob', 'birth_time', 'birth_place', 'star', 'rasi', 'gothram', 'dosham')

owner = dict(tsap_id=OWNER, full_name='Synthetic owner', gender='Bride', age=29,
             status='approved', is_approved=True, is_active=True,
             dob='1996-04-12', birth_time='04:35 AM', birth_place='Warangal',
             star='Rohini', rasi='Vrishabha', gothram='Kashyapa', dosham='No',
             photo_private=False, privacy_mode='public', photo_status='approved',
             photo_url='/photos/' + PHOTO, photo_urls=['/photos/' + PHOTO],
             phone='9000099001', email='owner@example.invalid')
M.DB_USERS[:] = [owner,
                 dict(tsap_id=GRANTED, full_name='Synthetic granted', gender='Groom', age=31,
                      status='approved', is_approved=True, is_active=True),
                 dict(tsap_id=DENIED, full_name='Synthetic denied', gender='Groom', age=32,
                      status='approved', is_approved=True, is_active=True)]
M._reindex_users()
M.DB_BLOCKS.clear()
Path(M.PHOTO_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
Image.new('RGB', (28, 28), (33, 55, 77)).save(Path(M.PHOTO_MEDIA_DIR) / PHOTO)
card = Path(M.CARD_MEDIA_DIR) / (OWNER + '.png')
card.parent.mkdir(parents=True, exist_ok=True)
Image.new('RGB', (40, 60), (90, 20, 40)).save(card)
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H_GRANTED = {'X-TSAP-Token': H.sign_token(GRANTED)}
H_DENIED = {'X-TSAP-Token': H.sign_token(DENIED)}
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


def profile(headers=None):
    """The member-facing profile surface: /api/search/{id} signed in."""
    return client.get('/api/search/' + OWNER, headers=headers)


def bundle(headers=None):
    return client.get('/api/profile/%s/birth-details' % OWNER, headers=headers)


def photo(headers=None):
    return client.get('/photos/' + PHOTO, headers=headers)


def card_png(headers=None):
    return client.get('/cards/%s.png' % OWNER, headers=headers)


def payload(response):
    try:
        body = response.json()
    except Exception:
        return {}
    return body.get('profile') if isinstance(body.get('profile'), dict) else body


# ── the member keeps both fields to chosen people ──────────────────────────
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
G.grant(OWNER, GRANTED, G.FIELD_BIRTH, days=7)
G.grant(OWNER, GRANTED, G.FIELD_PHOTO, days=7)

# ── DENIED FIRST: the payload carries nothing, not a mask ──────────────────
before = seen()
denied_response = profile(H_DENIED)
denied = payload(denied_response)
check('the profile is still listed to a denied viewer', denied_response.status_code, 200)
check('no star in the denied payload', 'star' in denied, False)
check('no rasi in the denied payload', 'rasi' in denied, False)
check('no gothram in the denied payload', 'gothram' in denied, False)
for key in ('dob', 'birth_time', 'birth_place', 'dosham'):
    check('no %s key in the denied payload at all' % key, key in denied, False)
check('no photo path in the denied payload', str(denied.get('photo_url') or ''), '')
check('the denied payload says the photo is not shared',
      bool(denied.get('has_photo')), False)
# A mask is a disclosure of the shape. Nothing the owner entered may appear anywhere.
raw = denied_response.text
leaked = [value for value in (owner['star'], owner['rasi'], owner['gothram'], owner['dob'],
                              owner['birth_time'], owner['birth_place'], PHOTO)
          if str(value) and str(value) in raw]
check('no value the owner entered appears anywhere in the denied response', leaked, [])
denied_rows = added(before)
check('the denied read writes exactly one row', len(denied_rows), 1)
check('the row says the viewer was refused',
      denied_rows[0].get('event') if denied_rows else None, 'view_denied')
check('the row names the viewer', denied_rows[0].get('viewer_id') if denied_rows else None, DENIED)
check('the row names the subject', denied_rows[0].get('owner_id') if denied_rows else None, OWNER)
check('the row names the field', denied_rows[0].get('field') if denied_rows else None, 'astro')
check('the row carries a time',
      isinstance(denied_rows[0].get('at'), str) and 'T' in str(denied_rows[0].get('at')), True)

# ── GRANTED: same route, same moment, the fields are there ─────────────────
before = seen()
granted_response = profile(H_GRANTED)
granted = payload(granted_response)
check('the granted viewer is served the profile', granted_response.status_code, 200)
for key in BIRTH_KEYS:
    check('the granted payload carries %s' % key, key in granted, True)
    check('and it is the owner\'s value for %s' % key, granted.get(key), owner[key])
check('the granted payload carries the photo path', str(granted.get('photo_url') or ''), '/photos/' + PHOTO)
check('the granted payload says there is a photo', bool(granted.get('has_photo')), True)
granted_rows = added(before)
check('the granted read writes exactly one row', len(granted_rows), 1)
check('the row says the viewer was allowed',
      granted_rows[0].get('event') if granted_rows else None, 'view_allowed')
check('the row names the granted viewer',
      granted_rows[0].get('viewer_id') if granted_rows else None, GRANTED)

# The difference, stated as the thing that changed: keys present in one and not the other.
only_granted = sorted(set(granted) - set(denied))
check('the payload difference is exactly the birth fields',
      [key for key in only_granted if key in BIRTH_KEYS], sorted(BIRTH_KEYS))
check('the granted payload is the larger one', len(granted) > len(denied), True)

# The photo path above is the grant's doing, not the older photo_private switch's:
# the switch is off in this fixture, so a signed-in member would otherwise have been
# shown the URL. Now turn the older switch on - the state most members are in - and
# check that a grant still opens the photo, because that is the promise: she granted
# this viewer, so this viewer sees it, on the page and on the route.
owner.update(photo_private=True, privacy_mode='private')
assert M._persist_core_state()
before = seen()
denied_private = payload(profile(H_DENIED))
check('with the old switch on, the denied payload has no photo path',
      str(denied_private.get('photo_url') or ''), '')
check('and no photo flag', bool(denied_private.get('has_photo')), False)
check('and the denied viewer gets no bytes', photo(H_DENIED).status_code, 404)

before = seen()
granted_private = payload(profile(H_GRANTED))
check('with the old switch on, the granted viewer is given the path',
      str(granted_private.get('photo_url') or ''), '/photos/' + PHOTO)
check('and the photo flag', bool(granted_private.get('has_photo')), True)
check('and the granted viewer gets the bytes', photo(H_GRANTED).status_code, 200)
private_rows = [r for r in added(before) if r.get('field') == 'photo']
check('the granted read is recorded as a granted read, not a public one',
      sorted({r.get('surface') for r in private_rows}), ['photo'])
owner.update(photo_private=False, privacy_mode='public')
assert M._persist_core_state()

# ── the full bundle: 403 to the denied viewer, 200 to the granted one ──────
before = seen()
denied_bundle = bundle(H_DENIED)
check('the bundle is refused to the denied viewer', denied_bundle.status_code, 403)
check('and its body carries no value the owner entered',
      [value for value in (owner['dob'], owner['birth_time'], owner['birth_place'], owner['star'])
       if str(value) in denied_bundle.text], [])
stranger_bundle = client.get('/api/profile/%s/birth-details' % OWNER,
                             headers={'X-TSAP-Token': H.sign_token('SYNDP9')})
check('a member who does not exist gets the same bytes as the denied viewer',
      stranger_bundle.content, denied_bundle.content)
bundle_rows = added(before)
check('the refused bundle writes a denial row per read that reached the decision',
      [r.get('event') for r in bundle_rows].count('view_denied') >= 1, True)

before = seen()
granted_bundle = bundle(H_GRANTED)
check('the bundle is served to the granted viewer', granted_bundle.status_code, 200)
details = (granted_bundle.json() or {}).get('birth_details') or {}
for key in FULL_KEYS:
    check('the granted bundle carries %s' % key, key in details, True)
check('with the owner\'s value for the date of birth', details.get('dob'), owner['dob'])
check('the granted bundle read writes an allowed row',
      [r.get('event') for r in added(before)].count('view_allowed') >= 1, True)

# ── the photo: bytes or the same 404 a missing file gets ──────────────────
before = seen()
denied_photo = photo(H_DENIED)
check('the denied viewer gets no photo bytes', denied_photo.status_code, 404)
missing = client.get('/photos/no-such-file-in-this-store.png', headers=H_DENIED)
check('and the refusal is byte-identical to a missing file', denied_photo.content, missing.content)
granted_photo = photo(H_GRANTED)
check('the granted viewer gets the photo', granted_photo.status_code, 200)
check('and it is an image', granted_photo.headers.get('content-type', '').startswith('image/'), True)
check('the photo is never cacheable', granted_photo.headers.get('cache-control'), 'private, no-store')

# ── the card ───────────────────────────────────────────────────────────────
check('the denied viewer gets no card', card_png(H_DENIED).status_code, 404)
check('the granted viewer gets the card', card_png(H_GRANTED).status_code, 200)

# ── no row carries a value, and the owner reads her own record freely ─────
values = [str(owner[key]) for key in FULL_KEYS if str(owner.get(key) or '')]
offenders = [row for row in rows()
             if any(value in json.dumps(row) for value in values)]
check('no log row anywhere carries a value the owner entered', offenders, [])
before = seen()
check('the owner reads her own profile', profile(H_OWNER).status_code, 200)
check('and her own bundle', bundle(H_OWNER).status_code, 200)
check('and writes no row for reading her own record', added(before), [])

failures = [row for row in checks if not row[1]]
print(json.dumps({'checks': len(checks), 'passed': len(checks) - len(failures),
                  'failures': failures,
                  'keys_only_in_granted': only_granted,
                  'denied_row': denied_rows[0] if denied_rows else {},
                  'granted_row': granted_rows[0] if granted_rows else {}}, indent=2))
assert not failures

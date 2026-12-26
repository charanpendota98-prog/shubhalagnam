"""A row with no gender provenance is UNCONFIRMED, not suspect, and must be asked once.

Eight rows were written before the register form stopped inventing a gender (fixed in
d0d6f8f9). They carry no gender_source at all, and _gender_review_block returned "" for
them - may be approved - so the gate built for exactly this case could not see the rows it
was built for. The member was never asked, and the wrong value stayed wrong forever.

These hold the absence case: no gender_source means unconfirmed, one confirmation settles it
and records its own provenance, and a row that already knows how its gender was set is
untouched by any of it.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('gender-legacy-confirm')
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-gender-legacy-' + 'x' * 32,
                  MEMBER_COOKIE_SESSIONS='0')
from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app)
TSAP = 'MV-GEN-LEGACY'


def seed(**extra):
    user = {'tsap_id': TSAP, 'full_name': 'Ravi Kumar', 'phone': '9876500123', 'gender': 'Bride',
            'credits': 0, 'plan': 'FREE', 'status': 'approved', 'is_approved': True,
            'is_active': True, 'profile_for': 'Self'}
    user.update(extra)
    M.DB_USERS[:] = [user]
    M._reindex_users()
    return user


def auth_headers():
    token = H.sign_token(TSAP)
    return {'x-tsap-token': token}


def test_a_legacy_row_is_unconfirmed_not_approvable():
    user = seed()  # no gender_source, no gender_review: the shape the eight rows have
    assert 'gender_source' not in user
    assert M._gender_review_block(user) == 'unconfirmed', \
        'a row with no provenance must be asked, not silently approved'


def test_a_row_that_knows_its_provenance_is_left_alone():
    for source in ('chosen', 'derived', 'unknown', 'confirmed-legacy'):
        user = seed(gender_source=source)
        assert M._gender_review_block(user) == '', f'{source} must not be treated as unconfirmed'


def test_a_mismatch_keeps_its_own_reason():
    user = seed(gender_source='mismatch')
    assert M._gender_review_block(user) == 'mismatch'


def test_confirming_settles_the_row_and_records_its_own_provenance():
    seed()
    answer = CLIENT.post('/api/profile/gender-confirm',
                         json={'tsap_id': TSAP, 'gender': 'Bride'}, headers=auth_headers())
    assert answer.status_code == 200, answer.text
    user = M._find_user(TSAP)
    assert M._gender_review_block(user) == '', 'a confirmation must settle the row'
    assert user.get('gender_source') == 'confirmed-legacy', user.get('gender_source')


def test_confirming_does_not_overwrite_a_known_provenance():
    seed(gender_source='chosen')
    answer = CLIENT.post('/api/profile/gender-confirm',
                         json={'tsap_id': TSAP, 'gender': 'Bride'}, headers=auth_headers())
    assert answer.status_code == 200, answer.text
    user = M._find_user(TSAP)
    assert user.get('gender_source') == 'chosen', 'a member who chose their gender keeps that record'


def test_a_confirmation_that_differs_leaves_the_row_for_correction():
    seed()
    answer = CLIENT.post('/api/profile/gender-confirm',
                         json={'tsap_id': TSAP, 'gender': 'Groom'}, headers=auth_headers())
    assert answer.status_code == 200, answer.text
    user = M._find_user(TSAP)
    assert user.get('gender') == 'Bride', 'the confirm route must not rewrite the record'
    assert M._gender_review_block(user) == 'member_says_other', M._gender_review_block(user)

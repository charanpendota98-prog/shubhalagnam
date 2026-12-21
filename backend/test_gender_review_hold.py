"""A gender that disagrees with the member's own answer is held, not flipped.

A name and a photo are evidence, not proof, and writing Groom over Bride from a
photograph is the same class of error as the bug that produced the disagreement.
So a pending row whose gender the member never chose - or that a reviewer flags -
cannot be approved until the member confirms. Nothing is rewritten in either
direction, and the count stops being wrong because those rows are not approved as
brides on a guess.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce', TSAP_AUTH_SECRET='gender-review-isolated-secret', WA_MODE='off')
from test_storage import isolate_test_stores
isolate_test_stores('gender-review')
real_connect = socket.socket.connect
def connect(self, address):
    if isinstance(address, tuple) and address[0] not in ('127.0.0.1', 'localhost', '::1'):
        raise OSError('External network blocked during isolated test')
    return real_connect(self, address)
socket.socket.connect = connect
import unittest
import hardening
import main
import profile_history as PH
from testutil_client import TestClient
from testutil_photos import TEST_PROFILE_PHOTO

ADMIN = {'X-Admin-Key': hardening.ADMIN_KEY}


class GenderReviewHold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(main.app, raise_server_exceptions=False)
        cls.n = 0

    def signup(self, registrant='self', gender='Bride'):
        type(self).n += 1
        n = self.n
        payload = {
            'gender': gender, 'height': '5ft3', 'marital_status': 'Pelli Kaledu', 'caste': 'Reddy',
            'district': 'Nalgonda', 'state': 'TS', 'full_name': 'Synthetic Review ' + chr(64 + n),
            'phone': '900007%04d' % n, 'job': 'Teacher', 'education': 'BEd', 'salary': '40k',
            'password': 'SyntheticSignup123!', 'dob': '1999-06-15', 'religion': 'Hindu',
            'consent_confirmed': 'true', 'photo_consent_confirmed': 'true', 'registrant': registrant,
        }
        r = self.c.post('/api/register', data=payload, files={'photo_file': ('profile.jpg', TEST_PROFILE_PHOTO, 'image/jpeg')})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()['tsap_id']

    def record(self, tsap_id):
        return next(x for x in main.DB_USERS if x['tsap_id'] == tsap_id)

    def token(self, tsap_id):
        return {'X-Tsap-Token': hardening.sign_token(tsap_id)}

    def approve(self, tsap_id):
        return self.c.post('/api/admin/approve/' + tsap_id, headers=ADMIN)

    def test_a_flagged_row_cannot_be_approved_until_the_member_confirms(self):
        tsap_id = self.signup()
        r = self.c.post('/api/admin/profile/%s/gender-hold' % tsap_id, headers=ADMIN,
                        json={'reason': 'name and photo read male; member submitted Bride'})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['blocked'], 'held')
        refused = self.approve(tsap_id)
        self.assertEqual(refused.status_code, 409, refused.text)
        self.assertEqual(refused.json()['detail']['reason'], 'GENDER_CONFIRMATION_REQUIRED')
        self.assertFalse(self.record(tsap_id).get('is_approved'))
        # Nothing was rewritten in the meantime.
        self.assertEqual(self.record(tsap_id)['gender'], 'Bride')

        confirmed = self.c.post('/api/profile/gender-confirm', headers=self.token(tsap_id),
                                json={'tsap_id': tsap_id, 'gender': 'Bride'})
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        self.assertTrue(confirmed.json()['matches_record'])
        self.assertEqual(confirmed.json()['blocked'], '')
        self.assertEqual(self.approve(tsap_id).status_code, 200)

    def test_a_member_who_confirms_the_other_gender_stays_blocked(self):
        tsap_id = self.signup()
        self.c.post('/api/admin/profile/%s/gender-hold' % tsap_id, headers=ADMIN, json={'reason': 'reviewer read'})
        confirmed = self.c.post('/api/profile/gender-confirm', headers=self.token(tsap_id),
                                json={'tsap_id': tsap_id, 'gender': 'Groom'})
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        self.assertFalse(confirmed.json()['matches_record'])
        self.assertEqual(confirmed.json()['blocked'], 'member_says_other')
        # The record is untouched; the correction route is what writes.
        self.assertEqual(self.record(tsap_id)['gender'], 'Bride')
        self.assertEqual(self.approve(tsap_id).status_code, 409)

        corrected = self.c.post('/api/admin/profile/%s/correction' % tsap_id, headers=ADMIN,
                                json={'field': 'gender', 'value': 'Groom'})
        self.assertEqual(corrected.status_code, 200, corrected.text)
        self.assertEqual(self.record(tsap_id)['gender'], 'Groom')
        self.assertEqual(self.approve(tsap_id).status_code, 200)

    def test_a_relationship_answer_that_implied_another_gender_blocks_on_its_own(self):
        # "My son" implies a groom; a bride arriving with it is a value nobody chose.
        tsap_id = self.signup(registrant='son', gender='Bride')
        self.assertEqual(self.record(tsap_id)['gender_source'], 'mismatch')
        refused = self.approve(tsap_id)
        self.assertEqual(refused.status_code, 409, refused.text)
        self.assertEqual(refused.json()['detail']['blocked_by'], 'mismatch')

    def test_a_consistent_row_is_not_held(self):
        tsap_id = self.signup(registrant='daughter', gender='Bride')
        self.assertEqual(self.approve(tsap_id).status_code, 200)

    def test_release_clears_the_hold(self):
        tsap_id = self.signup()
        self.c.post('/api/admin/profile/%s/gender-hold' % tsap_id, headers=ADMIN, json={'reason': 'check'})
        self.assertEqual(self.approve(tsap_id).status_code, 409)
        released = self.c.post('/api/admin/profile/%s/gender-hold' % tsap_id, headers=ADMIN,
                               json={'release': True})
        self.assertEqual(released.status_code, 200, released.text)
        self.assertEqual(released.json()['blocked'], '')
        self.assertEqual(self.approve(tsap_id).status_code, 200)

    def test_hold_needs_a_reason_and_staff(self):
        tsap_id = self.signup()
        r = self.c.post('/api/admin/profile/%s/gender-hold' % tsap_id, headers=ADMIN, json={})
        self.assertEqual(r.status_code, 400, r.text)
        r = self.c.post('/api/admin/profile/%s/gender-hold' % tsap_id, json={'reason': 'x'})
        self.assertIn(r.status_code, (401, 403), r.text)

    def test_confirmation_needs_the_member_session(self):
        tsap_id = self.signup()
        r = self.c.post('/api/profile/gender-confirm', json={'tsap_id': tsap_id, 'gender': 'Bride'})
        self.assertIn(r.status_code, (401, 403), r.text)

    def test_a_staff_recorded_answer_settles_the_row_and_says_so(self):
        tsap_id = self.signup()
        self.c.post('/api/admin/profile/%s/gender-hold' % tsap_id, headers=ADMIN, json={'reason': 'reviewer read'})
        self.assertEqual(self.approve(tsap_id).status_code, 409)
        r = self.c.post('/api/admin/profile/%s/gender-confirmation' % tsap_id, headers=ADMIN,
                        json={'gender': 'Bride', 'channel': 'phone', 'said_on': '2026-12-21'})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body['matches_record'])
        self.assertEqual(body['blocked'], '')
        # The sentence says staff recorded it, never that the member confirmed on the site.
        self.assertTrue(body['recorded_as'].startswith('Staff recorded: the member said Bride on 2026-12-21'))
        self.assertNotIn('confirmed', body['recorded_as'].lower())
        self.assertEqual(self.approve(tsap_id).status_code, 200)

    def test_a_staff_recorded_answer_that_differs_blocks_until_corrected(self):
        tsap_id = self.signup()
        r = self.c.post('/api/admin/profile/%s/gender-confirmation' % tsap_id, headers=ADMIN,
                        json={'gender': 'Groom', 'channel': 'in_person', 'said_on': '2026-12-20'})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()['matches_record'])
        self.assertEqual(r.json()['blocked'], 'member_said_other')
        self.assertEqual(self.record(tsap_id)['gender'], 'Bride')
        self.assertEqual(self.approve(tsap_id).status_code, 409)
        corrected = self.c.post('/api/admin/profile/%s/correction' % tsap_id, headers=ADMIN,
                                json={'field': 'gender', 'value': 'Groom'})
        self.assertEqual(corrected.status_code, 200, corrected.text)
        self.assertEqual(self.approve(tsap_id).status_code, 200)

    def test_a_recorded_answer_needs_a_channel_and_a_date(self):
        tsap_id = self.signup()
        r = self.c.post('/api/admin/profile/%s/gender-confirmation' % tsap_id, headers=ADMIN,
                        json={'gender': 'Bride', 'said_on': '2026-12-21'})
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()['detail']['reason'], 'CHANNEL_REQUIRED')
        r = self.c.post('/api/admin/profile/%s/gender-confirmation' % tsap_id, headers=ADMIN,
                        json={'gender': 'Bride', 'channel': 'phone'})
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()['detail']['reason'], 'DATE_REQUIRED')
        r = self.c.post('/api/admin/profile/%s/gender-confirmation' % tsap_id, headers=ADMIN,
                        json={'gender': 'Bride', 'channel': 'phone', 'said_on': '21-12-2026'})
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()['detail']['reason'], 'DATE_INVALID')

    def test_a_recorded_answer_is_staff_only_and_trails_its_own_event(self):
        tsap_id = self.signup()
        r = self.c.post('/api/admin/profile/%s/gender-confirmation' % tsap_id,
                        json={'gender': 'Bride', 'channel': 'phone', 'said_on': '2026-12-21'})
        self.assertIn(r.status_code, (401, 403), r.text)
        self.c.post('/api/admin/profile/%s/gender-confirmation' % tsap_id, headers=ADMIN,
                    json={'gender': 'Bride', 'channel': 'phone', 'said_on': '2026-12-21'})
        row = next(row for row in PH.read(tsap_id) if row['event'] == 'gender_recorded_by_staff')
        self.assertEqual(row['source'], 'admin')
        self.assertTrue(row['actor'].startswith('control:'))
        self.assertNotIn('to', row)

    def test_the_hold_and_the_confirmation_are_in_the_trail(self):
        tsap_id = self.signup()
        self.c.post('/api/admin/profile/%s/gender-hold' % tsap_id, headers=ADMIN, json={'reason': 'trail check'})
        self.c.post('/api/profile/gender-confirm', headers=self.token(tsap_id),
                    json={'tsap_id': tsap_id, 'gender': 'Bride'})
        events = [row['event'] for row in PH.read(tsap_id)]
        self.assertIn('gender_review_held', events)
        self.assertIn('gender_confirmed', events)
        held = next(row for row in PH.read(tsap_id) if row['event'] == 'gender_review_held')
        self.assertEqual(held['source'], 'admin')
        self.assertTrue(held['actor'].startswith('control:'))
        self.assertNotIn('to', held)  # a review flag is marked, never quoted


if __name__ == '__main__':
    unittest.main()

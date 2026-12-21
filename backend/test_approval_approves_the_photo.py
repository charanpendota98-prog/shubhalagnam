"""Approving a profile approves its photo, in that order.

Every pending member carries photo_status "pending". The approval route used to set
only is_approved and status, and the card is rebuilt during approval - so a member
went live with a monogram where their face belongs. Two properties are tested here and
the second is the one that is easy to get wrong:

  1. the photo decision travels with the profile decision, and the route refuses when
     the photo cannot be approved;
  2. the photo is approved BEFORE the card is rebuilt. A fix that sets the photo after
     the rebuild looks identical in the record and produces a faceless card.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce', TSAP_AUTH_SECRET='one-action-approval-secret', WA_MODE='off')
from test_storage import isolate_test_stores
isolate_test_stores('one-action-approval')
real_connect = socket.socket.connect
def connect(self, address):
    if isinstance(address, tuple) and address[0] not in ('127.0.0.1', 'localhost', '::1'):
        raise OSError('External network blocked during isolated test')
    return real_connect(self, address)
socket.socket.connect = connect
import unittest
import hardening
import main
from testutil_client import TestClient
from testutil_photos import TEST_PROFILE_PHOTO

ADMIN = {'X-Admin-Key': hardening.ADMIN_KEY}


class ApprovalApprovesThePhoto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(main.app, raise_server_exceptions=False)
        cls.n = 0

    def signup(self):
        type(self).n += 1
        n = self.n
        payload = {
            'gender': 'Groom', 'height': "5'6\"", 'marital_status': 'Pelli Kaledu', 'caste': 'Reddy',
            'district': 'Nalgonda', 'state': 'TS', 'full_name': 'Synthetic Approval ' + chr(64 + n),
            'phone': '900009%04d' % n, 'job': 'Teacher', 'education': 'BEd', 'salary': '40k',
            'password': 'SyntheticSignup123!', 'dob': '1996-06-15', 'religion': 'Hindu',
            'consent_confirmed': 'true', 'photo_consent_confirmed': 'true', 'registrant': 'self',
            'family_type': 'Nuclear', 'about_myself': 'Synthetic text for an isolated test only, long enough to satisfy the minimum length check.',
            'expectations': 'Synthetic expectations for an isolated test only, written to satisfy the minimum length check.',
        }
        r = self.c.post('/api/register', data=payload, files={'photo_file': ('profile.jpg', TEST_PROFILE_PHOTO, 'image/jpeg')})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()['tsap_id']

    def record(self, tsap_id):
        return next(x for x in main.DB_USERS if x['tsap_id'] == tsap_id)

    def test_approval_approves_the_photo_too(self):
        tsap_id = self.signup()
        self.assertEqual(self.record(tsap_id)['photo_status'], 'pending')
        r = self.c.post('/api/admin/approve/' + tsap_id, headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        user = self.record(tsap_id)
        self.assertTrue(user['is_approved'])
        self.assertEqual(user['photo_status'], 'approved')
        self.assertTrue(user['has_photo'])
        self.assertTrue(user['photo_urls'])

    def test_the_photo_is_approved_before_the_card_is_rebuilt(self):
        # The card is built from the profile's moderation state, so this records what
        # that state was at the moment the rebuild ran. Approving the photo afterwards
        # would leave the card with a monogram and this assertion catches it.
        tsap_id = self.signup()
        seen = []
        original = main._regenerate_profile_card

        def spy(profile):
            seen.append(str(profile.get('photo_status') or ''))
            return original(profile)

        main._regenerate_profile_card = spy
        try:
            r = self.c.post('/api/admin/approve/' + tsap_id, headers=ADMIN)
            self.assertEqual(r.status_code, 200, r.text)
        finally:
            main._regenerate_profile_card = original
        self.assertTrue(seen, 'the card was never rebuilt during approval')
        self.assertEqual(seen[0], 'approved', 'the card was rebuilt before the photo was approved: %r' % (seen,))

    def test_a_rejected_photo_blocks_approval(self):
        tsap_id = self.signup()
        self.record(tsap_id)['photo_status'] = 'rejected'
        r = self.c.post('/api/admin/approve/' + tsap_id, headers=ADMIN)
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(r.json()['detail']['reason'], 'PHOTO_NOT_APPROVABLE')
        self.assertFalse(self.record(tsap_id).get('is_approved'))
        self.assertEqual(self.record(tsap_id)['photo_status'], 'rejected')

    def test_a_member_with_no_photo_file_blocks_approval(self):
        tsap_id = self.signup()
        user = self.record(tsap_id)
        user['photo_url'] = ''
        user['photo_urls'] = []
        r = self.c.post('/api/admin/approve/' + tsap_id, headers=ADMIN)
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(r.json()['detail']['reason'], 'PHOTO_REQUIRED')
        self.assertFalse(self.record(tsap_id).get('is_approved'))

    def test_the_control_panel_approval_does_the_same(self):
        # Both approval paths must behave the same, or a reviewer using the panel gets
        # the faceless card the API refuses. The session guard is stubbed to an owner
        # session so the path's own logic is what runs.
        tsap_id = self.signup()
        self.record(tsap_id)['photo_status'] = 'rejected'
        original = main._control_write_guard
        main._control_write_guard = lambda request, roles=None: {"role": "owner", "username": "synthetic-owner", "csrf": "synthetic"}
        try:
            r = self.c.post('/api/control/profile/%s/action' % tsap_id,
                            headers=ADMIN, json={'action': 'approve'})
            self.assertEqual(r.status_code, 409, r.text)
            self.assertEqual(r.json()['detail']['reason'], 'PHOTO_NOT_APPROVABLE')
            self.assertFalse(self.record(tsap_id).get('is_approved'))

            self.record(tsap_id)['photo_status'] = 'pending'
            ok = self.c.post('/api/control/profile/%s/action' % tsap_id, headers=ADMIN, json={'action': 'approve'})
            self.assertEqual(ok.status_code, 200, ok.text)
            self.assertEqual(self.record(tsap_id)['photo_status'], 'approved')
        finally:
            main._control_write_guard = original

if __name__ == '__main__':
    unittest.main()

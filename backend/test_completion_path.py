"""A member who registered through the quick form can still reach a review submission.

The default registration form does not ask for height, marital status, about you,
expectations or family type, and the review gate requires all five. So every quick
registration lands in a state the gate refuses, and the only way out is the member
filling those five later. This proves the later path works server-side: save the five,
then submit, and the gate accepts.

If this ever fails, the "finish your profile" entry point is pointing at a door that
does not open.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce', TSAP_AUTH_SECRET='completion-path-isolated-secret', WA_MODE='off')
from test_storage import isolate_test_stores
isolate_test_stores('completion-path')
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


class CompletionPath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(main.app, raise_server_exceptions=False)
        cls.n = 0

    def quick_signup(self):
        """What the quick form submits: no height, marital status, about, expectations or family type."""
        type(self).n += 1
        n = self.n
        payload = {
            'gender': 'Bride', 'caste': 'Reddy', 'district': 'Nalgonda', 'state': 'TS',
            'full_name': 'Synthetic Completion ' + chr(64 + n), 'phone': '900008%04d' % n,
            'password': 'SyntheticSignup123!', 'dob': '1999-06-15', 'religion': 'Hindu',
            'education': 'BEd', 'job': 'Teacher',
            'consent_confirmed': 'true', 'photo_consent_confirmed': 'true', 'registrant': 'self',
        }
        r = self.c.post('/api/register', data=payload, files={'photo_file': ('profile.jpg', TEST_PROFILE_PHOTO, 'image/jpeg')})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()['tsap_id']

    def token(self, tsap_id):
        return {'X-Tsap-Token': hardening.sign_token(tsap_id)}

    def review(self, tsap_id):
        r = self.c.get('/api/profile/%s/submit-for-review' % tsap_id, headers=self.token(tsap_id))
        return r

    def test_the_quick_form_leaves_the_gate_fields_empty(self):
        tsap_id = self.quick_signup()
        user = next(x for x in main.DB_USERS if x['tsap_id'] == tsap_id)
        for field in ('height', 'marital_status', 'about_myself', 'expectations', 'family_type'):
            self.assertEqual(str(user.get(field) or ''), '', field)

    def test_submit_is_refused_before_the_five_are_filled(self):
        tsap_id = self.quick_signup()
        r = self.c.post('/api/profile/%s/submit-for-review' % tsap_id, headers=self.token(tsap_id))
        self.assertEqual(r.status_code, 400, r.text)
        block = r.json()['detail']['review']
        self.assertEqual(block['state'], 'draft')
        missing = [f['key'] for f in block['missing']]
        for field in ('height', 'marital_status', 'about_myself', 'expectations', 'family_type'):
            self.assertIn(field, missing)

    def test_the_finish_screen_can_read_the_gates_own_list(self):
        # The screen that asks a returning member for the missing fields must ask with
        # the gate's list, not a copy of it, or the two drift and the member fills a
        # field the gate does not want while missing one it does.
        tsap_id = self.quick_signup()
        r = self.c.get('/api/profile/%s/review' % tsap_id, headers=self.token(tsap_id))
        self.assertEqual(r.status_code, 200, r.text)
        block = r.json()['review']
        self.assertEqual(block['state'], 'draft')
        self.assertFalse(block['can_submit'])
        self.assertEqual(sorted(f['key'] for f in block['missing']),
                         sorted(['about_myself', 'expectations', 'height', 'marital_status', 'family_type']))
        # And it needs the member's own session, not just an id. The client above
        # still carries the session cookie registration set, so this asks from a
        # fresh one that has none.
        anonymous = TestClient(main.app, raise_server_exceptions=False)
        self.assertIn(anonymous.get('/api/profile/%s/review' % tsap_id).status_code, (401, 403))

    def test_the_five_fields_can_be_saved_and_the_submission_accepted(self):
        tsap_id = self.quick_signup()
        saved = self.c.post('/api/profile/update', headers=self.token(tsap_id), json={
            'tsap_id': tsap_id,
            'height': "5'4\"",
            'marital_status': 'Never Married',
            'about_myself': 'I teach mathematics at a government school and read a lot.',
            'expectations': 'Someone settled, kind, and happy to stay near family.',
            'family_type': 'Nuclear',
        })
        self.assertEqual(saved.status_code, 200, saved.text)
        user = next(x for x in main.DB_USERS if x['tsap_id'] == tsap_id)
        self.assertEqual(user['height'], "5'4\"")
        self.assertEqual(user['family_type'], 'Nuclear')

        submitted = self.c.post('/api/profile/%s/submit-for-review' % tsap_id, headers=self.token(tsap_id))
        self.assertEqual(submitted.status_code, 200, submitted.text)
        body = submitted.json()
        state = (body.get('review') or {}).get('state') or body.get('review_state')
        self.assertEqual(state, 'submitted', body)
        self.assertEqual(str(user.get('review_state') or ''), 'submitted')

    def test_the_save_requires_the_member_session(self):
        tsap_id = self.quick_signup()
        r = self.c.post('/api/profile/update', json={'tsap_id': tsap_id, 'height': "5'4\""})
        self.assertIn(r.status_code, (401, 403), r.text)


if __name__ == '__main__':
    unittest.main()

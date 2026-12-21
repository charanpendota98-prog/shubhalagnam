"""The profile change trail: what changed, who changed it, and what it may say.

Two things are being protected here. A member whose record is disputed needs a
history that says what changed and when. And a history is a copy of member data
that survives deletion and revocation, so it may quote a value only when that value
is a closed set the server itself validates - never a phone number, an email or a
free-text field.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce', TSAP_AUTH_SECRET='profile-history-isolated-secret', WA_MODE='off')
from test_storage import isolate_test_stores
isolate_test_stores('profile-history')
real_connect = socket.socket.connect
def connect(self, address):
    if isinstance(address, tuple) and address[0] not in ('127.0.0.1', 'localhost', '::1'):
        raise OSError('External network blocked during isolated test')
    return real_connect(self, address)
socket.socket.connect = connect
import json, unittest
import main
import hardening
import profile_history as PH
from testutil_client import TestClient
from testutil_photos import TEST_PROFILE_PHOTO


class ProfileHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(main.app, raise_server_exceptions=False)
        cls.n = 0

    def signup(self, phone_suffix='0001'):
        type(self).n += 1
        payload = {
            'gender': 'Bride', 'height': '5ft3', 'marital_status': 'Pelli Kaledu', 'caste': 'Reddy',
            'district': 'Nalgonda', 'state': 'TS', 'full_name': 'Synthetic History ' + chr(64 + self.n),
            'phone': '900005' + phone_suffix, 'job': 'Teacher', 'education': 'BEd', 'salary': '40k',
            'password': 'SyntheticSignup123!', 'dob': '1999-06-15', 'religion': 'Hindu',
            'consent_confirmed': 'true', 'photo_consent_confirmed': 'true', 'registrant': 'self',
            # The register route requires an address now, so a synthetic signup carries one.
            'email': 'synthetic.history.' + phone_suffix + '@example.invalid',
        }
        r = self.c.post('/api/register', data=payload, files={'photo_file': ('profile.jpg', TEST_PROFILE_PHOTO, 'image/jpeg')})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()['tsap_id']

    def token(self, tsap_id):
        import hardening as H
        return {'X-Tsap-Token': H.sign_token(tsap_id)}

    def test_registration_leaves_a_baseline_without_quoting_contact(self):
        tsap_id = self.signup('0101')
        rows = PH.read(tsap_id)
        self.assertTrue(rows, 'no baseline rows')
        fields = {row['field']: row for row in rows}
        self.assertIn('gender', fields)
        self.assertEqual(fields['gender']['to'], 'Bride')
        self.assertEqual(fields['gender']['event'], 'registration')
        self.assertIn('phone', fields)
        self.assertTrue(fields['phone']['changed'])
        self.assertNotIn('to', fields['phone'])
        self.assertNotIn('from', fields['phone'])
        blob = json.dumps(rows)
        self.assertNotIn('9000050101', blob)

    def test_member_edit_is_recorded_with_before_and_after(self):
        tsap_id = self.signup('0102')
        r = self.c.post('/api/profile/update', headers=self.token(tsap_id),
                        json={'tsap_id': tsap_id, 'district': 'Karimnagar', 'marital_status': 'Divorced'})
        self.assertEqual(r.status_code, 200, r.text)
        rows = [row for row in PH.read(tsap_id) if row['event'] == 'update']
        by_field = {row['field']: row for row in rows}
        self.assertEqual(by_field['district']['from'], 'Nalgonda')
        self.assertEqual(by_field['district']['to'], 'Karimnagar')
        self.assertEqual(by_field['marital_status']['to'], 'Divorced')
        self.assertEqual(by_field['district']['source'], 'member')
        self.assertEqual(by_field['district']['actor'], tsap_id)

    def test_free_text_values_are_never_quoted(self):
        tsap_id = self.signup('0103')
        about = 'I teach mathematics at a government school in Nalgonda'
        r = self.c.post('/api/profile/update', headers=self.token(tsap_id),
                        json={'tsap_id': tsap_id, 'about_myself': about})
        self.assertEqual(r.status_code, 200, r.text)
        rows = [row for row in PH.read(tsap_id) if row['event'] == 'update']
        about_rows = [row for row in rows if row['field'] == 'about_myself']
        self.assertTrue(about_rows, 'about_myself change was not recorded')
        self.assertTrue(about_rows[0]['changed'])
        self.assertNotIn('to', about_rows[0])
        self.assertNotIn('mathematics', json.dumps(PH.read(tsap_id)))

    def test_no_row_for_an_unchanged_field(self):
        tsap_id = self.signup('0104')
        before = len(PH.read(tsap_id))
        r = self.c.post('/api/profile/update', headers=self.token(tsap_id),
                        json={'tsap_id': tsap_id, 'district': 'Nalgonda'})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(len(PH.read(tsap_id)), before)

    def test_the_trail_is_in_the_backup_inventory(self):
        # A history a restore erases is a history that fails at the one moment it is
        # needed: after a bad restore. The backup already bundles every *.jsonl in the
        # state root, so this pins that the trail lands there rather than beside it.
        self.signup('0106')
        import backup39
        inventory = [os.path.basename(path) for path in backup39.state_files()]
        self.assertIn(os.path.basename(PH.log_path()), inventory)

    def test_admin_endpoint_is_staff_only_and_reads_the_trail(self):
        tsap_id = self.signup('0105')
        r = self.c.get('/api/admin/profile-history/' + tsap_id)
        self.assertIn(r.status_code, (401, 403), r.text)
        r = self.c.get('/api/admin/profile-history/' + tsap_id, headers={'X-Admin-Key': hardening.ADMIN_KEY})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body['tsap_id'], tsap_id)
        self.assertGreater(body['count'], 0)


if __name__ == '__main__':
    unittest.main()

"""Staff correcting a field a member cannot change themselves.

Gender decides who is shown to whom on a matrimony site, so members do not edit it
themselves and an admin does, with a trail row naming the actor. Partner
preferences are generated from gender, so they are regenerated - except where the
member set them, because those numbers are the member's own.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce', TSAP_AUTH_SECRET='admin-correction-isolated-secret', WA_MODE='off')
from test_storage import isolate_test_stores
isolate_test_stores('admin-correction')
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


class AdminGenderCorrection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(main.app, raise_server_exceptions=False)
        cls.n = 0

    def signup(self, gender='Bride'):
        type(self).n += 1
        n = self.n
        payload = {
            'gender': gender, 'height': '5ft3', 'marital_status': 'Pelli Kaledu', 'caste': 'Reddy',
            'district': 'Nalgonda', 'state': 'TS', 'full_name': 'Synthetic Correction ' + chr(64 + n),
            'phone': '900006%04d' % n, 'job': 'Teacher', 'education': 'BEd', 'salary': '40k',
            'password': 'SyntheticSignup123!', 'dob': '1999-06-15', 'religion': 'Hindu',
            'consent_confirmed': 'true', 'photo_consent_confirmed': 'true', 'registrant': 'self',
        }
        r = self.c.post('/api/register', data=payload, files={'photo_file': ('profile.jpg', TEST_PROFILE_PHOTO, 'image/jpeg')})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()['tsap_id']

    def record(self, tsap_id):
        return next(x for x in main.DB_USERS if x['tsap_id'] == tsap_id)

    def correct(self, tsap_id, value, headers=ADMIN, field='gender'):
        return self.c.post('/api/admin/profile/%s/correction' % tsap_id, headers=headers,
                           json={'field': field, 'value': value})

    def test_staff_only(self):
        tsap_id = self.signup()
        r = self.c.post('/api/admin/profile/%s/correction' % tsap_id, json={'field': 'gender', 'value': 'Groom'})
        self.assertIn(r.status_code, (401, 403), r.text)
        self.assertEqual(self.record(tsap_id)['gender'], 'Bride')

    def test_correction_changes_the_record_and_writes_an_admin_row(self):
        tsap_id = self.signup()
        r = self.correct(tsap_id, 'Groom')
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body['changed'])
        self.assertEqual(body['from'], 'Bride')
        self.assertEqual(body['to'], 'Groom')
        self.assertEqual(self.record(tsap_id)['gender'], 'Groom')
        rows = [row for row in PH.read(tsap_id) if row['event'] == 'admin_correction']
        gender_row = next(row for row in rows if row['field'] == 'gender')
        self.assertEqual(gender_row['source'], 'admin')
        self.assertEqual(gender_row['from'], 'Bride')
        self.assertEqual(gender_row['to'], 'Groom')
        self.assertTrue(gender_row['actor'].startswith('control:'), gender_row['actor'])

    def test_generated_preferences_follow_the_new_gender(self):
        tsap_id = self.signup()
        user = self.record(tsap_id)
        self.assertFalse(str((user.get('partner_preferences') or {}).get('saved_at') or ''))
        r = self.correct(tsap_id, 'Groom')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['preferences'], 'regenerated')
        prefs = self.record(tsap_id)['partner_preferences']
        age = int(self.record(tsap_id)['age'])
        self.assertEqual(prefs['age_min'], max(18, age - 6))
        self.assertEqual(prefs['age_max'], max(21, age - 1))

    def test_member_set_preferences_are_left_alone(self):
        tsap_id = self.signup()
        user = self.record(tsap_id)
        user['partner_preferences'] = dict(user.get('partner_preferences') or {},
                                           age_min=28, age_max=36, saved_at='2026-12-10T16:26:58')
        r = self.correct(tsap_id, 'Groom')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['preferences'], 'kept_member_choice')
        prefs = self.record(tsap_id)['partner_preferences']
        self.assertEqual((prefs['age_min'], prefs['age_max']), (28, 36))

    def test_same_value_is_not_a_change(self):
        tsap_id = self.signup()
        before = len(PH.read(tsap_id))
        r = self.correct(tsap_id, 'Bride')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()['changed'])
        self.assertEqual(len(PH.read(tsap_id)), before)

    def test_other_fields_are_refused(self):
        tsap_id = self.signup()
        r = self.correct(tsap_id, 'Kapu', field='caste')
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()['detail']['reason'], 'FIELD_NOT_CORRECTABLE')

    def test_invalid_value_is_refused(self):
        tsap_id = self.signup()
        r = self.correct(tsap_id, 'maybe')
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(self.record(tsap_id)['gender'], 'Bride')

    def test_unknown_member_is_404(self):
        r = self.correct('MV9999', 'Groom')
        self.assertEqual(r.status_code, 404, r.text)


if __name__ == '__main__':
    unittest.main()

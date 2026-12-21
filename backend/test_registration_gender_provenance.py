"""A record must be able to explain how its gender was arrived at.

The register form asks who is filling it in. A son, daughter, brother or sister
answer implies the profile's gender and hides the Bride/Groom control, so the
stored value can be a fact the member never picked. That answer used to be thrown
away, which is why eight bride records carrying men's names could not be explained
afterwards. These tests pin the answer and its provenance on the record, including
the case where the answer and the submitted gender disagree - the signature of a
stale derived value surviving into a member's own choice.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce', TSAP_AUTH_SECRET='registration-gender-isolated-secret', WA_MODE='off')
from test_storage import isolate_test_stores
isolate_test_stores('registration-gender')
real_connect = socket.socket.connect
def connect(self, address):
    if isinstance(address, tuple) and address[0] not in ('127.0.0.1', 'localhost', '::1'):
        raise OSError('External network blocked during isolated test')
    return real_connect(self, address)
socket.socket.connect = connect
import unittest
import main
from testutil_client import TestClient
from testutil_photos import TEST_PROFILE_PHOTO


class RegistrationGenderProvenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(main.app, raise_server_exceptions=False)
        cls.n = 0

    def signup(self, gender, registrant=None):
        type(self).n += 1
        n = self.n
        payload = {
            'gender': gender, 'height': '5ft3', 'marital_status': 'Pelli Kaledu', 'caste': 'Reddy',
            'district': 'Nalgonda', 'state': 'TS', 'full_name': 'Synthetic Provenance ' + chr(65 + n),
            'phone': f'900004{n:04d}', 'job': 'Teacher', 'education': 'BEd', 'salary': '40k',
            'password': 'SyntheticSignup123!', 'dob': '1999-06-15', 'religion': 'Hindu',
            # The register route requires an address now, so this synthetic signup carries one.
            'email': f'synthetic.provenance.{n:04d}@example.invalid',
            'consent_confirmed': 'true', 'photo_consent_confirmed': 'true',
        }
        if registrant is not None:
            payload['registrant'] = registrant
        return self.c.post('/api/register', data=payload, files={'photo_file': ('profile.jpg', TEST_PROFILE_PHOTO, 'image/jpeg')})

    def record(self, tsap_id):
        return next(x for x in main.DB_USERS if x['tsap_id'] == tsap_id)

    def test_relationship_answer_is_stored_and_marked_derived(self):
        r = self.signup('Bride', 'daughter')
        self.assertEqual(r.status_code, 200, r.text)
        u = self.record(r.json()['tsap_id'])
        self.assertEqual(u['registrant'], 'daughter')
        self.assertEqual(u['gender_source'], 'derived')
        self.assertEqual(u['gender'], 'Bride')

    def test_self_answer_is_marked_chosen(self):
        r = self.signup('Bride', 'self')
        self.assertEqual(r.status_code, 200, r.text)
        u = self.record(r.json()['tsap_id'])
        self.assertEqual(u['registrant'], 'self')
        self.assertEqual(u['gender_source'], 'chosen')

    def test_disagreeing_answer_is_marked_mismatch(self):
        # "My son" implies a groom; a bride arriving with it is the stale-value leak.
        r = self.signup('Bride', 'son')
        self.assertEqual(r.status_code, 200, r.text)
        u = self.record(r.json()['tsap_id'])
        self.assertEqual(u['registrant'], 'son')
        self.assertEqual(u['gender_source'], 'mismatch')

    def test_missing_answer_is_marked_unknown_not_guessed(self):
        r = self.signup('Groom')
        self.assertEqual(r.status_code, 200, r.text)
        u = self.record(r.json()['tsap_id'])
        self.assertEqual(u.get('registrant', ''), '')
        self.assertEqual(u['gender_source'], 'unknown')

    def test_unknown_relationship_is_refused(self):
        before = len(main.DB_USERS)
        r = self.signup('Bride', 'cousin')
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(len(main.DB_USERS), before)


if __name__ == '__main__':
    unittest.main()

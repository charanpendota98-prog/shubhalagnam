#!/usr/bin/env python3
"""Every marital answer the form offers stores the answer the member gave.

The register route normalises the marital answer with substring checks, and the checks
ran in the wrong order: "Awaiting Divorce" contains "divorc", so a member who said they
are awaiting a divorce was stored as Divorced. "Separated" contains "separat", so a
separated member was stored as Awaiting Divorce. Neither produced a blank, which is why
nobody noticed.

This pins all six values the form offers, plus the Telugu wording, to what each must
store. The point is the table: a branch added later has to answer to it, so a new
substring cannot silently capture a value that belongs to a different answer.

Run with ``python test_marital_status_mapping.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-marital-mapping"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("marital-mapping")

import main as M  # noqa: E402
from testutil_client import TestClient  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)

# What the form's own options send, and what each must store.
# MARITAL_STATUS_FILTER_OPTIONS in frontend/src/lib/telugu-data.ts is the source.
CASES = [
    ("Pelli Kaledu", "Bride", "Pelli Kaledu"),
    ("Divorced", "Bride", "Divorced"),
    ("Widow", "Bride", "Widow"),
    ("Widower", "Groom", "Widower"),
    ("Awaiting Divorce", "Bride", "Awaiting Divorce"),
    ("Separated", "Bride", "Separated"),
    # Telugu wording, as the same control can send it.
    ("విడాకుల కోసం ఎదురుచూస్తున్నారు", "Bride", "Awaiting Divorce"),
    ("విడిగా ఉంటున్నారు", "Bride", "Separated"),
    ("విడాకులు తీసుకున్నవారు", "Bride", "Divorced"),
]


class MaritalStatusMapping(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n = 0

    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users

    def signup(self, marital, gender):
        type(self).n += 1
        n = self.n
        payload = {
            "gender": gender, "height": "5ft3", "marital_status": marital,
            "caste": "Reddy", "district": "Nalgonda", "state": "TS",
            "full_name": "Synthetic Marital %s" % chr(64 + n),
            "phone": "900006%04d" % n, "job": "Teacher", "education": "BEd", "salary": "40k",
            "password": "SyntheticSignup123!", "dob": "1999-06-15", "religion": "Hindu",
            "consent_confirmed": "true", "photo_consent_confirmed": "true", "registrant": "self",
        }
        r = client.post("/api/register", data=payload,
                        files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
        self.assertEqual(r.status_code, 200, r.text)
        return next(u for u in M.DB_USERS if u["tsap_id"] == r.json()["tsap_id"])

    def test_every_offered_answer_stores_itself(self):
        for sent, gender, expected in CASES:
            with self.subTest(sent=sent):
                record = self.signup(sent, gender)
                self.assertEqual(record.get("marital_status"), expected,
                                 "%r stored as %r" % (sent, record.get("marital_status")))

    def test_an_unrecognised_answer_is_refused_rather_than_stored_blank(self):
        # The route normalises with required=False, so an answer outside the list must
        # not slip through as a silent blank on a field every matrimony site needs.
        type(self).n += 1
        n = self.n
        payload = {
            "gender": "Bride", "height": "5ft3", "marital_status": "Complicated",
            "caste": "Reddy", "district": "Nalgonda", "state": "TS",
            "full_name": "Synthetic Marital Z", "phone": "9000069999",
            "job": "Teacher", "education": "BEd", "salary": "40k",
            "password": "SyntheticSignup123!", "dob": "1999-06-15", "religion": "Hindu",
            "consent_confirmed": "true", "photo_consent_confirmed": "true", "registrant": "self",
        }
        before = len(M.DB_USERS)
        r = client.post("/api/register", data=payload,
                        files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
        if r.status_code == 200:
            record = next(u for u in M.DB_USERS if u["tsap_id"] == r.json()["tsap_id"])
            self.assertNotEqual(record.get("marital_status"), "", "a blank on this field is the failure being guarded")
        else:
            self.assertEqual(len(M.DB_USERS), before)


if __name__ == "__main__":
    unittest.main()

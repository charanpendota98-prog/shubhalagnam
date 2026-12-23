#!/usr/bin/env python3
"""A registration with no gender cannot be created.

Eight records in the queue said Bride while the name and the photograph were a man's.
Every one of them predates the form fix of 2026-12-21, when the register form could
submit a gender nobody had chosen: a derived value left behind by a relationship
answer that the member then corrected.

The form is fixed. This pins the boundary the form posts to, so the same class cannot
come back through a stale client, an older cached page or a direct call: a request
that carries no gender, an empty one, or whitespace is refused and creates nothing.
The other direction is pinned too, because a refusal test that passes for the wrong
reason proves nothing: the same request with a real answer must still register, and
the lowercase answer the form can send must be accepted.

Run with ``python test_register_refuses_missing_gender.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-register-gender-required"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("register-gender-required")

import main as M  # noqa: E402
from testutil_client import TestClient  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)


class RegisterRefusesMissingGender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n = 0

    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users

    def payload(self):
        type(self).n += 1
        n = self.n
        return {
            "height": "5ft3", "marital_status": "Pelli Kaledu",
            "caste": "Reddy", "district": "Nalgonda", "state": "TS",
            "full_name": "Synthetic No Gender %s" % chr(64 + n),
            "phone": "900008%04d" % n, "job": "Teacher", "education": "BEd", "salary": "40k",
            "password": "SyntheticSignup123!", "dob": "1999-06-15", "religion": "Hindu",
            "consent_confirmed": "true", "photo_consent_confirmed": "true", "registrant": "self",
        }

    def post(self, payload):
        return client.post("/api/register", data=payload,
                           files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})

    def assert_nothing_created(self, before):
        self.assertEqual(len(M.DB_USERS), before, "a refused registration must create no record")

    # -- refusals ---------------------------------------------------------
    def test_a_registration_with_no_gender_field_is_refused(self):
        before = len(M.DB_USERS)
        r = self.post(self.payload())
        self.assertEqual(r.status_code, 400, r.text)
        self.assertIn("gender", str(r.json().get("detail") or "").lower())
        self.assert_nothing_created(before)

    def test_an_empty_gender_is_refused(self):
        before = len(M.DB_USERS)
        r = self.post({**self.payload(), "gender": ""})
        self.assertEqual(r.status_code, 400, r.text)
        self.assert_nothing_created(before)

    def test_a_whitespace_gender_is_refused(self):
        before = len(M.DB_USERS)
        r = self.post({**self.payload(), "gender": "   "})
        self.assertEqual(r.status_code, 400, r.text)
        self.assert_nothing_created(before)

    # -- the other direction ----------------------------------------------
    def test_a_real_answer_still_registers(self):
        r = self.post({**self.payload(), "gender": "Bride"})
        self.assertEqual(r.status_code, 200, r.text)
        record = next(u for u in M.DB_USERS if u["tsap_id"] == r.json()["tsap_id"])
        self.assertEqual(record.get("gender"), "Bride")

    def test_the_lowercase_answer_the_form_sends_is_accepted(self):
        r = self.post({**self.payload(), "gender": "groom"})
        self.assertEqual(r.status_code, 200, r.text)
        record = next(u for u in M.DB_USERS if u["tsap_id"] == r.json()["tsap_id"])
        self.assertEqual(record.get("gender"), "Groom")


if __name__ == "__main__":
    unittest.main()

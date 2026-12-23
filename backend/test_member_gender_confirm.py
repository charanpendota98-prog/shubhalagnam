#!/usr/bin/env python3
"""The member's own answer settles a held gender row, and only their own row.

A registration form fault could store a gender the member never chose. The remedy is
not a data edit: staff hold the row, the member answers, and the record says who said
what. This pins the three outcomes and the boundary around them.

NOT EXECUTED in the sandbox where it was written: the pinned requirements could not be
installed there (Pillow==13.0.0 is not in that index). It is written to run in CI.

Run with ``python test_member_gender_confirm.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-member-gender-confirm"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("member-gender-confirm")

import hardening  # noqa: E402
import main as M  # noqa: E402
from testutil_client import TestClient  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


class MemberGenderConfirm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n = 0

    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users

    def signup(self, gender="Bride", registrant="self"):
        type(self).n += 1
        n = self.n
        payload = {
            "gender": gender, "height": "5ft3", "marital_status": "Pelli Kaledu",
            "caste": "Reddy", "district": "Nalgonda", "state": "TS",
            "full_name": "Synthetic Confirm %s" % chr(64 + n),
            "phone": "900005%04d" % n, "job": "Teacher", "education": "BEd", "salary": "40k",
            "password": "SyntheticSignup123!", "dob": "1999-06-15", "religion": "Hindu",
            "consent_confirmed": "true", "photo_consent_confirmed": "true", "registrant": registrant,
        }
        r = client.post("/api/register", data=payload,
                        files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["tsap_id"], r.json().get("auth_token") or r.json().get("token") or ""

    def record(self, tsap_id):
        return next(u for u in M.DB_USERS if u["tsap_id"] == tsap_id)

    def hold(self, tsap_id):
        r = client.post("/api/admin/profile/%s/gender-hold" % tsap_id,
                        json={"reason": "name and photo are a man's; record says Bride"}, headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        return r

    # -- what the member's own screen reads --------------------------------
    def test_a_held_row_tells_the_member_an_answer_is_needed(self):
        tsap_id, token = self.signup(gender="Bride", registrant="son")
        self.hold(tsap_id)
        r = client.get("/api/profile/%s" % tsap_id, headers={"X-Tsap-Token": token})
        self.assertEqual(r.status_code, 200, r.text)
        review = r.json().get("gender_review") or {}
        self.assertTrue(review.get("needs_answer"), r.text)
        self.assertEqual(review.get("state"), "held")
        # The staff note is not the member's to read.
        self.assertNotIn("reason", review, r.text)

    def test_an_unheld_row_does_not_ask(self):
        tsap_id, token = self.signup(gender="Groom", registrant="son")
        r = client.get("/api/profile/%s" % tsap_id, headers={"X-Tsap-Token": token})
        review = r.json().get("gender_review") or {}
        self.assertFalse(review.get("needs_answer"), r.text)

    # -- the member's answer ----------------------------------------------
    def test_answering_with_the_stored_value_clears_the_hold(self):
        tsap_id, token = self.signup(gender="Bride", registrant="son")
        self.hold(tsap_id)
        r = client.post("/api/profile/gender-confirm", json={"tsap_id": tsap_id, "gender": "Bride"},
                        headers={"X-Tsap-Token": token})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.record(tsap_id).get("gender"), "Bride", "confirming must not rewrite the value")
        after = client.get("/api/profile/%s" % tsap_id, headers={"X-Tsap-Token": token}).json()
        self.assertFalse((after.get("gender_review") or {}).get("needs_answer"), after)

    def test_answering_with_a_different_value_is_recorded_and_leaves_the_row_blocked(self):
        tsap_id, token = self.signup(gender="Bride", registrant="son")
        self.hold(tsap_id)
        r = client.post("/api/profile/gender-confirm", json={"tsap_id": tsap_id, "gender": "Groom"},
                        headers={"X-Tsap-Token": token})
        self.assertEqual(r.status_code, 200, r.text)
        record = self.record(tsap_id)
        self.assertEqual(record.get("gender"), "Bride", "the member's confirmation does not write the gender")
        self.assertEqual((record.get("gender_review") or {}).get("confirmed_gender"), "Groom")
        after = client.get("/api/profile/%s" % tsap_id, headers={"X-Tsap-Token": token}).json()
        self.assertTrue((after.get("gender_review") or {}).get("needs_answer"), after)

    # -- the boundary ------------------------------------------------------
    def test_one_member_cannot_answer_for_another(self):
        mine, _ = self.signup(gender="Bride", registrant="son")
        other, other_token = self.signup(gender="Bride", registrant="son")
        r = client.post("/api/profile/gender-confirm", json={"tsap_id": mine, "gender": "Bride"},
                        headers={"X-Tsap-Token": other_token})
        self.assertIn(r.status_code, (401, 403), r.text)


if __name__ == "__main__":
    unittest.main()

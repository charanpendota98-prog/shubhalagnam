#!/usr/bin/env python3
"""The photo review card carries the facts that would make the decision wrong.

Nineteen registrations sat in the photo queue. Eight of them said Bride while the
name and the photograph were a man's. The queue row carried a first name, an id and
some image statistics, and nothing else, so a reviewer looked at a face, decided the
face was fine, and approved a record whose gender they had never been shown. The
screen let a wrong field through without showing it.

These tests pin the row, not the screen: the queue must hand the reviewer the
gender, the age, the district, and whether the row is already waiting for the
member to confirm the gender. They also pin the other direction - a row that is
consistent must not carry a hold - because a warning on every row is the same as
no warning at all.

Run with ``python test_admin_photo_queue_shows_profile_facts.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-photo-queue-facts"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("admin-photo-queue-facts")

import hardening  # noqa: E402
import main as M  # noqa: E402
from testutil_client import TestClient  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


class AdminPhotoQueueShowsProfileFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n = 0

    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users

    def signup(self, gender="Bride", registrant="self", **extra):
        type(self).n += 1
        n = self.n
        payload = {
            "gender": gender, "height": "5ft3", "marital_status": "Pelli Kaledu",
            "caste": "Reddy", "district": "Nalgonda", "state": "TS",
            "full_name": "Synthetic Queue %s" % chr(64 + n),
            "phone": "900009%04d" % n, "job": "Teacher", "education": "BEd", "salary": "40k",
            "password": "SyntheticSignup123!", "dob": "1999-06-15", "religion": "Hindu",
            "consent_confirmed": "true", "photo_consent_confirmed": "true",
        }
        if registrant:
            payload["registrant"] = registrant
        payload.update(extra)
        r = client.post("/api/register", data=payload,
                        files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["tsap_id"]

    def row(self, tsap_id):
        r = client.get("/api/admin/photos/pending", headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        rows = r.json().get("queue") or []
        match = [x for x in rows if x.get("tsap_id") == tsap_id]
        self.assertTrue(match, "the pending photo must be in the queue: %r" % (rows,))
        return match[0]

    # -- the facts the reviewer must see ---------------------------------
    def test_a_photo_row_carries_gender_age_and_district(self):
        tsap_id = self.signup(gender="Bride", registrant="self")
        row = self.row(tsap_id)
        self.assertEqual(row.get("gender"), "Bride", row)
        self.assertEqual(str(row.get("district") or ""), "Nalgonda", row)
        self.assertTrue(str(row.get("age") or "").strip(), "the row must carry an age: %r" % (row,))

    def test_the_gender_a_reviewer_sees_is_the_stored_one(self):
        # Not a re-derivation from the name or the photo: the row must repeat the
        # stored value, because that is the value an approval publishes.
        tsap_id = self.signup(gender="Groom", registrant="self")
        record = next(u for u in M.DB_USERS if u["tsap_id"] == tsap_id)
        self.assertEqual(self.row(tsap_id).get("gender"), record.get("gender"))

    # -- the hold, in both directions -------------------------------------
    def test_a_row_whose_gender_was_never_chosen_says_so(self):
        # "My son" implies a groom; a bride arriving with that answer is the stale
        # derived value surviving into a member's own choice.
        tsap_id = self.signup(gender="Bride", registrant="son")
        row = self.row(tsap_id)
        self.assertEqual(row.get("gender_review"), "mismatch", row)

    def test_a_consistent_row_carries_no_hold(self):
        tsap_id = self.signup(gender="Groom", registrant="son")
        self.assertEqual(self.row(tsap_id).get("gender_review"), "")


if __name__ == "__main__":
    unittest.main()

"""The console can settle a gender-held row, and only through its own door.

A held row had no way out: /api/profile/gender-confirm is for the member and has no UI,
and /api/admin/profile/{id}/gender-confirmation is guarded by the admin key, which a
control session does not satisfy. So eight real rows waited for a hand-made API call.

This proves the console door exists, is guarded by a control session and CSRF like every
other console write, records the same trail the admin route records, and settles the row
so approve becomes available. It also proves the admin door still works and still refuses
a caller with no credential.
"""
import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "control-gender-test-secret")
import control_auth  # noqa: E402

OWNER_USERNAME = "owner"
OWNER_PASSWORD = "Owner@Gender2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("control-gender-confirmation")

import hardening  # noqa: E402
import main  # noqa: E402
from testutil_client import TestClient  # noqa: E402

ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


class ControlGenderConfirmation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(main.app, raise_server_exceptions=False)
        cls.n = 0

    def held_profile(self):
        type(self).n += 1
        tsap = "MVGEN%04d" % self.n
        main.DB_USERS.append({
            "tsap_id": tsap, "full_name": "Held Row %d" % self.n, "phone": "90001%05d" % self.n,
            "gender": "Bride", "gender_source": "mismatch", "caste": "Reddy",
            "district": "Hyderabad", "state": "TS", "status": "pending",
            "created_at": "2026-12-20T10:00:00",
        })
        self.assertTrue(main._gender_review_block(main._find_user(tsap)), "fixture must start blocked")
        return tsap

    def csrf(self):
        r = self.c.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
        self.assertEqual(r.status_code, 200, r.text)
        me = self.c.get("/api/control/me").json()
        return me.get("csrf") or ""

    def test_the_console_door_settles_a_held_row(self):
        tsap = self.held_profile()
        csrf = self.csrf()
        r = self.c.post("/api/control/profile/%s/gender-confirmation" % tsap,
                        headers={"X-Control-CSRF": csrf},
                        json={"gender": "Bride", "channel": "phone", "said_on": "2026-12-22", "note": "called the member"})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["channel"], "phone")
        self.assertEqual(body["said_on"], "2026-12-22")
        self.assertEqual(body["blocked"], "", "recording the member's answer must settle the row")
        self.assertTrue(body["actor"].startswith("control:"), body["actor"])
        user = main._find_user(tsap)
        self.assertEqual(main._gender_review_block(user), "")
        review = main._gender_review(user)
        self.assertEqual(review.get("state"), "staff_recorded")
        self.assertEqual(review.get("channel"), "phone")

    def test_the_console_door_needs_a_control_session(self):
        tsap = self.held_profile()
        r = self.c.post("/api/control/profile/%s/gender-confirmation" % tsap,
                        json={"gender": "Bride", "channel": "phone", "said_on": "2026-12-22"})
        self.assertIn(r.status_code, (401, 403), r.text)
        self.assertTrue(main._gender_review_block(main._find_user(tsap)), "a refused call must change nothing")

    def test_the_console_door_needs_csrf(self):
        tsap = self.held_profile()
        self.csrf()
        r = self.c.post("/api/control/profile/%s/gender-confirmation" % tsap,
                        json={"gender": "Bride", "channel": "phone", "said_on": "2026-12-22"})
        self.assertEqual(r.status_code, 403, r.text)
        self.assertTrue(main._gender_review_block(main._find_user(tsap)))

    def test_the_console_door_refuses_a_missing_channel_or_date(self):
        tsap = self.held_profile()
        csrf = self.csrf()
        no_channel = self.c.post("/api/control/profile/%s/gender-confirmation" % tsap,
                                 headers={"X-Control-CSRF": csrf}, json={"gender": "Bride", "said_on": "2026-12-22"})
        self.assertEqual(no_channel.status_code, 400, no_channel.text)
        no_date = self.c.post("/api/control/profile/%s/gender-confirmation" % tsap,
                              headers={"X-Control-CSRF": csrf}, json={"gender": "Bride", "channel": "phone"})
        self.assertEqual(no_date.status_code, 400, no_date.text)
        self.assertTrue(main._gender_review_block(main._find_user(tsap)))

    def test_the_admin_door_still_works_and_still_needs_its_key(self):
        tsap = self.held_profile()
        r = self.c.post("/api/admin/profile/%s/gender-confirmation" % tsap, headers=ADMIN,
                        json={"gender": "Bride", "channel": "in_person", "said_on": "2026-12-22"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["blocked"], "")
        other = self.held_profile()
        denied = self.c.post("/api/admin/profile/%s/gender-confirmation" % other,
                             json={"gender": "Bride", "channel": "phone", "said_on": "2026-12-22"})
        self.assertIn(denied.status_code, (401, 403), denied.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)

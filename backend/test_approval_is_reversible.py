"""Approval is reversible, and the undo leaves the console and the site agreeing.

The console could approve a member but not take the approval back: the endpoint accepted
the "pending" action, and no screen sent it. That made the approve button a one-way door
on a real person, which is why nobody cleared the review backlog.

This proves the round trip on a synthetic record created here, not on a live member:

  pending -> approve -> pending

and after each step checks the four things that decide whether the undo is honest:
the record's status, the approval flag, the console's approved count, and the public
predicate the site lists with. The undo has to clear the flag as well as the status;
clearing only the status is what would make the console count a member the site hides.

It also checks that the undo stays with the owner, because it reverses a publication
decision, while approve and reject remain open to moderation staff.
"""
from __future__ import annotations

import os
import socket
import sys
import unittest
from unittest.mock import patch

os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  TSAP_AUTH_SECRET="approval-reversible-secret", WA_MODE="off")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("approval-reversible")

_real_connect = socket.socket.connect


def _connect(self, address):
    if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "localhost", "::1"):
        raise OSError("External network blocked during isolated test")
    return _real_connect(self, address)


socket.socket.connect = _connect

import control_auth  # noqa: E402

OWNER_USERNAME = "owner"
OWNER_PASSWORD = "Owner@Reversible2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)

import main  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from testutil_client import TestClient  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402


class ApprovalIsReversible(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(main.app, raise_server_exceptions=False)
        r = cls.client.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
        assert r.status_code == 200, r.text
        cls.me = cls.client.get("/api/control/me").json()
        cls.n = 0

    def signup(self) -> str:
        type(self).n += 1
        n = self.n
        payload = {
            "gender": "Groom", "height": "5'6\"", "marital_status": "Pelli Kaledu", "caste": "Reddy",
            "district": "Nalgonda", "state": "TS", "full_name": "Synthetic Reversible " + chr(64 + n),
            "phone": "900008%04d" % n, "job": "Teacher", "education": "BEd", "salary": "40k",
            "password": "SyntheticSignup123!", "dob": "1996-06-15", "religion": "Hindu",
            "consent_confirmed": "true", "photo_consent_confirmed": "true", "registrant": "self",
            "family_type": "Nuclear",
            "about_myself": "Synthetic text for an isolated test only, long enough to satisfy the minimum length check.",
            "expectations": "Synthetic expectations for an isolated test only, written to satisfy the minimum length check.",
        }
        r = self.client.post("/api/register", data=payload,
                             files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["tsap_id"]

    def record(self, tsap_id: str) -> dict:
        return next(x for x in main.DB_USERS if x["tsap_id"] == tsap_id)

    def console_approved_ids(self) -> set:
        body = self.client.get("/api/control/directory?status=approved&limit=100").json()
        return {row["tsap_id"] for row in body["profiles"]}

    def console_pending_ids(self) -> set:
        body = self.client.get("/api/control/directory?status=pending&limit=100").json()
        return {row["tsap_id"] for row in body["profiles"]}

    def analytics_approved(self) -> int:
        return int(self.client.get("/api/control/analytics").json()["totals"]["approved"])

    def act(self, tsap_id: str, action: str) -> dict:
        r = self.client.post(f"/api/control/profile/{tsap_id}/action",
                             json={"action": action},
                             headers={"X-Control-CSRF": self.me["csrf"]})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_pending_approve_pending_round_trip(self):
        tsap_id = self.signup()
        user = self.record(tsap_id)
        self.assertEqual(user["status"], "pending")
        self.assertFalse(main._is_approved_profile(user))
        self.assertNotIn(tsap_id, self.console_approved_ids())
        self.assertIn(tsap_id, self.console_pending_ids())
        before = self.analytics_approved()

        self.act(tsap_id, "approve")
        user = self.record(tsap_id)
        self.assertEqual(user["status"], "approved")
        self.assertTrue(user["is_approved"])
        self.assertTrue(main._is_approved_profile(user), "an approved member is listable on the site")
        self.assertIn(tsap_id, self.console_approved_ids())
        self.assertEqual(self.analytics_approved(), before + 1)

        self.act(tsap_id, "pending")
        user = self.record(tsap_id)
        self.assertEqual(user["status"], "pending", "the undo returns the member to review")
        self.assertFalse(user["is_approved"], "the undo must clear the approval flag too")
        self.assertFalse(main._is_approved_profile(user), "the public site hides the member again")
        self.assertNotIn(tsap_id, self.console_approved_ids(), "the console stops counting the member")
        self.assertIn(tsap_id, self.console_pending_ids(), "the member is back in the review queue")
        self.assertEqual(self.analytics_approved(), before,
                         "the console's approved count returns to where it started")

    def test_the_undo_is_owner_only(self):
        tsap_id = self.signup()
        self.act(tsap_id, "approve")
        with patch.object(main, "_control_write_guard", return_value={"role": "worker", "username": "synthetic-worker"}):
            with self.assertRaises(HTTPException) as caught:
                main.control_profile_action(tsap_id, {"action": "pending"}, None)
        self.assertEqual(caught.exception.status_code, 403)
        self.assertEqual(self.record(tsap_id)["status"], "approved", "a refused undo changes nothing")

    def test_a_second_pending_is_not_a_status_change(self):
        tsap_id = self.signup()
        self.act(tsap_id, "pending")
        user = self.record(tsap_id)
        self.assertEqual(user["status"], "pending")
        self.assertFalse(user["is_approved"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

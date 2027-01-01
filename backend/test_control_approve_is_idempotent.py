#!/usr/bin/env python3
"""A second approve changes nothing, and an approved member is not shown a rejection.

Two defects found by driving the control route the review-queue buttons call:

1. A double approve re-ran the whole approval, re-queued the publish targets and wrote a
   second audit row. A double-click read as two decisions.
2. Approving a member who had been rejected left reject_note and rejected_at on the record,
   and the member's own profile renders reject_note verbatim - so an approved member was
   still being told why they were rejected.

Run with ``python test_control_approve_is_idempotent.py``.
"""

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "control-approve-idempotent-secret")
os.environ["ADMIN_KEY"] = "dev-admin-key-control-approve-idempotent"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# The registration fixture must not depend on the face detector: /api/register runs
# check_photo_face() in a subprocess, and where that cannot run the route answers 503
# FACE_CHECK_UNAVAILABLE before a member exists, so every test here fails on a fixture that
# has nothing to do with this file's subject. Declares itself a test sandbox; the
# declaration fails closed and cannot apply in production. See backend/testutil_sandbox.py.
from testutil_sandbox import sandbox_face_bypass  # noqa: E402

sandbox_face_bypass()

import control_auth  # noqa: E402

OWNER_USERNAME = "owner"
OWNER_PASSWORD = "Owner@Idempotent2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("control-approve-idempotent")

import control_auth as CA  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
H.RL_DISABLED = True

NOTE = "The photo is a group picture. Send one clear photo of yourself alone."


class ControlApproveIsIdempotent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = client.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
        assert r.status_code == 200, r.text
        cls.session = {"X-Control-CSRF": client.get("/api/control/me").json()["csrf"]}

    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users

    def _register(self, phone, name):
        data = {
            "gender": "Bride", "full_name": name, "dob": "1997-03-04", "phone": phone,
            "password": "synthetic-only", "religion": "Hindu", "caste": "Reddy",
            "state": "TS", "district": "Hyderabad", "photo_private": "false",
            "photo_consent_confirmed": "true", "consent_confirmed": "true",
            "height": "5 ft 3 in", "marital_status": "Never Married", "education": "B.Tech",
            "job": "Analyst", "family_type": "Nuclear",
            "about_myself": "Synthetic member created only to prove the control approve path.",
            "expectations": "Synthetic expectations, written only for this proof.",
        }
        r = client.post("/api/register", data=data,
                        files={"photo_file": ("p.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
        self.assertEqual(r.status_code, 200, r.text[:300])
        return r.json()["tsap_id"]

    def _action(self, tsap_id, action, note=""):
        return client.post(f"/api/control/profile/{tsap_id}/action",
                           json={"action": action, "note": note}, headers=self.session)

    def _approve_rows(self, tsap_id):
        return [row for row in CA.audit_recent(200)
                if row.get("action") == "control_profile_approve"
                and str((row.get("meta") or {}).get("tsap_id")) == tsap_id]

    def test_a_second_approve_changes_nothing_and_writes_one_audit_row(self):
        member = self._register("9900022201", "Synthetic Double Approve")
        first = self._action(member, "approve")
        self.assertEqual(first.status_code, 200, first.text)
        self.assertFalse(first.json().get("already_approved"))
        second = self._action(member, "approve")
        self.assertEqual(second.status_code, 200, second.text)
        self.assertTrue(second.json().get("already_approved"), "a second approve must say so")
        self.assertEqual(second.json().get("count"), 0)
        self.assertEqual(len(self._approve_rows(member)), 1, "a second approve must not be audited twice")
        user = next(u for u in M.DB_USERS if u["tsap_id"] == member)
        self.assertTrue(user.get("is_approved"))
        self.assertEqual(user.get("status"), "approved")

    def test_approving_after_a_reject_clears_what_the_member_is_shown(self):
        member = self._register("9900022202", "Synthetic Reject Then Approve")
        self.assertEqual(self._action(member, "reject", NOTE).status_code, 200)
        user = next(u for u in M.DB_USERS if u["tsap_id"] == member)
        self.assertEqual(user.get("reject_note"), NOTE)
        approved = self._action(member, "approve")
        self.assertEqual(approved.status_code, 200, approved.text)
        user = next(u for u in M.DB_USERS if u["tsap_id"] == member)
        self.assertEqual(user.get("status"), "approved")
        self.assertEqual(user.get("reject_note"), "", "the member must not still be shown the rejection")
        self.assertEqual(user.get("rejected_at"), "")
        # Cleared for the member, kept for staff: the rejection is history, not garbage.
        self.assertEqual(user.get("reject_note_before_approval"), NOTE,
                         "the reason the member was once rejected must survive the approval")
        self.assertTrue(user.get("rejected_at_before_approval"))
        view = client.get(f"/api/profile/{member}", headers={"X-Tsap-Token": H.sign_token(member)})
        self.assertEqual(view.status_code, 200, view.text[:200])
        self.assertIn(view.json().get("status"), (None, "approved"))
        self.assertFalse(view.json().get("reject_note"))
        self.assertNotIn("reject_note_before_approval", view.json(),
                         "staff-side history must not ride along in the member's payload")

    def test_a_reject_still_requires_a_reason(self):
        member = self._register("9900022203", "Synthetic No Reason")
        r = self._action(member, "reject", "")
        self.assertEqual(r.status_code, 400, r.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)

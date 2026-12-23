#!/usr/bin/env python3
"""A staff hide is a hold: the same hidden state as the member's own hide, but not theirs
to lift.

Measured on the merged base before this change, a staff hide through
``POST /api/moderation/resolve/{report_id}`` with ``action=hide`` wrote only
``is_approved=False`` and a ``hidden_reason``. The member kept a live session, their record
still said ``status="approved"`` so their own account page derived "visible", the stored
request rows still serialized their name and note to the other member because the read mask
keys on the deactivated status, and ``/api/user/restore-visibility`` answered 409 "not
hidden, so there is nothing to restore". The automatic two-reporter flag did the same writes.

The fix is one hidden state, whichever path hides the member, plus one distinction: who hid
them.

* the write: ``safety.mark_hidden`` sets ``status="hidden"``, remembers the state a release
  should land on, marks the record inactive, and records who hid them;
* the member's own hide stays self-restorable, because that one was their choice;
* a site-team hold and the report-review flag are a hold: restore refuses them, the account
  page offers a support ticket instead of a button, and only a staff action clears it;
* staff can see holds in the console queue and clear them, because a state only staff can
  clear and staff cannot list is a member stuck.

Run with ``python test_staff_hide_is_member_hide.py``.
"""

import json
import os
import sys
import unittest
from unittest.mock import patch

os.environ["SECRET_KEY"] = "dev-secret-key-staff-hide"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["STAFF_KEY"] = "dev-staff-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("staff-hide-is-member-hide")

import control_auth  # noqa: E402
import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402

client = TestClient(M.app)
STAFF = {"X-Admin-Key": hardening.STAFF_KEY}
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}
NOTE = "Synthetic private request note"
CONTROL_PASSWORD = "Synthetic-control-pass-2026"


def auth(tsap_id):
    return {"Authorization": "Bearer " + sign_token(tsap_id)}


class StaffHideIsMemberHide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        encoded = control_auth.password_hash(CONTROL_PASSWORD)
        os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps(
            {role: {"username": role, "password_hash": encoded}
             for role in ("owner", "moderator", "support", "worker")})

    def setUp(self):
        self._users = list(M.DB_USERS)
        self._interests = list(M.DB_INTERESTS)
        self._reports = list(M.DB_REPORTS)
        M.DB_USERS.clear()
        M.DB_INTERESTS.clear()
        M.DB_REPORTS.clear()
        self.hidden = "MV-STAFF-HIDE-A"
        self.viewer = "MV-STAFF-HIDE-B"
        self.reporter_one = "MV-STAFF-HIDE-C"
        self.reporter_two = "MV-STAFF-HIDE-D"
        # Fictional records built in memory: this suite is about the hidden state, and the
        # registration pipeline's photo check is a separate dependency that has no bearing
        # on it (and is not available in every environment that runs this file).
        M.DB_USERS.extend([
            self.member(self.hidden, "Synthetic Staff Hidden", "Bride", "9100108901"),
            self.member(self.viewer, "Synthetic Viewer", "Groom", "9100108902"),
            self.member(self.reporter_one, "Synthetic Reporter One", "Groom", "9100108903"),
            self.member(self.reporter_two, "Synthetic Reporter Two", "Groom", "9100108904"),
        ])
        M.DB_INTERESTS.extend([
            self.request("STAFF-IN", self.hidden, self.viewer, "accepted"),
            self.request("STAFF-OUT", self.viewer, self.hidden, "pending"),
        ])
        M._reindex_users()

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M.DB_INTERESTS[:] = self._interests
        M.DB_REPORTS[:] = self._reports
        M._reindex_users()
        client.cookies.clear()

    # -- helpers ---------------------------------------------------------
    def member(self, tsap_id, name, gender, phone):
        return {"tsap_id": tsap_id, "full_name": name, "phone": phone, "gender": gender,
                "age": 29, "status": "approved", "is_approved": True, "is_active": True,
                "credits": 3, "plan": "FREE", "district": "Hyderabad",
                "photo_status": "approved", "photo_url": "/photos/%s_approved.jpg" % tsap_id}

    def record(self, tsap_id):
        return next(user for user in M.DB_USERS if user["tsap_id"] == tsap_id)

    def request(self, request_id, sender, recipient, status):
        sender_record = self.record(sender)
        recipient_record = self.record(recipient)
        return {
            "request_id": request_id, "from_id": sender, "to_id": recipient,
            "from_name": sender_record["full_name"], "to_name": recipient_record["full_name"],
            "status": status, "note": NOTE, "note_en": NOTE,
            "contact_shared": status == "accepted",
        }

    def report_row(self, report_id, reporter):
        return {"id": report_id, "target_id": self.hidden, "reporter_id": reporter,
                "category": "fake_profile", "severity": "high", "status": "open",
                "action": "", "auto_flagged": False, "repeat_count": 1}

    def staff_hide(self):
        M.DB_REPORTS.append(self.report_row("STAFF-REPORT", self.viewer))
        response = client.post("/api/moderation/resolve/STAFF-REPORT", headers=STAFF,
                               json={"action": "hide", "note": "Synthetic staff hide"})
        self.assertEqual(response.status_code, 200, response.text)
        return response

    def login(self, role):
        response = client.post("/api/control/login", json={"username": role, "password": CONTROL_PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        csrf = client.get("/api/control/me").json()["csrf"]
        return {"X-Control-CSRF": csrf}

    def inbox_row(self, request_id):
        response = client.get("/api/interest/inbox/%s" % self.viewer, headers=auth(self.viewer))
        self.assertEqual(response.status_code, 200, response.text)
        return next(row for row in response.json()["received"] if row["request_id"] == request_id)

    def sent_row(self, request_id):
        response = client.get("/api/interest/sent/%s" % self.viewer, headers=auth(self.viewer))
        self.assertEqual(response.status_code, 200, response.text)
        return next(row for row in response.json()["sent"] if row["request_id"] == request_id)

    def assert_masked(self, row, name_key):
        self.assertEqual(row["requester" if name_key == "from_name" else "profile"], {}, row)
        self.assertEqual(row[name_key], "Unavailable member")
        self.assertEqual(row["note"], "")
        self.assertFalse(row["contact_shared"])
        self.assertNotIn(self.record(self.hidden)["full_name"], str(row))
        self.assertNotIn(NOTE, str(row))

    # -- the write -------------------------------------------------------
    def test_staff_hide_writes_the_shared_hidden_state(self):
        self.staff_hide()
        record = self.record(self.hidden)
        self.assertEqual(record["status"], "hidden")
        self.assertFalse(record["is_approved"])
        self.assertFalse(record["is_active"])
        self.assertEqual(record["hidden_by"], "staff")
        self.assertEqual(record["hidden_from_status"], "approved")
        self.assertTrue(record["hidden_from_is_approved"])
        self.assertTrue(record["hidden_at"])
        # The staff note stays on the record for staff, and is not the notice.
        self.assertEqual(record["hidden_reason"], "admin: Synthetic staff hide")
        # The session the member was using survives, because the record is still theirs to
        # read; what ends is their ability to put it back in search themselves.
        own = client.get("/api/profile/%s" % self.hidden, headers=auth(self.hidden))
        self.assertEqual(own.status_code, 200, own.text)

    def test_a_staff_hidden_member_is_masked_to_other_members(self):
        self.assertEqual(self.inbox_row("STAFF-IN")["from_name"], "Synthetic Staff Hidden")
        self.staff_hide()
        self.assert_masked(self.inbox_row("STAFF-IN"), "from_name")
        self.assert_masked(self.sent_row("STAFF-OUT"), "to_name")
        # The stored rows are untouched: this is a read-time mask, not a rewrite.
        stored = {row["request_id"]: row for row in M.DB_INTERESTS}
        self.assertEqual(stored["STAFF-IN"]["from_name"], "Synthetic Staff Hidden")
        self.assertEqual(stored["STAFF-IN"]["note"], NOTE)

    def test_the_member_sees_which_kind_of_hide_it_is(self):
        self.staff_hide()
        own = client.get("/api/profile/%s" % self.hidden, headers=auth(self.hidden))
        profile = own.json()["profile"]
        self.assertEqual(profile["status"], "hidden")
        self.assertEqual(profile["hidden_by"], "staff")
        # The account page derives "hidden" from this, and branches the notice on hidden_by.
        self.assertIn(profile["status"], ["hidden", "deleted", "married_fixed", "inactive"])

    # -- the hold --------------------------------------------------------
    def test_a_site_team_hold_is_not_the_members_to_clear(self):
        self.staff_hide()
        before = dict(self.record(self.hidden))
        response = client.post("/api/user/restore-visibility", headers=auth(self.hidden),
                               json={"tsap_id": self.hidden})
        self.assertEqual(response.status_code, 403, response.text)
        self.assertEqual(response.json()["detail"]["reason"], "HIDDEN_BY_SITE_TEAM")
        self.assertIn("support", response.json()["detail"]["message_en"].lower())
        self.assertEqual(dict(self.record(self.hidden)), before)
        self.assert_masked(self.inbox_row("STAFF-IN"), "from_name")

    def test_the_members_own_hide_is_still_restorable(self):
        response = client.post("/api/user/delete-account", headers=auth(self.hidden),
                               json={"tsap_id": self.hidden, "intent": "hide", "reason": "privacy_other"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.record(self.hidden)["hidden_by"], "member")
        restored = client.post("/api/user/restore-visibility", headers=auth(self.hidden),
                               json={"tsap_id": self.hidden})
        self.assertEqual(restored.status_code, 200, restored.text)
        record = self.record(self.hidden)
        self.assertEqual(record["status"], "approved")
        self.assertTrue(record["is_approved"])
        self.assertTrue(record["is_active"])
        for key in ("hidden_by", "hidden_from_status", "hidden_from_is_approved",
                    "hidden_from_approved", "hidden_at"):
            self.assertNotIn(key, record)

    def test_a_moderator_sees_the_hold_in_the_console_and_clears_it(self):
        self.staff_hide()
        headers = self.login("moderator")
        queue = client.get("/api/control/profile-queue?status=hidden", headers=headers)
        self.assertEqual(queue.status_code, 200, queue.text)
        rows = {row["tsap_id"]: row for row in queue.json()["items"]}
        self.assertIn(self.hidden, rows)
        self.assertEqual(rows[self.hidden]["hidden_by"], "staff")
        self.assertEqual(rows[self.hidden]["hidden_reason"], "admin: Synthetic staff hide")
        released = client.post("/api/control/profile/%s/action" % self.hidden, headers=headers,
                               json={"action": "release_hold"})
        self.assertEqual(released.status_code, 200, released.text)
        self.assertTrue(released.json()["listed"])
        record = self.record(self.hidden)
        self.assertEqual(record["status"], "approved")
        self.assertTrue(record["is_approved"])
        self.assertTrue(record["is_active"])
        for key in ("hidden_by", "hidden_from_status", "hidden_from_is_approved",
                    "hidden_from_approved", "hidden_at"):
            self.assertNotIn(key, record)
        self.assertEqual(self.inbox_row("STAFF-IN")["from_name"], "Synthetic Staff Hidden")

    def test_every_role_that_can_hide_can_see_the_hold_it_made(self):
        self.staff_hide()
        for role in ("support", "worker", "moderator", "owner"):
            headers = self.login(role)
            queue = client.get("/api/control/profile-queue?status=hidden", headers=headers)
            self.assertEqual(queue.status_code, 200, (role, queue.text))
            self.assertIn(self.hidden, {row["tsap_id"] for row in queue.json()["items"]},
                          "%s hid a member and cannot see the result" % role)

    def test_a_support_role_cannot_clear_a_hold(self):
        self.staff_hide()
        headers = self.login("support")
        response = client.post("/api/control/profile/%s/action" % self.hidden, headers=headers,
                               json={"action": "release_hold"})
        self.assertEqual(response.status_code, 403, response.text)
        self.assertEqual(self.record(self.hidden)["status"], "hidden")

    def test_releasing_a_record_that_is_not_on_hold_is_refused(self):
        headers = self.login("moderator")
        response = client.post("/api/control/profile/%s/action" % self.hidden, headers=headers,
                               json={"action": "release_hold"})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()["detail"]["reason"], "NOT_ON_HOLD")
        self.assertEqual(self.record(self.hidden)["status"], "approved")

    def test_the_automatic_flag_is_a_hold_too(self):
        for reporter in (self.reporter_one, self.reporter_two):
            response = client.post("/api/report", headers=auth(reporter),
                                   json={"reporter_id": reporter, "target_id": self.hidden,
                                         "category": "fake_profile", "detail": "Synthetic"})
            self.assertEqual(response.status_code, 200, response.text)
        record = self.record(self.hidden)
        self.assertEqual(record["status"], "hidden")
        self.assertEqual(record["hidden_by"], "report_review")
        self.assertIn("auto_flag", record["hidden_reason"])
        self.assert_masked(self.inbox_row("STAFF-IN"), "from_name")
        refused = client.post("/api/user/restore-visibility", headers=auth(self.hidden),
                              json={"tsap_id": self.hidden})
        self.assertEqual(refused.status_code, 403, refused.text)

    # -- the edges -------------------------------------------------------
    def test_a_second_hide_does_not_overwrite_the_state_release_needs(self):
        self.staff_hide()
        response = client.post("/api/user/delete-account", headers=auth(self.hidden),
                               json={"tsap_id": self.hidden, "intent": "hide", "reason": "privacy_other"})
        self.assertEqual(response.status_code, 200, response.text)
        record = self.record(self.hidden)
        self.assertEqual(record["hidden_from_status"], "approved")
        self.assertEqual(record["hidden_by"], "staff")
        # Still a hold: the member hiding an already-held record does not take the decision
        # over, and the release still lands on the recorded state.
        self.assertEqual(client.post("/api/user/restore-visibility", headers=auth(self.hidden),
                                     json={"tsap_id": self.hidden}).status_code, 403)
        released = client.post("/api/control/profile/%s/action" % self.hidden,
                               headers=self.login("moderator"), json={"action": "release_hold"})
        self.assertEqual(released.status_code, 200, released.text)
        self.assertEqual(self.record(self.hidden)["status"], "approved")

    def test_a_record_the_member_closed_is_not_turned_into_a_restorable_hide(self):
        record = self.record(self.hidden)
        record["status"] = "deleted"
        record["is_active"] = False
        M._reindex_users()
        self.staff_hide()
        record = self.record(self.hidden)
        self.assertEqual(record["status"], "deleted")
        self.assertNotIn("hidden_by", record)
        self.assertNotIn("hidden_from_status", record)

    def test_staff_approval_of_a_held_record_clears_the_bookkeeping(self):
        self.staff_hide()
        # The card rebuild is the photo pipeline's job and is proven elsewhere; this test is
        # about the hidden bookkeeping the approval leaves behind.
        with patch.object(M, "_regenerate_profile_card", return_value=True):
            response = client.post("/api/admin/approve/%s" % self.hidden, headers=ADMIN)
        self.assertEqual(response.status_code, 200, response.text)
        record = self.record(self.hidden)
        self.assertEqual(record["status"], "approved")
        self.assertTrue(record["is_approved"])
        self.assertTrue(record["is_active"])
        for key in ("hidden_by", "hidden_from_status", "hidden_from_is_approved",
                    "hidden_from_approved", "hidden_at"):
            self.assertNotIn(key, record)


if __name__ == "__main__":
    unittest.main(verbosity=2)

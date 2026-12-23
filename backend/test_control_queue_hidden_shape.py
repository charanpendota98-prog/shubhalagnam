#!/usr/bin/env python3
"""The console's hidden bucket, over the wire, for a member the site team held.

The console spec that renders the holds screen mocks the network, so it proves the screen
applies the status filter and renders the held shape and proves nothing about what the
server actually sends. A screen that renders a shape the endpoint never sends is the same
failure one layer up: staff see an empty list, or a row with no reason, and a held member
stays stuck.

This test builds its own store, holds a member through the real moderation path, reads the
REAL /api/control/profile-queue response, and asserts on the response text rather than on a
model object, because the console reads the wire. If the endpoint ever serialises through
something that drops a field, a test that inspects the object would pass while the browser
receives nothing.

Then it clears the hold through the real console path and reads both the response and the
store again: the row must leave the hidden bucket AND the record must be listed again.

Run with ``python test_control_queue_hidden_shape.py``.
"""

import json
import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-queue-hidden"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["STAFF_KEY"] = "dev-staff-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("control-queue-hidden-shape")

import control_auth  # noqa: E402
import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app)
STAFF = {"X-Admin-Key": hardening.STAFF_KEY}
CONTROL_PASSWORD = "Synthetic-control-pass-2026"
HELD_ID = "MV-QUEUE-HIDDEN-A"
VIEWER_ID = "MV-QUEUE-HIDDEN-B"
REPORT_ID = "QUEUE-HIDDEN-REPORT"
HOLD_NOTE = "Synthetic staff hide for the queue shape"


class ControlQueueHiddenShape(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        encoded = control_auth.password_hash(CONTROL_PASSWORD)
        os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps(
            {role: {"username": role, "password_hash": encoded}
             for role in ("owner", "moderator", "support", "worker")})

    def setUp(self):
        self._users = list(M.DB_USERS)
        self._reports = list(M.DB_REPORTS)
        M.DB_USERS.clear()
        M.DB_REPORTS.clear()
        M.DB_USERS.extend([self.member(HELD_ID, "Synthetic Held Member", "Bride", "9100108911"),
                           self.member(VIEWER_ID, "Synthetic Viewer", "Groom", "9100108912")])
        M._reindex_users()
        client.cookies.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users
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

    def login(self, role="owner"):
        response = client.post("/api/control/login", json={"username": role, "password": CONTROL_PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        csrf = client.get("/api/control/me").json()["csrf"]
        return {"X-Control-CSRF": csrf}

    def hold_the_member(self):
        """The real path a staff hide takes: a report, resolved with action=hide."""
        M.DB_REPORTS.append({"id": REPORT_ID, "target_id": HELD_ID, "reporter_id": VIEWER_ID,
                             "category": "fake_profile", "severity": "high", "status": "open",
                             "action": "", "auto_flagged": False, "repeat_count": 1})
        response = client.post("/api/moderation/resolve/%s" % REPORT_ID, headers=STAFF,
                               json={"action": "hide", "note": HOLD_NOTE})
        self.assertEqual(response.status_code, 200, response.text)
        held = self.record(HELD_ID)
        self.assertEqual(str(held.get("status")), "hidden", "the hold must be written to the record")
        self.assertTrue(M.safety.is_hold(held), "the record must be a site-team hold, not a member hide")

    def hidden_queue(self):
        response = client.get("/api/control/profile-queue?status=hidden")
        self.assertEqual(response.status_code, 200, response.text)
        return response

    # -- the test --------------------------------------------------------
    def test_a_held_row_carries_who_why_and_when_over_the_wire(self):
        self.hold_the_member()
        self.login("owner")

        response = self.hidden_queue()
        raw = response.text
        body = json.loads(raw)
        rows = [row for row in body.get("items", []) if row.get("tsap_id") == HELD_ID]
        self.assertEqual(len(rows), 1, "the held member must be listed in the hidden bucket: %s" % raw[:400])
        row = rows[0]

        # Read from the bytes the browser would receive, not only from the parsed object.
        compact = raw.replace(" ", "")
        self.assertIn('"hidden_by":"staff"', compact,
                      "hidden_by must reach the wire with a real value")
        self.assertIn("Synthetic staff hide for the queue shape", raw,
                      "hidden_reason must reach the wire with the note the hold was made with")
        self.assertRegex(compact, r'"hidden_at":"\d{4}-\d{2}-\d{2}T',
                         "hidden_at must reach the wire as a real timestamp")
        # And the object agrees with the wire.
        self.assertEqual(row["hidden_by"], "staff")
        self.assertIn(HOLD_NOTE, row["hidden_reason"])
        self.assertTrue(row["hidden_reason"].startswith("admin: "), row["hidden_reason"])
        self.assertTrue(row["hidden_at"])
        self.assertEqual(row["status"], "hidden")

    def test_clearing_the_hold_removes_the_row_and_restores_the_record(self):
        self.hold_the_member()
        csrf = self.login("owner")
        self.assertEqual(len(json.loads(self.hidden_queue().text)["items"]), 1)

        cleared = client.post("/api/control/profile/%s/action" % HELD_ID, headers=csrf,
                              json={"action": "release_hold"})
        self.assertEqual(cleared.status_code, 200, cleared.text)
        self.assertTrue(cleared.json().get("listed"), cleared.text)

        after = json.loads(self.hidden_queue().text)["items"]
        self.assertEqual([row["tsap_id"] for row in after], [],
                         "the released member must leave the hidden bucket")

        record = self.record(HELD_ID)
        self.assertNotEqual(str(record.get("status")), "hidden", "the store must no longer say hidden")
        self.assertFalse(M.safety.is_hold(record), "the store must no longer be on a site-team hold")
        self.assertEqual(str(record.get("status")), "approved", "the release must land on the prior state")
        self.assertTrue(record.get("is_approved"), "the released member must be listed again")
        self.assertFalse(M.safety.is_hold(record))
        # The decision this pins: the reason comes off the record with the rest of the hold,
        # because a note explaining why someone was held must not outlive the hold itself.
        self.assertNotIn("hidden_reason", record,
                         "a cleared hold must not leave the staff's reason on the member record")
        self.assertNotIn("hidden_by", record)
        self.assertNotIn("hidden_at", record)
        # And it is not lost: the audit trail keeps it, which is where an internal decision
        # about a member belongs. Either assertion alone would let the other break silently.
        releases = [row for row in control_auth.audit_recent(200)
                    if row.get("action") == "control_hold_release"
                    and str(row.get("meta", {}).get("tsap_id")) == HELD_ID]
        self.assertEqual(len(releases), 1, "the release must be on the audit trail")
        self.assertIn(HOLD_NOTE, str(releases[0]["meta"].get("hidden_reason")),
                      "the audit entry must carry the reason the hold was made with")
        self.assertEqual(str(releases[0]["meta"].get("hidden_by")), "staff")

    def test_a_role_that_may_not_release_is_refused_and_nothing_changes(self):
        self.hold_the_member()
        csrf = self.login("support")
        refused = client.post("/api/control/profile/%s/action" % HELD_ID, headers=csrf,
                              json={"action": "release_hold"})
        self.assertEqual(refused.status_code, 403, refused.text)
        self.assertTrue(M.safety.is_hold(self.record(HELD_ID)))
        self.assertEqual(len(json.loads(self.hidden_queue().text)["items"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)

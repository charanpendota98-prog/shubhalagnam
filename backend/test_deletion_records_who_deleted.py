#!/usr/bin/env python3
"""A closed account records who closed it.

Measured on the base before this change: a member deleting their own profile wrote
``status="deleted"``, ``deleted_at`` and ``deletion_reason``, and nothing anywhere named an
actor. ``GET /api/admin/profile-history/{id}`` returned no row for the deletion, so the one
question support is asked - "who deleted my profile, and when" - had no answer in the
record. The route requires the member's own token, so the honest answer is the member; a
record that cannot say so is silent about the only fact that matters when a member says
they never asked for it.

Run with ``python test_deletion_records_who_deleted.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-deletion-trail"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["STAFF_KEY"] = "dev-staff-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("deletion-records-who")

import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402

client = TestClient(M.app)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


def auth(tsap_id):
    return {"Authorization": "Bearer " + sign_token(tsap_id)}


class DeletionRecordsWhoDeleted(unittest.TestCase):
    n = 0

    def setUp(self):
        self._users = list(M.DB_USERS)
        self._interests = list(M.DB_INTERESTS)
        M.DB_USERS.clear()
        M.DB_INTERESTS.clear()
        type(self).n += 1
        self.tid = "MV-DELTRAIL-%02d" % self.n
        M.DB_USERS.append({
            "tsap_id": self.tid, "full_name": "Synthetic Deletion", "phone": "9100108801",
            "gender": "Bride", "age": 29, "status": "approved", "is_approved": True,
            "is_active": True, "credits": 3, "plan": "FREE", "district": "Hyderabad",
            "photo_status": "approved", "photo_url": "/photos/%s_approved.jpg" % self.tid,
        })
        M._reindex_users()

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M.DB_INTERESTS[:] = self._interests
        M._reindex_users()
        client.cookies.clear()

    def trail(self):
        response = client.get("/api/admin/profile-history/%s" % self.tid, headers=ADMIN)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body.get("success"), body)
        return body["events"]

    def delete(self, intent):
        response = client.post("/api/user/delete-account", headers=auth(self.tid),
                               json={"tsap_id": self.tid, "intent": intent, "reason": "privacy_other"})
        self.assertEqual(response.status_code, 200, response.text)
        return response

    def test_the_trail_says_who_closed_the_account(self):
        self.delete("delete")
        rows = [row for row in self.trail() if str(row.get("event") or "") == "account_deleted"]
        self.assertTrue(rows, "the deletion left no row in the trail")
        self.assertEqual(str(rows[0].get("actor") or ""), self.tid)
        self.assertEqual(str(rows[0].get("source") or ""), "member")

    def test_a_hide_and_a_delete_are_different_events_in_the_trail(self):
        self.delete("hide")
        events = {str(row.get("event") or "") for row in self.trail()}
        self.assertIn("account_hidden", events)
        self.assertNotIn("account_deleted", events)

    def test_the_trail_row_says_what_changed(self):
        self.delete("delete")
        rows = [row for row in self.trail() if str(row.get("event") or "") == "account_deleted"]
        fields = {str(row.get("field") or "") for row in rows}
        # The record's own status is the fact a person asks about, and it is a closed
        # set, so it is quoted rather than only marked as changed.
        self.assertIn("status", fields)
        status_rows = [row for row in rows if str(row.get("field") or "") == "status"]
        self.assertEqual(str(status_rows[0].get("to") or ""), "deleted")


if __name__ == "__main__":
    unittest.main(verbosity=2)

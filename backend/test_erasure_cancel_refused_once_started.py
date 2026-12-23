#!/usr/bin/env python3
"""A cancel that cannot work is refused, in words, rather than accepted and lost.

The erasure routine records its intent in the ledger before it changes the row, so there is a
window where the erasure has started and the row is still whole. In that window the restore
route used to accept the cancel, put the profile back, and tell the member it was cancelled;
the next sweep or a replay then erased them anyway. That is a lie told by the interface, in
the one moment the member was trying to stop it.

Now the route refuses, names the reason and, when the row still carries it, states the date.
The refusal is one screen away from a signed-in member: without a session the route answers
at authentication before it looks at any account, which is deliberate - an anonymous caller
must not be able to ask whether a given profile's erasure has started.

Run with ``python test_erasure_cancel_refused_once_started.py``.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("erasure-cancel-refused")

from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402
import erasure as ERASURE  # noqa: E402
import erasure_ledger as LEDGER  # noqa: E402
import main as M  # noqa: E402

client = TestClient(M.app)
AT = datetime.now(timezone.utc)
DUE = (AT + timedelta(days=10)).replace(microsecond=0)


class ErasureCancelRefused(unittest.TestCase):
    n = 0

    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        # A fresh id per test: the ledger is a file that outlives a test, and a shared id
        # would make the "not started" case look started because an earlier test recorded it.
        type(self).n += 1
        self.tid = "MV-CANCEL-REFUSED-%02d" % self.n
        M.DB_USERS.append({
            "tsap_id": self.tid, "full_name": "Synthetic Cancel Subject", "phone": "9100012345",
            "status": "deleted", "is_approved": False, "is_active": False,
            "created_at": (AT - timedelta(days=40)).isoformat(),
            "erasure_state": ERASURE.STATE_PENDING,
            "erasure_requested_at": (AT - timedelta(days=1)).isoformat(),
            "erasure_due_at": DUE.isoformat(),
            "hidden_from_status": "approved", "hidden_from_is_approved": True,
            "hidden_from_approved": True,
        })
        M._reindex_users()

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M._reindex_users()
        M._persist_core_state()

    def row(self):
        return next(user for user in M.DB_USERS if user["tsap_id"] == self.tid)

    def cancel(self, headers=None):
        return client.post("/api/user/restore-visibility", headers=headers or {},
                           json={"tsap_id": self.tid})

    def test_a_started_erasure_cannot_be_cancelled_and_the_member_is_told(self):
        self.assertTrue(LEDGER.record(self.tid, AT.isoformat(), source="test"))
        response = self.cancel({"Authorization": "Bearer " + sign_token(self.tid)})
        self.assertEqual(response.status_code, 409, response.text)
        detail = response.json()["detail"]
        self.assertEqual(detail["reason"], "erasure_started")
        self.assertIn("can no longer be cancelled", detail["message_en"])
        self.assertIn("contact support", detail["message_en"].lower())
        # The date is stated, because the row still has it and the member cannot see it here.
        self.assertIn(DUE.date().isoformat(), detail["message_en"])
        self.assertIn(DUE.date().isoformat(), detail["message_te"])
        self.assertTrue(detail["message_te"].strip())
        # And nothing moved: the erasure is still pending, the row is untouched.
        self.assertEqual(self.row()["erasure_state"], ERASURE.STATE_PENDING)
        self.assertEqual(self.row()["erasure_due_at"], DUE.isoformat())

    def test_the_same_cancel_works_when_the_erasure_has_not_started(self):
        response = self.cancel({"Authorization": "Bearer " + sign_token(self.tid)})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["erasure_cancelled"], response.text)
        row = self.row()
        self.assertNotIn("erasure_state", row)
        self.assertNotIn("erasure_due_at", row)

    def test_without_a_session_the_route_refuses_at_authentication(self):
        # No token: the route answers before it looks at any account, so an anonymous caller
        # cannot ask whether a given profile's erasure has started.
        self.assertTrue(LEDGER.record(self.tid, AT.isoformat(), source="test"))
        response = self.cancel()
        self.assertEqual(response.status_code, 401, response.text)
        self.assertNotIn("erasure_started", response.text)
        self.assertNotIn("cancelled", response.text.lower())
        self.assertEqual(self.row()["erasure_state"], ERASURE.STATE_PENDING)


if __name__ == "__main__":
    unittest.main(verbosity=2)

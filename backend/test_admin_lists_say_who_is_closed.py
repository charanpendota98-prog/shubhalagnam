#!/usr/bin/env python3
"""A closed account is not a lead, and the export says which rows are closed.

Measured on the base before this change: GET /api/admin/export/users.csv shipped every
DB_USERS row with a banned boolean and no status column, so nothing in the file could
answer "is this row a live member"; and GET /api/control/high-intent-leads built a lead row,
with the member's phone number and a ready WhatsApp message addressed to them, for a
departed or married record as readily as for a live one.

The export keeps every row on purpose - it is a record - and gains a status column. The
lead list excludes closed accounts, because its output is work for a person to act on.

Run with ``python test_admin_lists_say_who_is_closed.py``.
"""

import csv
import io
import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-admin-lists"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["STAFF_KEY"] = "dev-staff-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("admin-lists-closed")

import control_auth  # noqa: E402
import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}
PW = "Synthetic-control-pass-2026"
os.environ["CONTROL_ACCOUNTS_JSON"] = __import__("json").dumps(
    {role: {"username": role, "password_hash": control_auth.password_hash(PW)} for role in ("owner",)})


def member(tsap_id, status, active, banned=False):
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id.split("-")[-1].title(),
              "phone": "91001066" + str(abs(hash(tsap_id)) % 100), "gender": "Bride", "age": 29,
              "status": status, "is_approved": status == "approved",
              "credits": 3, "plan": "FREE", "district": "Hyderabad",
              "photo_status": "approved", "photo_url": "/photos/%s_approved.jpg" % tsap_id}
    if active is not None:
        record["is_active"] = active
    if banned:
        record["is_banned"] = True
    return record


class AdminListsSayWhoIsClosed(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.extend([
            member("MV-LIST-LIVE", "approved", True),
            member("MV-LIST-DELETED", "deleted", False),
            member("MV-LIST-MARRIED", "married_fixed", False),
            member("MV-LIST-BANNED", "approved", True, banned=True),
            member("MV-LIST-PENDING", "pending", None),
            member("MV-LIST-HIDDEN", "hidden", False),
        ])
        M._reindex_users()

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M._reindex_users()
        client.cookies.clear()

    def export_rows(self):
        response = client.get("/api/admin/export/users.csv", headers=ADMIN)
        self.assertEqual(response.status_code, 200, response.text)
        text = response.content.decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(text)))

    def login(self):
        client.cookies.clear()
        response = client.post("/api/control/login", json={"username": "owner", "password": PW})
        self.assertEqual(response.status_code, 200, response.text)
        return {"X-Control-CSRF": client.get("/api/control/me").json()["csrf"]}

    def test_the_export_says_which_rows_are_closed(self):
        rows = {row["profile_id"]: row for row in self.export_rows()}
        self.assertIn("status", rows["MV-LIST-LIVE"], "the export has no status column")
        self.assertEqual(rows["MV-LIST-LIVE"]["status"], "approved")
        self.assertEqual(rows["MV-LIST-DELETED"]["status"], "deleted")
        self.assertEqual(rows["MV-LIST-MARRIED"]["status"], "married_fixed")

    def test_the_export_still_carries_every_row(self):
        # A record, not a work list: excluding closed rows would make the file lie by omission.
        ids = {row["profile_id"] for row in self.export_rows()}
        self.assertEqual(ids, {"MV-LIST-LIVE", "MV-LIST-DELETED", "MV-LIST-MARRIED", "MV-LIST-BANNED",
                               "MV-LIST-PENDING", "MV-LIST-HIDDEN"})

    def test_the_lead_list_does_not_offer_closed_members(self):
        headers = self.login()
        response = client.get("/api/control/high-intent-leads", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        ids = {row["tsap_id"] for row in response.json()["leads"]}
        self.assertIn("MV-LIST-LIVE", ids)
        for closed in ("MV-LIST-DELETED", "MV-LIST-MARRIED", "MV-LIST-BANNED"):
            self.assertNotIn(closed, ids, "%s was offered as a lead" % closed)

    def test_a_pending_member_is_still_a_lead(self):
        # The list's population is unpaid free members, and the pending cohort is the
        # largest part of it. Nothing writes is_active on registration, so a pending
        # record carries no such key; it must not be read as closed.
        headers = self.login()
        response = client.get("/api/control/high-intent-leads", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        ids = {row["tsap_id"] for row in response.json()["leads"]}
        self.assertIn("MV-LIST-PENDING", ids, "a pending member was treated as closed")


if __name__ == "__main__":
    unittest.main(verbosity=2)

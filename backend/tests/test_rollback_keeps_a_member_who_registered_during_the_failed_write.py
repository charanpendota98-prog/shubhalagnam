#!/usr/bin/env python3
"""A rollback must undo the request, not the members who arrived during it.

`_restore_user_snapshot` rolled back by slice assignment, `DB_USERS[:] = refs`, so any member
who registered between the snapshot and the rollback was discarded - and the caller's
best-effort persist then wrote the member-less list to disk. It is reachable from
`control_profile_upgrade` and `api_admin_grant_plan`, neither of which holds `_REGISTER_LOCK`,
and it fires only when the store write fails, which is the moment nobody is watching.

THE HARNESS RULE, and this test only means anything because of it: when an instrument replaces
a function the subject calls more than once, COUNT THE CALLS. The first version of this stub
appended on every call, so the route's own best-effort restore re-added the member the rollback
had just deleted and the defect looked like no defect at all. It appends on the FIRST call only.

Run with ``python tests/test_rollback_keeps_a_member_who_registered_during_the_failed_write.py``
or under pytest.
"""

import os
import sys
import unittest

# Deliberately no SECRET_KEY / ADMIN_KEY defaults here: hardening derives its keys from the
# environment at import, so a module that sets them while being imported re-keys every test that
# imports after it. This file uses whatever key hardening ends up with (ADMIN below), which is
# also what a real caller has to do.
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("rollback-keeps-late-member")

# hardening derives its keys from the environment AT IMPORT, so a module that imports it at
# module scope fixes those keys for every module imported after it in the same pytest session.
# This file therefore imports the app inside the test, not here: the other suites in this
# directory set TSAP_AUTH_SECRET, ADMIN_KEY and STAFF_KEY at their own import, and importing
# first made their staff key disagree with the running app - a 403 in a test that never touched
# this file. Collection imports this module before it runs any test, so the imports below happen
# after every module's environment is already in place.

LATE_ID = "MV-LATE-REGISTRATION"


class RollbackKeepsALateMember(unittest.TestCase):
    def setUp(self):
        import hardening
        import main as M
        import paypro as PP
        from testutil_client import TestClient

        self.M, self.PP = M, PP
        self.client = TestClient(M.app, raise_server_exceptions=False)
        self.admin = {"X-Admin-Key": hardening.ADMIN_KEY}
        M = self.M
        PP = self.PP
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        self._payments = list(M.DB_PAYMENTS)
        M.DB_PAYMENTS.clear()
        # The route appends to the pay-order ledger before the write fails; leaving those rows
        # behind makes the next test in the same process fail for a reason that is not its own.
        self._orders = list(PP.PAY_ORDERS)
        PP.PAY_ORDERS.clear()
        self._persist = M._persist_core_state

    def tearDown(self):
        self.M.DB_USERS[:] = self._users
        self.M.DB_PAYMENTS[:] = self._payments
        self.PP.PAY_ORDERS[:] = self._orders
        self.M._persist_core_state = self._persist

    def member(self, tsap_id, phone):
        M = self.M
        row = {"tsap_id": tsap_id, "full_name": "Synthetic %s" % tsap_id, "gender": "Groom",
               "phone": phone, "credits": 3, "plan": "FREE", "status": "approved",
               "is_approved": True}
        M.DB_USERS.append(row)
        return row

    def test_a_failed_grant_does_not_drop_a_member_who_registered_during_it(self):
        M = self.M
        self.member("MV-GRANT-TARGET", "9876510001")
        M._reindex_users()

        calls = {"n": 0}
        real = self._persist

        def fails_once_then_reports_success():
            # The store write fails, and a member registers inside the same window. Counting
            # the calls is the whole point: the route persists more than once, so a stub that
            # appends every time re-adds the member and hides the defect.
            calls["n"] += 1
            if calls["n"] == 1:
                M.DB_USERS.append({"tsap_id": LATE_ID, "full_name": "Late Registrant",
                                   "gender": "Bride", "phone": "9876510002", "credits": 3,
                                   "plan": "FREE", "status": "pending"})
                return False
            return real()

        M._persist_core_state = fails_once_then_reports_success

        reply = self.client.post("/api/admin/grant-plan", headers=self.admin, json={
            "tsap_id": "MV-GRANT-TARGET", "plan": "S_99", "method": "ADMIN_COMPLIMENTARY",
            "notes": "synthetic rollback harness",
        })
        self.assertEqual(reply.status_code, 503, reply.text)
        self.assertGreaterEqual(calls["n"], 2,
                               "the route must have tried the rollback persist as well")
        survivors = [str(u.get("tsap_id")) for u in M.DB_USERS]
        self.assertIn(LATE_ID, survivors,
                      "a member who registered during the failed write was dropped by the "
                      "rollback: %r" % (survivors,))


class StaffUpgradeRollbackKeepsALateMember(unittest.TestCase):
    """The same defect, proved on the OTHER caller of the shared helper.

    "The helper is shared" is a claim about the code; the defect was proved on the admin
    grant route. A shared helper with one tested caller is a helper that is tested once.
    """

    def setUp(self):
        import json

        import control_auth as CA
        import main as M
        import paypro as PP
        from testutil_client import TestClient

        self.M, self.PP = M, PP
        self.client = TestClient(M.app, raise_server_exceptions=False)
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        self._payments = list(M.DB_PAYMENTS)
        M.DB_PAYMENTS.clear()
        self._orders = list(PP.PAY_ORDERS)
        PP.PAY_ORDERS.clear()
        self._persist = M._persist_core_state
        self._accounts = os.environ.get("CONTROL_ACCOUNTS_JSON")
        self.password = "RollbackHarnessOwner2026!"
        os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps(
            {"owner": {"username": "rollback-owner",
                       "password_hash": CA.password_hash(self.password)}})

    def tearDown(self):
        self.M.DB_USERS[:] = self._users
        self.M.DB_PAYMENTS[:] = self._payments
        self.PP.PAY_ORDERS[:] = self._orders
        self.M._persist_core_state = self._persist
        if self._accounts is None:
            os.environ.pop("CONTROL_ACCOUNTS_JSON", None)
        else:
            os.environ["CONTROL_ACCOUNTS_JSON"] = self._accounts

    def test_a_failed_staff_upgrade_does_not_drop_a_member_who_registered_during_it(self):
        M = self.M
        M.DB_USERS.append({"tsap_id": "MV-UPGRADE-TARGET", "full_name": "Synthetic Target",
                           "gender": "Groom", "phone": "9876520001", "credits": 3,
                           "plan": "FREE", "status": "approved", "is_approved": True})
        M._reindex_users()
        login = self.client.post("/api/control/login", json={
            "username": "rollback-owner", "password": self.password})
        self.assertEqual(login.status_code, 200, login.text)
        headers = {"x-control-csrf": login.json()["csrf"]}

        calls = {"n": 0}
        real = self._persist

        def fails_once_then_reports_success():
            calls["n"] += 1
            if calls["n"] == 1:
                M.DB_USERS.append({"tsap_id": LATE_ID, "full_name": "Late Registrant",
                                   "gender": "Bride", "phone": "9876520002", "credits": 3,
                                   "plan": "FREE", "status": "pending"})
                return False
            return real()

        M._persist_core_state = fails_once_then_reports_success
        reply = self.client.post("/api/control/profile/MV-UPGRADE-TARGET/upgrade", json={
            "plan": "S_99", "payment_mode": "ADMIN_COMPLIMENTARY",
            "notes": "synthetic rollback harness",
        }, headers=headers)
        self.assertEqual(reply.status_code, 503, reply.text)
        survivors = [str(u.get("tsap_id")) for u in M.DB_USERS]
        self.assertIn(LATE_ID, survivors,
                      "the staff upgrade rollback dropped a member who registered during the "
                      "failed write: %r" % (survivors,))


if __name__ == "__main__":
    unittest.main(verbosity=2)

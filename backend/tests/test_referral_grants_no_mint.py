"""Grants never mint (v2.3 step 7b, Arena round-1 finding 2).

With the rewards flag ON and a real two-user referral chain, a paid staff
activation through BOTH grant paths - the control console upgrade and the
admin grant - with a UTR and trigger_referral=True must produce:

  * no wallet credit on the referrer,
  * no commission row in the append-only ledger,
  * no referral_first_qualifying_plan_paid_at stamp for the grantee.

The only mint path is the signature-verified webhook pipeline.
"""
import copy
import json
import os
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("referral-grants-no-mint")
os.environ.update(APP_ENV="test", ENV="test")

import control_auth as CA  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402
import referral_ledger as RL  # noqa: E402
import tempfile  # noqa: E402
from testutil_client import TestClient  # noqa: E402

REF_CODE = "GRREFCODE1"
REF_ID = "GRREF01"
GRANT_A = "GRNEW01"
GRANT_B = "GRNEW02"
REWARDS_ENV = "MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"


def _user(tsap_id, phone, **extra):
    u = {"tsap_id": tsap_id, "full_name": "Grant Test %s" % tsap_id,
         "phone": phone, "status": "approved", "wallet": 0, "credits": 0}
    u.update(extra)
    return u


class TestGrantsNoMint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._old_env = {k: os.environ.get(k) for k in
                        (REWARDS_ENV, "CONTROL_ACCOUNTS_JSON")}
        os.environ[REWARDS_ENV] = "1"
        # Isolate the ledger file: RL.LEDGER_FILE is fixed at import time,
        # so a combined pytest run would otherwise share the real path
        # (Arena round-2 finding 3). RL.connect() reads it on each call.
        cls._old_ledger_file = RL.LEDGER_FILE
        fd, cls._ledger_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        os.unlink(cls._ledger_path)
        RL.LEDGER_FILE = cls._ledger_path
        cls.password = "GrantNoMintOwner2026!"
        os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps(
            {"owner": {"username": "grant-owner",
                       "password_hash": CA.password_hash(cls.password)}})
        cls.client = TestClient(M.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        RL.LEDGER_FILE = cls._old_ledger_file
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(cls._ledger_path + suffix)
            except OSError:
                pass
        for k, v in cls._old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def setUp(self):
        self._users_before = copy.deepcopy(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.extend([
            _user(REF_ID, "9700000001", referral_code=REF_CODE),
            _user(GRANT_A, "9700000002", referred_by=REF_CODE),
            _user(GRANT_B, "9700000003", referred_by=REF_CODE),
        ])

    def tearDown(self):
        M.DB_USERS.clear()
        M.DB_USERS.extend(self._users_before)

    def _commissions(self):
        conn = RL.connect()
        try:
            return conn.execute(
                "SELECT * FROM entries WHERE type='referral_commission' "
                "AND member = ?", (REF_ID,)).fetchall()
        finally:
            conn.close()

    def _referrer_wallet(self):
        return [u for u in M.DB_USERS if u.get("tsap_id") == REF_ID][0].get("wallet", 0)

    def _grantee(self, tsap_id):
        return [u for u in M.DB_USERS if u.get("tsap_id") == tsap_id][0]

    def _control_auth(self):
        r = self.client.post("/api/control/login", json={
            "username": "grant-owner", "password": self.password})
        self.assertEqual(r.status_code, 200, r.text)
        return {"x-control-csrf": r.json()["csrf"]}

    def test_control_upgrade_grant_never_mints(self):
        headers = self._control_auth()
        r = self.client.post("/api/control/profile/%s/upgrade" % GRANT_A,
                             json={"plan": "S_99", "payment_mode": "UPI_QR",
                                   "utr": "UTRGRANTA123", "trigger_referral": True},
                             headers=headers)
        self.assertEqual(r.status_code, 200, r.text)
        grantee = self._grantee(GRANT_A)
        self.assertEqual(grantee.get("plan"), "S_99")   # grant landed - not vacuous
        self.assertTrue(grantee.get("has_paid"))
        self.assertEqual(self._referrer_wallet(), 0)
        self.assertEqual(self._commissions(), [])
        # The first-paid stamp lives on the user record, not the state file.
        self.assertFalse(grantee.get("referral_first_qualifying_plan_paid_at"))

    def test_admin_grant_plan_never_mints(self):
        r = self.client.post("/api/admin/grant-plan",
                             json={"tsap_id": GRANT_B, "plan": "S_99",
                                   "method": "UPI_QR", "utr": "UTRGRANTB456",
                                   "trigger_referral": True},
                             headers={"X-Admin-Key": H.ADMIN_KEY})
        self.assertEqual(r.status_code, 200, r.text)
        grantee = self._grantee(GRANT_B)
        self.assertEqual(grantee.get("plan"), "S_99")   # grant landed - not vacuous
        self.assertTrue(grantee.get("has_paid"))
        self.assertEqual(self._referrer_wallet(), 0)
        self.assertEqual(self._commissions(), [])
        self.assertFalse(grantee.get("referral_first_qualifying_plan_paid_at"))


if __name__ == "__main__":
    unittest.main()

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
import referral as REF  # noqa: E402
import referral_ledger as RL  # noqa: E402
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
        cls.password = "GrantNoMintOwner2026!"
        os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps(
            {"owner": {"username": "grant-owner",
                       "password_hash": CA.password_hash(cls.password)}})
        cls.client = TestClient(M.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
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

    def _stamps(self):
        return REF.load_state().get("referral_first_qualifying_plan_paid_at", {})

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
        grantee = [u for u in M.DB_USERS if u.get("tsap_id") == GRANT_A][0]
        self.assertEqual(grantee.get("plan"), "S_99")   # grant landed - not vacuous
        self.assertTrue(grantee.get("has_paid"))
        self.assertEqual(self._referrer_wallet(), 0)
        self.assertEqual(self._commissions(), [])
        self.assertNotIn(GRANT_A, self._stamps())

    def test_admin_grant_plan_never_mints(self):
        r = self.client.post("/api/admin/grant-plan",
                             json={"tsap_id": GRANT_B, "plan": "S_99",
                                   "method": "UPI_QR", "utr": "UTRGRANTB456",
                                   "trigger_referral": True},
                             headers={"X-Admin-Key": H.ADMIN_KEY})
        self.assertEqual(r.status_code, 200, r.text)
        grantee = [u for u in M.DB_USERS if u.get("tsap_id") == GRANT_B][0]
        self.assertEqual(grantee.get("plan"), "S_99")   # grant landed - not vacuous
        self.assertTrue(grantee.get("has_paid"))
        self.assertEqual(self._referrer_wallet(), 0)
        self.assertEqual(self._commissions(), [])
        self.assertNotIn(GRANT_B, self._stamps())


if __name__ == "__main__":
    unittest.main()

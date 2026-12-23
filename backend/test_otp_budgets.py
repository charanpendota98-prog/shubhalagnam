"""OTP attempt budgets: a stranger's guesses must not spend a member's code.

Run both ways, as the gate runs it:

    APP_ENV=test /workspace/venv/bin/python test_otp_budgets.py
    APP_ENV=test /workspace/venv/bin/python -m pytest test_otp_budgets.py -q
"""
import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("SECRET_KEY", "otp-budget-secret")
os.environ.setdefault("ADMIN_KEY", "otp-budget-admin")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402
isolate_test_stores("otp-budgets")

import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PHONE = "9900022233"
CODE = "1000"


class OtpBudgetTests(unittest.TestCase):
    _seq = 0

    def setUp(self):
        OtpBudgetTests._seq += 1
        self.n = OtpBudgetTests._seq
        self.ip_a = f"198.18.{self.n}.7"
        self.ip_b = f"198.18.{self.n}.9"
        self.ceiling = getattr(M, "_OTP_CODE_CEILING", 5)
        M.DB_OTPS.clear()
        getattr(M, "_OTP_CLIENT_FAILS", {}).clear()
        hardening.ABUSE["events"].clear()
        M.DB_USERS[:] = [{
            "tsap_id": "OTP-BUDGET", "full_name": "Budget Member", "phone": PHONE,
            "gender": "Bride", "photo_status": "approved", "status": "approved",
        }]
        M._reindex_users()
        self.client = TestClient(M.app, raise_server_exceptions=False)
        self._ip = {"value": self.ip_a}
        # The per-IP middleware limit (5 sends / 15 verifies per 5 min) is not
        # what these tests are about; clear its buckets so a 429 from it cannot
        # be mistaken for the budget under test.
        try:
            hardening._RL_BUCKETS.clear()
        except Exception:
            pass
        self._patch = patch.object(M, "client_ip", lambda request: self._ip["value"])
        self._patch.start()
        self.addCleanup(self._patch.stop)

    def as_client(self, ip):
        self._ip["value"] = ip

    def send(self, purpose="login", ip=None, delivery=None):
        ip = ip or self.ip_a
        self.as_client(ip)
        delivery = delivery or {"ok": True, "channel": "probe"}
        with patch.object(M, "otp_channel_send", return_value=delivery), \
                patch.object(M.secrets, "randbelow", return_value=0):  # code == 1000
            return self.client.post("/api/otp/send", json={"phone": PHONE, "purpose": purpose})

    def verify(self, code, ip=None):
        ip = ip or self.ip_a
        self.as_client(ip)
        return self.client.post("/api/otp/verify", json={"phone": PHONE, "code": code})

    # 1. A stranger's guesses must not spend the member's code.
    def test_another_clients_guesses_do_not_consume_the_members_code(self):
        self.assertEqual(self.send(ip=self.ip_a).status_code, 200)
        for _ in range(5):
            self.assertEqual(self.verify("9999", ip=self.ip_a).status_code, 400)
        # The member, from their own device, still has a working code.
        r = self.verify(CODE, ip=self.ip_b)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json().get("phone_verified"))

    # 2. A hard ceiling per code still exists, and it says so honestly.
    def test_code_ceiling_survives_and_says_what_happened(self):
        self.assertEqual(self.send(ip=self.ip_a).status_code, 200)
        for i in range(self.ceiling):
            self.assertEqual(self.verify("9999", ip=f"198.19.{self.n}.{i + 10}").status_code, 400)
        r = self.verify("9999", ip=f"198.19.{self.n}.99")
        self.assertEqual(r.status_code, 429, r.text)
        body = r.json()
        self.assertEqual(body.get("error"), "code_ceiling_reached")
        self.assertIn("other devices", body.get("message_en", ""))
        self.assertTrue(body.get("message_telugu"))
        self.assertIsNone(M.DB_OTPS.get(f"{PHONE}|login"))

    # 3. The member's next send works even though a caller tripped the ceiling.
    def test_member_can_send_again_right_after_a_ceiling_trip(self):
        # The member asks first, so the cooldown in force belongs to them.
        self.assertEqual(self.send(ip=self.ip_a).status_code, 200)
        for i in range(self.ceiling):
            self.verify("9999", ip=f"198.19.{self.n}.{i + 10}")
        self.assertEqual(self.verify("9999", ip=f"198.19.{self.n}.99").status_code, 429)
        # Their code is gone because of someone else's guesses; they must not
        # then be held in their own 60-second wait on top of it.
        r = self.send(ip=self.ip_a)
        self.assertEqual(r.status_code, 200, r.text)

    # 4. Every wrong guess is recorded with the caller and the purpose.
    def test_every_wrong_attempt_is_logged_with_client_and_purpose(self):
        self.assertEqual(self.send(ip=self.ip_a).status_code, 200)
        hardening.ABUSE["events"].clear()
        for _ in range(3):
            self.verify("9999", ip=self.ip_a)
        logged = [e for e in hardening.ABUSE["events"] if e.get("kind") == "otp_wrong"]
        self.assertEqual(len(logged), 3, logged)
        for entry in logged:
            self.assertEqual(entry["data"].get("purpose"), "login")
            self.assertTrue(entry["data"].get("client"))
        self.assertGreaterEqual(int(hardening.ABUSE.get("otp_wrong", 0)), 3)

    # 5. A delivery that never happened must not wipe the cooldown.
    def test_failed_delivery_keeps_the_cooldown(self):
        r1 = self.send(delivery={"ok": False, "detail": "no_channel"})
        self.assertEqual(r1.status_code, 503)
        r2 = self.send()
        self.assertEqual(r2.status_code, 429, r2.text)

    # 6. The cooldown is per caller, so nobody can hold a member in it.
    def test_cooldown_is_per_client(self):
        self.assertEqual(self.send(ip=self.ip_a).status_code, 200)
        self.assertEqual(self.send(ip=self.ip_a).status_code, 429)
        self.assertEqual(self.send(ip=self.ip_b).status_code, 200)

    # 7. A reset code no longer overwrites a login code.
    def test_reset_code_and_login_code_keep_their_own_slots(self):
        self.assertEqual(self.send(purpose="login", ip=self.ip_a).status_code, 200)
        self.assertEqual(self.send(purpose="reset", ip=self.ip_b).status_code, 200)
        self.assertIsNotNone(M.DB_OTPS.get(f"{PHONE}|login"))
        self.assertIsNotNone(M.DB_OTPS.get(f"{PHONE}|reset"))
        self.assertEqual(M.DB_OTPS.get(f"{PHONE}|login").get("purpose"), "login")
        r = self.verify(CODE, ip=self.ip_a)
        self.assertEqual(r.status_code, 200, r.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)

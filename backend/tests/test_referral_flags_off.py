"""PR-2 mint gates: with feature flags OFF, no referral money function writes.

Pins the smallest server-side gates from the mint audit:

  * ``process_referral_payment`` returns early (``rewards_disabled``) and
    writes nothing while ``MANA_VIVAHA_REFERRAL_REWARDS_ENABLED`` is unset -
    the default in production today;
  * ``payout_action`` (approve AND reject) and the already-gated
    ``payout_request`` / ``pay_wallet_full`` refuse while
    ``MANA_VIVAHA_PAYOUTS_ENABLED`` is unset;
  * with the rewards flag ON the credit path still works (regression guard);
  * ``reverse_referral_payment`` is intentionally NOT flag-gated: clawbacks
    must always run.

Run with ``python -m unittest tests.test_referral_flags_off`` from backend/.
"""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import referral as REF  # noqa: E402

REWARDS_ENV = "MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"
PAYOUTS_ENV = "MANA_VIVAHA_PAYOUTS_ENABLED"


def _users():
    referrer = {
        "tsap_id": "TSAP-REF01", "full_name": "Referrer One",
        "referral_code": "REFONE0001", "wallet": 0, "credits": 0,
    }
    referred = {
        "tsap_id": "TSAP-NEW01", "full_name": "New Member",
        "referred_by": "REFONE0001", "wallet": 0, "credits": 0,
    }
    return referrer, referred, [referrer, referred]


class FlagIsolation(unittest.TestCase):
    def setUp(self):
        self._env = {k: os.environ.get(k) for k in (REWARDS_ENV, PAYOUTS_ENV,
                                                    "MANA_VIVAHA_REFERRAL_FILE")}
        os.environ.pop(REWARDS_ENV, None)
        os.environ.pop(PAYOUTS_ENV, None)
        fd, self._state = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        os.unlink(self._state)  # the gate must not even create it
        os.environ["MANA_VIVAHA_REFERRAL_FILE"] = self._state
        self._old_state_file = REF.STATE_FILE
        REF.STATE_FILE = self._state
        REF.PAYOUTS.clear()
        REF.CLICKS.clear()

    def tearDown(self):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        REF.STATE_FILE = self._old_state_file
        if os.path.exists(self._state):
            os.unlink(self._state)

    def _state_bytes(self):
        if not os.path.exists(self._state):
            return None
        with open(self._state, "rb") as f:
            return f.read()


class TestCreditGateOff(FlagIsolation):
    def test_credit_refused_and_writes_nothing(self):
        referrer, referred, users = _users()
        before = copy.deepcopy(users)
        res = REF.process_referral_payment(referred, "REFONE0001", 99, users,
                                           payment_id="pay_test_1", plan_code="S_99")
        self.assertFalse(res.get("success"))
        self.assertEqual(res.get("reason"), "rewards_disabled")
        self.assertEqual(users, before)                # no wallet, ledger or marker writes
        self.assertIsNone(self._state_bytes())         # state file never created

    def test_gate_is_read_per_call(self):
        referrer, referred, users = _users()
        os.environ[REWARDS_ENV] = "0"
        res = REF.process_referral_payment(referred, "REFONE0001", 99, users,
                                           payment_id="pay_test_2", plan_code="S_99")
        self.assertEqual(res.get("reason"), "rewards_disabled")

    def test_credit_works_when_flag_on(self):
        referrer, referred, users = _users()
        os.environ[REWARDS_ENV] = "1"
        res = REF.process_referral_payment(referred, "REFONE0001", 99, users,
                                           payment_id="pay_test_3", plan_code="S_99")
        self.assertTrue(res.get("success"), res)
        self.assertEqual(res.get("commission"), 50)
        st = REF.stats_of(referrer)
        self.assertEqual(st["wallet"], 50)
        self.assertTrue(referred.get("referral_first_qualifying_plan_paid_at"))

    def test_reversal_never_gated(self):
        # Clawbacks must run even with every flag OFF: credit with the flag
        # ON, then reverse with it OFF.
        referrer, referred, users = _users()
        os.environ[REWARDS_ENV] = "1"
        res = REF.process_referral_payment(referred, "REFONE0001", 99, users,
                                           payment_id="pay_test_4", plan_code="S_99")
        self.assertTrue(res.get("success"), res)
        os.environ.pop(REWARDS_ENV, None)
        rev = REF.reverse_referral_payment(referred, 99, users, reason="refund")
        self.assertTrue(rev.get("success"), rev)
        self.assertEqual(REF.stats_of(referrer)["wallet"], 0)


class TestPayoutGatesOff(FlagIsolation):
    def _queued_payout(self):
        row = {"id": "PAY-TEST-0001", "tsap_id": "TSAP-REF01", "amount": 100,
               "status": "requested", "method": "upi", "upi_id": "ref@upi"}
        REF.PAYOUTS.append(row)
        return row

    def test_payout_request_refused(self):
        referrer, referred, users = _users()
        REF.stats_of(referrer)["wallet"] = 500
        res = REF.payout_request(referrer, 100)
        self.assertFalse(res.get("ok"))
        self.assertEqual(res.get("reason"), "payouts_closed")
        self.assertEqual(len(REF.PAYOUTS), 0)

    def test_payout_action_approve_refused_and_writes_nothing(self):
        referrer, referred, users = _users()
        row = self._queued_payout()
        before_users = copy.deepcopy(users)
        before_row = copy.deepcopy(row)
        res = REF.payout_action(row["id"], "approve", users, utr="UTR123")
        self.assertFalse(res.get("ok"))
        self.assertEqual(res.get("reason"), "payouts_closed")
        self.assertEqual(row, before_row)
        self.assertEqual(users, before_users)
        self.assertIsNone(self._state_bytes())

    def test_payout_action_reject_refused_and_writes_nothing(self):
        referrer, referred, users = _users()
        row = self._queued_payout()
        res = REF.payout_action(row["id"], "reject", users, reason="test")
        self.assertFalse(res.get("ok"))
        self.assertEqual(res.get("reason"), "payouts_closed")
        self.assertEqual(row["status"], "requested")
        self.assertIsNone(self._state_bytes())

    def test_pay_wallet_full_refused(self):
        referrer, referred, users = _users()
        REF.stats_of(referrer)["wallet"] = 500
        referrer["wallet"] = 500
        res = REF.pay_wallet_full("REFONE0001", users, utr="UTR999")
        self.assertFalse(res.get("ok"))
        self.assertEqual(res.get("reason"), "payouts_closed")
        self.assertEqual(referrer["wallet"], 500)
        self.assertEqual(len(REF.PAYOUTS), 0)


if __name__ == "__main__":
    unittest.main()

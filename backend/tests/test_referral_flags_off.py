"""PR-2 mint gates: with feature flags OFF, no referral money function writes.

Pins the smallest server-side gates from the mint audit:

  * v2.3 step 7b: the legacy wallet mint (``process_referral_payment``) is
    DELETED - the module no longer exposes it, and the only mint path is
    the signature-verified webhook pipeline, which fails closed without
    ``RAZORPAY_WEBHOOK_SECRET`` (unset in production until checkout live);
  * ``payout_action`` (approve AND reject) and the already-gated
    ``payout_request`` / ``pay_wallet_full`` refuse while
    ``MANA_VIVAHA_PAYOUTS_ENABLED`` is unset;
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
    def test_legacy_mint_is_deleted(self):
        # step 7b: no wallet mint survives outside the webhook pipeline.
        self.assertFalse(hasattr(REF, "process_referral_payment"))
        self.assertFalse(hasattr(REF, "_process_referral_payment_locked"))

    def test_webhook_mint_fails_closed_without_secret(self):
        # The only mint path left: with no RAZORPAY_WEBHOOK_SECRET (the
        # production default until checkout is live) nothing is enqueued.
        import referral_ledger as RL
        import referral_webhook as WH
        import hashlib
        import hmac
        body = b'{"event":"payment.captured","payload":{"payment":{"entity":{"id":"pay_x"}}}}'
        # A signature that WOULD verify if the code fell back to an empty
        # secret key - rejected anyway, proving the gate is the missing
        # secret itself, not a signature mismatch (Arena round-1 finding 2).
        empty_key_sig = hmac.new(b"", body, hashlib.sha256).hexdigest()
        old = os.environ.pop("RAZORPAY_WEBHOOK_SECRET", None)
        try:
            conn = RL.connect(":memory:")
            try:
                res = WH.receive_razorpay(
                    conn, raw_body=body,
                    signature=empty_key_sig, event_id="evt_flags_off")
                self.assertFalse(res.get("accepted"))
                self.assertEqual(res.get("reason"), "bad_signature")
                rows = conn.execute("SELECT COUNT(*) c FROM webhook_inbox").fetchone()
                self.assertEqual(rows["c"], 0)
            finally:
                conn.close()
        finally:
            if old is not None:
                os.environ["RAZORPAY_WEBHOOK_SECRET"] = old

    def test_reversal_never_gated(self):
        # Clawbacks must run even with every flag OFF: seed the wallet state
        # a commission produced (the mint itself is deleted, step 7b), then
        # reverse with the rewards flag OFF.
        import testutil_legacy_seed
        referrer, referred, users = _users()
        seed = testutil_legacy_seed.seed_commission(referrer, referred, 99, "S_99", "pay_test_4")
        self.assertTrue(seed.get("success"), seed)
        self.assertEqual(REF.stats_of(referrer)["wallet"], 50)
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

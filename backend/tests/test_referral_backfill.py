"""Step 12a: operator backfill of an aged / pre-baseline capture."""
import os
import sys
import unittest
from datetime import timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import referral_admin as RAdmin
import referral_backfill as BF
import referral_milestones as RM
import referral_reconcile as REC
import referral_webhook as RW
import referral_ledger as RL
from test_referral_reconcile import (NOW, SETTLED, _attribute_fn, _capture_row,
                                     _orders, fresh_conn)

LATE = NOW + RW.ORDER_HOLD_GRACE + timedelta(hours=1)


def _created(pid):
    o = _orders(payment_id=pid)
    o[0]["status"] = "created"
    return o


class TestBackfill(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def _age_out(self, pid="pay_slow"):
        _capture_row(self.conn, payment_id=pid, event_seq=1)
        fn = _attribute_fn(orders=_created(pid), ledger_path=self.path)
        r = RW.consume_pending(self.conn, attribute_fn=fn, now=LATE)
        self.assertEqual(r["skipped"], 1, r)

    def _paid_fn(self, pid="pay_slow"):
        return _attribute_fn(orders=_orders(payment_id=pid), ledger_path=self.path)

    def _commissions(self):
        return self.conn.execute(
            "SELECT COUNT(*) FROM entries WHERE type='referral_commission'").fetchone()[0]

    def test_backfill_mints_once_and_clears_the_mismatch(self):
        self._age_out()
        res = REC.run_reconciliation(self.conn, attribute_fn=self._paid_fn(),
                                     orders=_orders(payment_id="pay_slow"), now=LATE)
        self.assertTrue(res["froze_mints"])            # the latch this resolves
        out = BF.backfill_aged_capture(self.conn, payment_id="pay_slow",
                                       attribute_fn=self._paid_fn(), now=LATE)
        self.assertTrue(out["minted"], out)
        self.assertEqual(out["shape"], "aged_skip")
        self.assertEqual(self._commissions(), 1)
        again = REC.run_reconciliation(self.conn, attribute_fn=self._paid_fn(),
                                       orders=_orders(payment_id="pay_slow"), now=LATE)
        kinds = [m["kind"] for m in again["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertNotIn("eligible_without_pair", kinds)
        # never clears the freeze: an admin resumes it explicitly
        self.assertTrue(RAdmin.rewards_killed(self.conn))

    def test_replay_is_a_noop(self):
        self._age_out()
        BF.backfill_aged_capture(self.conn, payment_id="pay_slow",
                                 attribute_fn=self._paid_fn(), now=LATE)
        out = BF.backfill_aged_capture(self.conn, payment_id="pay_slow",
                                       attribute_fn=self._paid_fn(), now=LATE)
        self.assertEqual(out["reason"], "already_minted")
        self.assertEqual(self._commissions(), 1)

    def test_order_still_unpaid_is_not_minted(self):
        self._age_out()
        fn = _attribute_fn(orders=_created("pay_slow"), ledger_path=self.path)
        out = BF.backfill_aged_capture(self.conn, payment_id="pay_slow",
                                       attribute_fn=fn, now=LATE)
        self.assertEqual(out["reason"], "not_eligible")
        self.assertEqual(self._commissions(), 0)

    def test_owner_freeze_is_honoured_but_reconciliation_latch_is_not(self):
        self._age_out()
        RAdmin.set_rewards_kill(self.conn, killed=True, admin="owner_cherry", now=LATE)
        out = BF.backfill_aged_capture(self.conn, payment_id="pay_slow",
                                       attribute_fn=self._paid_fn(), now=LATE)
        self.assertEqual(out["reason"], "owner_freeze_active")
        self.assertEqual(self._commissions(), 0)
        RAdmin.set_rewards_kill(self.conn, killed=False, admin="owner_cherry", now=LATE)
        REC.run_reconciliation(self.conn, attribute_fn=self._paid_fn(),
                               orders=_orders(payment_id="pay_slow"), now=LATE)
        row = self.conn.execute("SELECT set_by FROM admin_settings WHERE key=?",
                                (RAdmin.REWARDS_KILL_KEY,)).fetchone()
        self.assertEqual(row["set_by"], "reconciliation")
        out = BF.backfill_aged_capture(self.conn, payment_id="pay_slow",
                                       attribute_fn=self._paid_fn(), now=LATE)
        self.assertTrue(out["minted"], out)

    def test_designed_skip_is_not_backfillable(self):
        _capture_row(self.conn, payment_id="pay_x", event_seq=1)
        RW.consume_pending(self.conn, attribute_fn=lambda ev: (None, "ineligible_plan"), now=NOW)
        fn = _attribute_fn(orders=_orders(payment_id="pay_x"), ledger_path=self.path)
        out = BF.backfill_aged_capture(self.conn, payment_id="pay_x", attribute_fn=fn, now=NOW)
        self.assertEqual(out["reason"], "not_backfillable")
        self.assertEqual(self._commissions(), 0)

    def test_unconsumed_and_unknown_and_bad_ids_refused(self):
        _capture_row(self.conn, payment_id="pay_new", event_seq=1)
        fn = _attribute_fn(orders=_orders(payment_id="pay_new"), ledger_path=self.path)
        self.assertEqual(BF.backfill_aged_capture(
            self.conn, payment_id="pay_new", attribute_fn=fn, now=NOW)["reason"],
            "capture_not_consumed")
        self.assertEqual(BF.backfill_aged_capture(
            self.conn, payment_id="pay_missing", attribute_fn=fn, now=NOW)["reason"],
            "no_capture_event")
        for bad in ("", "   ", None, "x" * 200):
            self.assertEqual(BF.backfill_aged_capture(
                self.conn, payment_id=bad, attribute_fn=fn, now=NOW)["reason"],
                "bad_payment_id")

    def test_budget_exhausted_mints_nothing(self):
        self._age_out()
        with mock.patch.object(RM, "mint_with_milestones",
                               side_effect=RM.BudgetExhausted("month budget")):
            out = BF.backfill_aged_capture(self.conn, payment_id="pay_slow",
                                           attribute_fn=self._paid_fn(), now=LATE)
        self.assertEqual(out["reason"], "budget_exhausted")
        self.assertEqual(self._commissions(), 0)

    def test_pre_baseline_unrecorded_skip_is_backfillable(self):
        _capture_row(self.conn, payment_id="pay_old", event_seq=3)
        self.conn.execute("INSERT INTO consumer_state (flow,last_seq) VALUES (?,?)",
                          (RW.CONSUMER_FLOW, 3))
        self.conn.commit()
        RW.ensure_skip_schema(self.conn)               # stamps baseline = 3
        fn = lambda ev: ({"referrer": "TSAP-REF", "referred": "TSAP-M-1",
                          "settled_at": SETTLED}, "ok")
        out = BF.backfill_aged_capture(self.conn, payment_id="pay_old",
                                       attribute_fn=fn, now=NOW)
        self.assertTrue(out["minted"], out)
        self.assertEqual(out["shape"], "pre_baseline")


if __name__ == "__main__":
    unittest.main()

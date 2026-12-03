"""Milestone engine tests (plan v2.3 build step 8).

Covers: commission+bonus atomicity, catch-up minting, monthly budget
reservation and the exhausted path, reversal-driven bonus reversal and
re-earn, refund-rate freeze (set and auto-clear), early-cohort review
flag, negative-balance block, and the consume_pending integration.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_ledger as RL  # noqa: E402
import referral_milestones as RM  # noqa: E402
import referral_rules as RR  # noqa: E402
import referral_webhook as WH  # noqa: E402

from datetime import datetime, timezone
T0 = "2026-12-01T10:00:00+00:00"
NOW = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)


def h(n):  # distinct valid hashes
    return "%064x" % n


class EngineTestBase(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        os.unlink(self.path)
        self.conn = RL.connect(self.path)

    def tearDown(self):
        self.conn.close()
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suffix)
            except OSError:
                pass

    def mint(self, referrer="TSAPREF", n=1, *, start=0, now=NOW):
        """Mint n commissions for distinct referred members via the engine."""
        out = None
        for i in range(start, start + n):
            out = RM.mint_with_milestones(
                self.conn, provider="razorpay", payment_id="pay_%d" % i,
                referrer=referrer, referred="TSAP%d" % i,
                settled_at=T0, now=now)
            self.assertTrue(out["created"], out)
        return out


class MintWithMilestonesTest(EngineTestBase):
    def test_commission_only_below_threshold(self):
        r = self.mint(n=4)
        self.assertEqual(r["count"], 4)
        self.assertEqual(r["achievements"], [])
        types = [row["type"] for row in self.conn.execute(
            "SELECT type FROM entries").fetchall()]
        self.assertEqual(types, ["referral_commission"] * 4)

    def test_fifth_sale_mints_bonus_atomically(self):
        r = self.mint(n=5)
        self.assertEqual(r["count"], 5)
        self.assertEqual(len(r["achievements"]), 1)
        ach = r["achievements"][0]
        self.assertEqual(ach["n"], 5)
        self.assertEqual(ach["amount_paise"], RR.ACHIEVEMENTS_PAISE[5])
        self.assertEqual(ach["generation"], 1)
        rows = self.conn.execute(
            "SELECT * FROM entries WHERE type='milestone_bonus'").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["key"], "achievement:TSAPREF:5:1")

    def test_catch_up_mints_all_newly_due_thresholds(self):
        # 12 commissions already exist (posted directly), then the 13th
        # mint crosses nothing new but owes the 5 and 10 bonuses.
        for i in range(12):
            r = RL.post_commission(
                self.conn, provider="razorpay", payment_id="pay_%d" % i,
                referrer="TSAPREF", referred="TSAP%d" % i,
                amount_paise=RR.COMMISSION_PER_PAID_REFERRAL_PAISE,
                settled_at=T0, now=NOW)
            self.assertTrue(r["created"])
        r = self.mint(n=1, start=12)
        self.assertEqual(r["count"], 13)
        ns = sorted(a["n"] for a in r["achievements"])
        self.assertEqual(ns, [5, 10])

    def test_no_double_bonus_on_replay(self):
        self.mint(n=5)
        r = RM.mint_with_milestones(
            self.conn, provider="razorpay", payment_id="pay_4",
            referrer="TSAPREF", referred="TSAP4", settled_at=T0, now=NOW)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "duplicate")
        self.assertEqual(r["achievements"], [])
        n = self.conn.execute(
            "SELECT COUNT(*) c FROM entries WHERE type='milestone_bonus'").fetchone()["c"]
        self.assertEqual(n, 1)

    def test_higher_thresholds_mint_as_count_climbs(self):
        self.mint(n=15)
        ns = sorted(r["achievement_n"] for r in self.conn.execute(
            "SELECT achievement_n FROM entries WHERE type='milestone_bonus'").fetchall())
        self.assertEqual(ns, [5, 10, 15])

    def test_budget_exhausted_writes_nothing_and_raises(self):
        self.mint(n=4)
        # Budget too small for the 5th mint (commission + its Rs.100 bonus):
        # it must fail atomically - no commission, no bonus, nothing.
        orig = RR.MONTHLY_BUDGET_PAISE
        try:
            RR.MONTHLY_BUDGET_PAISE = 4 * RR.COMMISSION_PER_PAID_REFERRAL_PAISE + 1
            with self.assertRaises(RM.BudgetExhausted):
                RM.mint_with_milestones(
                    self.conn, provider="razorpay", payment_id="pay_4",
                    referrer="TSAPREF", referred="TSAP4", settled_at=T0, now=NOW)
        finally:
            RR.MONTHLY_BUDGET_PAISE = orig
        n = self.conn.execute("SELECT COUNT(*) c FROM entries").fetchone()["c"]
        self.assertEqual(n, 4)

    def test_budget_covers_bonus_too(self):
        # 4 commissions + 5th with its Rs.100 bonus must fit together.
        self.mint(n=4)
        orig = RR.MONTHLY_BUDGET_PAISE
        try:
            RR.MONTHLY_BUDGET_PAISE = (5 * RR.COMMISSION_PER_PAID_REFERRAL_PAISE
                                       + RR.ACHIEVEMENTS_PAISE[5] - 1)
            with self.assertRaises(RM.BudgetExhausted):
                RM.mint_with_milestones(
                    self.conn, provider="razorpay", payment_id="pay_4",
                    referrer="TSAPREF", referred="TSAP4", settled_at=T0, now=NOW)
        finally:
            RR.MONTHLY_BUDGET_PAISE = orig
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) c FROM entries").fetchone()["c"], 4)

    def test_daily_cap_exhausted_writes_nothing_and_raises(self):
        self.mint(n=4)
        orig = RR.DAILY_MINT_CAP_PAISE
        try:
            RR.DAILY_MINT_CAP_PAISE = 4 * RR.COMMISSION_PER_PAID_REFERRAL_PAISE + 1
            with self.assertRaises(RM.BudgetExhausted):
                RM.mint_with_milestones(
                    self.conn, provider="razorpay", payment_id="pay_4",
                    referrer="TSAPREF", referred="TSAP4", settled_at=T0, now=NOW)
        finally:
            RR.DAILY_MINT_CAP_PAISE = orig
        n = self.conn.execute("SELECT COUNT(*) c FROM entries").fetchone()["c"]
        self.assertEqual(n, 4)

    def test_daily_cap_drains_next_day(self):
        self.mint(n=4)
        orig = RR.DAILY_MINT_CAP_PAISE
        next_day = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
        try:
            RR.DAILY_MINT_CAP_PAISE = 4 * RR.COMMISSION_PER_PAID_REFERRAL_PAISE + 1
            with self.assertRaises(RM.BudgetExhausted):
                RM.mint_with_milestones(
                    self.conn, provider="razorpay", payment_id="pay_4",
                    referrer="TSAPREF", referred="TSAP4", settled_at=T0, now=NOW)
            # Same tiny cap, next UTC day: the queue drains.
            r = RM.mint_with_milestones(
                self.conn, provider="razorpay", payment_id="pay_4",
                referrer="TSAPREF", referred="TSAP4", settled_at=T0, now=next_day)
            self.assertTrue(r["created"])
            self.assertEqual(len(r["achievements"]), 1)  # count hit 5
        finally:
            RR.DAILY_MINT_CAP_PAISE = orig

    def test_budget_exact_fit_mints(self):
        # A mint that exactly meets the remaining budget is allowed; the
        # inserted rows must not be double-counted against themselves.
        orig = RR.MONTHLY_BUDGET_PAISE
        try:
            RR.MONTHLY_BUDGET_PAISE = RR.COMMISSION_PER_PAID_REFERRAL_PAISE
            r = RM.mint_with_milestones(
                self.conn, provider="razorpay", payment_id="pay_0",
                referrer="TSAPREF", referred="TSAP0", settled_at=T0, now=NOW)
            self.assertTrue(r["created"])
            # The next one exceeds it.
            with self.assertRaises(RM.BudgetExhausted):
                RM.mint_with_milestones(
                    self.conn, provider="razorpay", payment_id="pay_1",
                    referrer="TSAPREF", referred="TSAP1", settled_at=T0, now=NOW)
        finally:
            RR.MONTHLY_BUDGET_PAISE = orig

    def test_budget_anchored_to_row_month_at_utc_rollover(self):
        # A row stamped 23:59:59 on the last day of a capped month must be
        # refused even if the check runs after midnight UTC.
        orig = RR.MONTHLY_BUDGET_PAISE
        edge = datetime(2026, 2, 28, 23, 59, 59, tzinfo=timezone.utc)
        try:
            RR.MONTHLY_BUDGET_PAISE = RR.COMMISSION_PER_PAID_REFERRAL_PAISE
            r = RM.mint_with_milestones(
                self.conn, provider="razorpay", payment_id="pay_0",
                referrer="TSAPREF", referred="TSAP0", settled_at=T0, now=edge)
            self.assertTrue(r["created"])
            with self.assertRaises(RM.BudgetExhausted):
                RM.mint_with_milestones(
                    self.conn, provider="razorpay", payment_id="pay_1",
                    referrer="TSAPREF", referred="TSAP1", settled_at=T0, now=edge)
            # March has headroom again.
            march = datetime(2026, 3, 1, 0, 0, 0, tzinfo=timezone.utc)
            r = RM.mint_with_milestones(
                self.conn, provider="razorpay", payment_id="pay_1",
                referrer="TSAPREF", referred="TSAP1", settled_at=T0, now=march)
            self.assertTrue(r["created"])
        finally:
            RR.MONTHLY_BUDGET_PAISE = orig

    def test_non_key_integrity_error_propagates(self):
        # A constraint failure that is NOT our idempotency key must raise,
        # never masquerade as a duplicate.
        self.conn.execute(
            "CREATE TRIGGER fail_bonus BEFORE INSERT ON entries"
            " WHEN NEW.type='milestone_bonus' BEGIN SELECT RAISE(ABORT,'x'); END")
        with self.assertRaises(Exception) as ctx:
            self.mint(n=5)
        self.assertNotIsInstance(ctx.exception, AssertionError)
        # Nothing survived: atomic rollback.
        n = self.conn.execute("SELECT COUNT(*) c FROM entries").fetchone()["c"]
        self.assertEqual(n, 4)

    def test_month_rollover_renews_budget(self):
        self.assertEqual(RM.month_key(None)[:4].isdigit(), True)
        jan = RM.month_usage_paise(self.conn, "2026-01")
        self.assertEqual(jan, 0)
        self.mint(n=1)
        dec = RM.month_usage_paise(self.conn, T0[:7])
        self.assertEqual(dec, RR.COMMISSION_PER_PAID_REFERRAL_PAISE)

    def test_frozen_referrer_blocked(self):
        RM.set_flag(self.conn, "TSAPREF", RM.FLAG_FREEZE_REFUND_RATE, now=NOW)
        r = RM.mint_with_milestones(
            self.conn, provider="razorpay", payment_id="pay_0",
            referrer="TSAPREF", referred="TSAP0", settled_at=T0, now=NOW)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "frozen")
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) c FROM entries").fetchone()["c"], 0)

    def test_negative_balance_blocks_mint(self):
        # Post-release reversal: credit, payout out, then the refund lands -
        # the wallet goes negative (recovery owed) and blocks new credits.
        self.mint(n=1)
        self.conn.execute(
            "INSERT INTO entries (key,type,member,amount_paise,created_at,meta)"
            " VALUES ('po_0','payout_success','TSAPREF',?,?,'{}')",
            (-RR.COMMISSION_PER_PAID_REFERRAL_PAISE, T0))
        r = RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_0", payment_id="pay_0", now=NOW)
        self.assertTrue(r["created"])
        bal = RL.balance_paise(self.conn, "TSAPREF", now=NOW)
        self.assertLess(bal["available_paise"], 0)
        r = RM.mint_with_milestones(
            self.conn, provider="razorpay", payment_id="pay_1",
            referrer="TSAPREF", referred="TSAP1", settled_at=T0, now=NOW)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "blocked_recovery")


class ReverseWithMilestonesTest(EngineTestBase):
    def test_reversal_below_threshold_reverses_bonus_in_full(self):
        self.mint(n=5)
        r = RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_4", payment_id="pay_4", now=NOW)
        self.assertTrue(r["created"])
        self.assertEqual(len(r["achievements_reversed"]), 1)
        self.assertEqual(r["achievements_reversed"][0]["n"], 5)
        key = r["achievements_reversed"][0]["key"]
        self.assertEqual(key, "reversal:rfnd_4:achievement:5")
        bal = RL.balance_paise(self.conn, "TSAPREF", now=NOW)
        # 4 commissions left credited; the Rs.100 bonus was reversed in full.
        self.assertEqual(bal["lifetime_credited_paise"],
                         5 * RR.COMMISSION_PER_PAID_REFERRAL_PAISE
                         + RR.ACHIEVEMENTS_PAISE[5])
        self.assertEqual(bal["reversed_paise"],
                         RR.COMMISSION_PER_PAID_REFERRAL_PAISE
                         + RR.ACHIEVEMENTS_PAISE[5])

    def test_reearn_is_new_generation(self):
        self.mint(n=5)
        RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_4", payment_id="pay_4", now=NOW)
        r = self.mint(n=1, start=5)
        self.assertEqual(len(r["achievements"]), 1)
        self.assertEqual(r["achievements"][0]["generation"], 2)
        self.assertEqual(r["achievements"][0]["key"], "achievement:TSAPREF:5:2")

    def test_reversal_idempotent(self):
        self.mint(n=5)
        RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_4", payment_id="pay_4", now=NOW)
        r = RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_4", payment_id="pay_4", now=NOW)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "duplicate")
        n = self.conn.execute(
            "SELECT COUNT(*) c FROM entries WHERE type='reversal'").fetchone()["c"]
        self.assertEqual(n, 2)  # commission reversal + bonus reversal

    def test_reversal_above_threshold_keeps_bonus(self):
        self.mint(n=6)
        r = RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_5", payment_id="pay_5", now=NOW)
        self.assertTrue(r["created"])
        self.assertEqual(r["achievements_reversed"], [])

    def test_refund_first_fully_reversed_sale_reserves_no_bonus(self):
        # Arena R2: 4 valid commissions + a full refund-first reversal for
        # the 5th payment. The capture must mint ONLY the commission (the
        # sale never qualifies), fit in commission-only headroom, and
        # report the true count.
        self.mint(n=4)
        r = RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_4", payment_id="pay_4",
            amount_paise=RR.COMMISSION_PER_PAID_REFERRAL_PAISE, now=NOW)
        self.assertTrue(r["created"])
        orig = RR.DAILY_MINT_CAP_PAISE
        try:
            # Headroom for the commission alone, not commission + bonus.
            RR.DAILY_MINT_CAP_PAISE = 5 * RR.COMMISSION_PER_PAID_REFERRAL_PAISE
            r = RM.mint_with_milestones(
                self.conn, provider="razorpay", payment_id="pay_4",
                referrer="TSAPREF", referred="TSAP4", settled_at=T0, now=NOW)
            self.assertTrue(r["created"])
            self.assertEqual(r["achievements"], [])
            self.assertEqual(r["count"], 4)
        finally:
            RR.DAILY_MINT_CAP_PAISE = orig
        n = self.conn.execute(
            "SELECT COUNT(*) c FROM entries WHERE type='milestone_bonus'").fetchone()["c"]
        self.assertEqual(n, 0)

    def test_refund_first_partial_reversal_still_qualifies(self):
        # A partial refund-first reversal leaves the sale qualifying: the
        # 5th-sale bonus is still earned and reserved.
        self.mint(n=4)
        r = RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_4", payment_id="pay_4",
            amount_paise=RR.COMMISSION_PER_PAID_REFERRAL_PAISE // 2, now=NOW)
        self.assertTrue(r["created"])
        r = RM.mint_with_milestones(
            self.conn, provider="razorpay", payment_id="pay_4",
            referrer="TSAPREF", referred="TSAP4", settled_at=T0, now=NOW)
        self.assertTrue(r["created"])
        self.assertEqual(len(r["achievements"]), 1)
        self.assertEqual(r["count"], 5)

    def test_refund_first_crossing_sets_freeze_on_capture(self):
        # 29 sales, 5 refunds; the 6th refund arrives BEFORE its capture.
        self.mint(n=RR.LAST_N_SALES - 1)
        for i in range(5):
            RM.reverse_with_milestones(
                self.conn, refund_id="rfnd_%d" % i, payment_id="pay_%d" % i, now=NOW)
        self.assertNotIn(RM.FLAG_FREEZE_REFUND_RATE,
                         RM.active_flags(self.conn, "TSAPREF"))
        r = RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_new", payment_id="pay_new",
            amount_paise=RR.COMMISSION_PER_PAID_REFERRAL_PAISE, now=NOW)
        self.assertTrue(r["created"])  # refund-first, member unknown
        self.assertNotIn(RM.FLAG_FREEZE_REFUND_RATE,
                         RM.active_flags(self.conn, "TSAPREF"))
        # The capture lands: the sale becomes attributable, the rate is
        # 6/30, and the freeze must set now - not be missed forever.
        r = RM.mint_with_milestones(
            self.conn, provider="razorpay", payment_id="pay_new",
            referrer="TSAPREF", referred="TSAPNEW", settled_at=T0, now=NOW)
        self.assertTrue(r["created"])
        self.assertIn(RM.FLAG_FREEZE_REFUND_RATE,
                      RM.active_flags(self.conn, "TSAPREF"))
        r = RM.mint_with_milestones(
            self.conn, provider="razorpay", payment_id="pay_next",
            referrer="TSAPREF", referred="TSAPNEXT", settled_at=T0, now=NOW)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "frozen")


class QualityFlagsTest(EngineTestBase):
    def test_freeze_sets_at_threshold_and_blocks(self):
        self.mint(n=RR.LAST_N_SALES)
        # Refund 20% of the last 30 sales.
        for i in range(int(RR.LAST_N_SALES * RR.REFUND_RATE_FREEZE)):
            r = RM.reverse_with_milestones(
                self.conn, refund_id="rfnd_%d" % i, payment_id="pay_%d" % i, now=NOW)
            self.assertTrue(r["created"])
        flags = RM.active_flags(self.conn, "TSAPREF")
        self.assertIn(RM.FLAG_FREEZE_REFUND_RATE, flags)
        r = RM.mint_with_milestones(
            self.conn, provider="razorpay", payment_id="pay_new",
            referrer="TSAPREF", referred="TSAPNEW", settled_at=T0, now=NOW)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "frozen")

    def test_freeze_clears_by_admin_and_rearms(self):
        self.mint(n=RR.LAST_N_SALES)
        for i in range(int(RR.LAST_N_SALES * RR.REFUND_RATE_FREEZE)):
            RM.reverse_with_milestones(
                self.conn, refund_id="rfnd_%d" % i, payment_id="pay_%d" % i, now=NOW)
        self.assertIn(RM.FLAG_FREEZE_REFUND_RATE,
                      RM.active_flags(self.conn, "TSAPREF"))
        # The engine never auto-clears (the rate cannot dilute while the
        # freeze blocks new credits); the step-9 admin surface clears it.
        RM.clear_flag(self.conn, "TSAPREF", RM.FLAG_FREEZE_REFUND_RATE, now=NOW)
        self.assertNotIn(RM.FLAG_FREEZE_REFUND_RATE,
                         RM.active_flags(self.conn, "TSAPREF"))
        r = self.mint(n=1, start=RR.LAST_N_SALES)
        self.assertTrue(r["created"])
        # A fresh threshold crossing re-arms a cleared flag (no stale
        # cleared_at left blocking the set).
        RM.reverse_with_milestones(
            self.conn, refund_id="rfnd_new", payment_id="pay_%d" % RR.LAST_N_SALES,
            now=NOW)
        self.assertIn(RM.FLAG_FREEZE_REFUND_RATE,
                      RM.active_flags(self.conn, "TSAPREF"))

    def test_early_cohort_review_flag_does_not_block(self):
        self.mint(n=3)
        for i in range(2):
            r = RM.reverse_with_milestones(
                self.conn, refund_id="rfnd_%d" % i, payment_id="pay_%d" % i, now=NOW)
            self.assertTrue(r["created"])
        flags = RM.active_flags(self.conn, "TSAPREF")
        self.assertIn(RM.FLAG_REVIEW_EARLY_COHORT, flags)
        self.assertNotIn(RM.FLAG_FREEZE_REFUND_RATE, flags)
        # Review is not a freeze: the next mint still credits.
        r = self.mint(n=1, start=3)
        self.assertTrue(r["created"])


class ConsumePendingIntegrationTest(EngineTestBase):
    def setUp(self):
        super().setUp()
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = "testsecret"

    def tearDown(self):
        os.environ.pop("RAZORPAY_WEBHOOK_SECRET", None)
        super().tearDown()

    def _capture(self, payment_id, event_id):
        import hashlib
        import hmac as hmac_mod
        import json
        body = json.dumps({
            "event": "payment.captured",
            "payload": {"payment": {"entity": {
                "id": payment_id, "order_id": "order_" + payment_id,
                "amount": 19900, "status": "captured",
                "created_at": 1764546600}}}}).encode()
        sig = hmac_mod.new(b"testsecret", body, hashlib.sha256).hexdigest()
        r = WH.receive_razorpay(self.conn, raw_body=body, signature=sig,
                                event_id=event_id)
        self.assertTrue(r["accepted"], r)

    def test_capture_mints_commission_and_bonus(self):
        for i in range(5):
            self._capture("pay_%d" % i, "evt_%d" % i)
        attrs = {"pay_%d" % i: {"referrer": "TSAPREF", "referred": "TSAP%d" % i,
                                "settled_at": T0} for i in range(5)}
        r = WH.consume_pending(self.conn, attribute_fn=lambda ev: attrs[ev["payment_id"]])
        self.assertEqual(r["minted"], 5)
        self.assertEqual(r["bonuses"], 1)
        self.assertEqual(r["errors"], [])
        n = self.conn.execute(
            "SELECT COUNT(*) c FROM entries WHERE type='milestone_bonus'").fetchone()["c"]
        self.assertEqual(n, 1)

    def test_budget_exhaustion_holds_cursor(self):
        for i in range(4):
            self._capture("pay_%d" % i, "evt_%d" % i)
        attrs = {"pay_%d" % i: {"referrer": "TSAPREF", "referred": "TSAP%d" % i,
                                "settled_at": T0} for i in range(4)}
        WH.consume_pending(self.conn, attribute_fn=lambda ev: attrs[ev["payment_id"]])
        self.assertEqual(WH._cursor(self.conn, WH.CONSUMER_FLOW), 4)
        self._capture("pay_4", "evt_4")
        attrs["pay_4"] = {"referrer": "TSAPREF", "referred": "TSAP4",
                          "settled_at": T0}
        orig = RR.MONTHLY_BUDGET_PAISE
        try:
            RR.MONTHLY_BUDGET_PAISE = 4 * RR.COMMISSION_PER_PAID_REFERRAL_PAISE + 1
            with self.assertRaises(RM.BudgetExhausted):
                WH.consume_pending(
                    self.conn, attribute_fn=lambda ev: attrs[ev["payment_id"]])
        finally:
            RR.MONTHLY_BUDGET_PAISE = orig
        # Cursor held at 4: the 5th event stays pending for a later retry.
        self.assertEqual(WH._cursor(self.conn, WH.CONSUMER_FLOW), 4)
        r = WH.consume_pending(self.conn, attribute_fn=lambda ev: attrs[ev["payment_id"]])
        self.assertEqual(r["minted"], 1)
        self.assertEqual(r["bonuses"], 1)
        self.assertEqual(WH._cursor(self.conn, WH.CONSUMER_FLOW), 5)

    def test_integrity_failure_holds_cursor(self):
        # A mid-mint constraint failure must NOT be reported as a
        # duplicate: consume_pending raises and the cursor holds.
        for i in range(5):
            self._capture("pay_%d" % i, "evt_%d" % i)
        attrs = {"pay_%d" % i: {"referrer": "TSAPREF", "referred": "TSAP%d" % i,
                                "settled_at": T0} for i in range(5)}
        self.conn.execute(
            "CREATE TRIGGER fail_bonus BEFORE INSERT ON entries"
            " WHEN NEW.type='milestone_bonus' BEGIN SELECT RAISE(ABORT,'x'); END")
        with self.assertRaises(Exception):
            WH.consume_pending(self.conn, attribute_fn=lambda ev: attrs[ev["payment_id"]])
        # The 5th event (the one that would mint the bonus) failed
        # atomically: cursor holds at 4, its commission never landed.
        self.assertEqual(WH._cursor(self.conn, WH.CONSUMER_FLOW), 4)
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) c FROM entries").fetchone()["c"], 4)

    def test_post_pending_reversals_reverses_milestones(self):
        # Rewards-off drain (post_pending_reversals) must run the
        # milestone-aware cascade too: a refund reverses the live bonus.
        for i in range(5):
            self._capture("pay_%d" % i, "evt_%d" % i)
        attrs = {"pay_%d" % i: {"referrer": "TSAPREF", "referred": "TSAP%d" % i,
                                "settled_at": T0} for i in range(5)}
        WH.consume_pending(self.conn, attribute_fn=lambda ev: attrs[ev["payment_id"]])
        # A refund event arrives but is NOT consumed (cursor stays); the
        # rewards-off drain handles it.
        import hashlib
        import hmac as hmac_mod
        import json as json_mod
        body = json_mod.dumps({
            "event": "refund.processed",
            "payload": {"refund": {"entity": {
                "id": "rfnd_4", "payment_id": "pay_4",
                "amount": 19900, "status": "processed"}}}}).encode()
        sig = hmac_mod.new(b"testsecret", body, hashlib.sha256).hexdigest()
        r = WH.receive_razorpay(self.conn, raw_body=body, signature=sig,
                                event_id="evt_rfnd4")
        self.assertTrue(r["accepted"], r)
        res = WH.post_pending_reversals(self.conn)
        self.assertEqual(res["reversed"], 1)
        n = self.conn.execute(
            "SELECT COUNT(*) c FROM entries WHERE type='reversal'"
            " AND key LIKE '%achievement%'").fetchone()["c"]
        self.assertEqual(n, 1)  # bonus reversed too


if __name__ == "__main__":
    unittest.main()

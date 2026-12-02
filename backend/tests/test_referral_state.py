"""Tests for the referral lifecycle read model + the reversal matrix (build
step 5).

Covers the plan's step-5 acceptance: the time-derived row states
(PENDING / AVAILABLE_WITH_HOLDBACK / AVAILABLE), the wallet state including
negative/blocked-after-reversal, badge + next-milestone progress, and the
exhaustive reversal matrix: refund while PENDING, refund in the T+30..T+60
holdback window, refund after full release, partial reversal sequences,
refund-first ordering (reversal lands before the credit), over-refund caps,
and negative-balance recovery.
"""
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_ledger as RL  # noqa: E402
import referral_state as RS  # noqa: E402

UTC = timezone.utc
T0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)
D = timedelta(days=1)
MINT = 5000  # flat Rs.50 in paise


def fresh_db():
    fd, path = tempfile.mkstemp(suffix=".sqlite3")
    os.close(fd)
    os.unlink(path)
    return path


class StateCase(unittest.TestCase):
    def setUp(self):
        self.path = fresh_db()
        self.conn = RL.connect(self.path)

    def tearDown(self):
        self.conn.close()
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suffix)
            except OSError:
                pass

    def mint(self, referrer="TSAP1", referred="TSAP2", payment_id="pay_1",
             settled_at=T0, now=T0):
        r = RL.post_commission(conn=self.conn, provider="razorpay",
                               payment_id=payment_id, referrer=referrer,
                               referred=referred, amount_paise=MINT,
                               settled_at=settled_at, now=now)
        assert r["created"], r
        return r

    def insert_row(self, key, rtype, member, amount, at=T0):
        """Direct insert for row types with no writer yet (payout phases)."""
        self.conn.execute(
            "INSERT INTO entries (key,type,member,amount_paise,created_at)"
            " VALUES (?,?,?,?,?)",
            (key, rtype, member, amount, RL._now_iso(at)))
        self.conn.commit()


class TestRowStateLifecycle(StateCase):
    def test_credit_state_transitions_at_exact_boundaries(self):
        self.mint()
        row = RL.list_entries(self.conn, "TSAP1")[0]
        self.assertEqual(RL.row_state(row, now=T0), "PENDING")
        self.assertEqual(RL.row_state(row, now=T0 + 30 * D - timedelta(seconds=1)),
                         "PENDING")
        self.assertEqual(RL.row_state(row, now=T0 + 30 * D),
                         "AVAILABLE_WITH_HOLDBACK")
        self.assertEqual(RL.row_state(row, now=T0 + 60 * D - timedelta(seconds=1)),
                         "AVAILABLE_WITH_HOLDBACK")
        self.assertEqual(RL.row_state(row, now=T0 + 60 * D), "AVAILABLE")

    def test_non_credit_rows_report_their_type(self):
        self.mint()
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1", now=T0)
        self.insert_row("payout:p1:reserve", "payout_reserve", "TSAP1", -4000)
        rows = {r["type"]: r for r in RL.list_entries(self.conn, "TSAP1")}
        self.assertEqual(RL.row_state(rows["reversal"], now=T0), "REVERSAL")
        self.assertEqual(RL.row_state(rows["payout_reserve"], now=T0),
                         "PAYOUT_RESERVE")


class TestBadgesAndProgress(StateCase):
    def test_badge_boundaries(self):
        for count, badge in [(0, "Starter"), (4, "Starter"), (5, "Rising"),
                             (14, "Rising"), (15, "Pro"), (24, "Pro"),
                             (25, "Elite"), (99, "Elite"), (100, "Legend"),
                             (250, "Legend")]:
            self.assertEqual(RS.badge_for_count(count), badge, count)

    def test_badge_rejects_bad_counts(self):
        for bad in (-1, True, "5", 5.0):
            with self.assertRaises((TypeError, ValueError)):
                RS.badge_for_count(bad)

    def test_next_milestone_walks_the_table(self):
        self.assertEqual(RS.next_milestone(0),
                         {"n": 5, "amount_paise": 10000, "remaining": 5})
        self.assertEqual(RS.next_milestone(4),
                         {"n": 5, "amount_paise": 10000, "remaining": 1})
        self.assertEqual(RS.next_milestone(5),
                         {"n": 10, "amount_paise": 15000, "remaining": 5})
        self.assertEqual(RS.next_milestone(99),
                         {"n": 100, "amount_paise": 100000, "remaining": 1})
        self.assertIsNone(RS.next_milestone(100))
        self.assertIsNone(RS.next_milestone(500))

    def test_member_progress_reads_the_ledger(self):
        for i in range(5):
            self.mint(referred=f"TSAP{100 + i}", payment_id=f"pay_{i}")
        p = RS.member_progress(self.conn, "TSAP1")
        self.assertEqual(p["paid_referrals"], 5)
        self.assertEqual(p["badge"], "Rising")
        self.assertEqual(p["next_achievement"],
                         {"n": 10, "amount_paise": 15000, "remaining": 5})

    def test_progress_zero_state(self):
        p = RS.member_progress(self.conn, "TSAP9")
        self.assertEqual(p["paid_referrals"], 0)
        self.assertEqual(p["badge"], "Starter")
        self.assertEqual(p["next_achievement"],
                         {"n": 5, "amount_paise": 10000, "remaining": 5})


class TestWalletState(StateCase):
    def test_wallet_ok_by_default(self):
        self.mint()
        w = RS.member_wallet(self.conn, "TSAP1", now=T0)
        self.assertEqual(w["wallet_state"], RS.WALLET_OK)
        self.assertEqual(w["pending_paise"], MINT)

    def test_negative_available_blocks(self):
        self.mint()
        self.insert_row("payout:p1:reserve", "payout_reserve", "TSAP1", -6000,
                        at=T0 + 61 * D)
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 61 * D)
        self.assertEqual(w["available_paise"], -1000)
        self.assertEqual(w["wallet_state"], RS.WALLET_BLOCKED_RECOVERY)

    def test_recovery_unblocks_automatically(self):
        self.mint()
        self.insert_row("payout:p1:reserve", "payout_reserve", "TSAP1", -9000,
                        at=T0 + 61 * D)
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 61 * D)
        self.assertEqual(w["available_paise"], -4000)
        self.assertEqual(w["wallet_state"], RS.WALLET_BLOCKED_RECOVERY)
        # A new commission recovers the deficit once it releases.
        self.mint(referred="TSAP3", payment_id="pay_2", settled_at=T0 + 61 * D,
                  now=T0 + 61 * D)
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 61 * D)
        self.assertEqual(w["wallet_state"], RS.WALLET_BLOCKED_RECOVERY)  # still pending
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 121 * D)
        self.assertEqual(w["available_paise"], 1000)
        self.assertEqual(w["wallet_state"], RS.WALLET_OK)


class TestReversalMatrix(StateCase):
    def test_refund_while_pending_zeroes_pending(self):
        self.mint()
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1",
                         now=T0 + 10 * D)
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 10 * D)
        self.assertEqual((w["pending_paise"], w["available_paise"],
                          w["holdback_paise"], w["reversed_paise"]),
                         (0, 0, 0, MINT))
        self.assertEqual(w["wallet_state"], RS.WALLET_OK)
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 0)

    def test_refund_inside_holdback_window(self):
        self.mint()
        now = T0 + 31 * D
        w = RS.member_wallet(self.conn, "TSAP1", now=now)
        self.assertEqual((w["available_paise"], w["holdback_paise"]), (4000, 1000))
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1", now=now)
        w = RS.member_wallet(self.conn, "TSAP1", now=now)
        self.assertEqual((w["available_paise"], w["holdback_paise"],
                          w["reversed_paise"]), (0, 0, MINT))

    def test_partial_reversal_in_window_drains_available_first(self):
        # Pins the ledger's drain order: a reversal eats the available bucket
        # before touching the holdback (Arena PR #266 minor).
        self.mint()
        now = T0 + 31 * D
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1",
                         amount_paise=2000, now=now)
        w = RS.member_wallet(self.conn, "TSAP1", now=now)
        self.assertEqual((w["available_paise"], w["holdback_paise"],
                          w["reversed_paise"]), (2000, 1000, 2000))

    def test_refund_after_full_release(self):
        self.mint()
        now = T0 + 61 * D
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1", now=now)
        w = RS.member_wallet(self.conn, "TSAP1", now=now)
        self.assertEqual((w["available_paise"], w["reversed_paise"]), (0, MINT))
        self.assertEqual(w["wallet_state"], RS.WALLET_OK)

    def test_refund_after_payout_drives_negative_and_blocks(self):
        self.mint()
        now = T0 + 61 * D
        self.insert_row("payout:p1:reserve", "payout_reserve", "TSAP1", -6000, at=now)
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1", now=now)
        w = RS.member_wallet(self.conn, "TSAP1", now=now)
        self.assertEqual(w["available_paise"], -6000)
        self.assertEqual(w["wallet_state"], RS.WALLET_BLOCKED_RECOVERY)
        self.assertEqual(w["reversed_paise"], MINT)

    def test_partial_reversal_sequence_counts_down_at_full(self):
        self.mint()
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1",
                         amount_paise=2000, now=T0 + 10 * D)
        # Partial: still qualifying, pending reduced.
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 1)
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 10 * D)
        self.assertEqual((w["pending_paise"], w["reversed_paise"]), (3000, 2000))
        RL.post_reversal(conn=self.conn, refund_id="rf_2", payment_id="pay_1",
                         now=T0 + 61 * D)  # remaining 3000
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 61 * D)
        self.assertEqual((w["pending_paise"], w["available_paise"],
                          w["holdback_paise"], w["reversed_paise"]),
                         (0, 0, 0, MINT))
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 0)

    def test_over_reversal_refused(self):
        self.mint()
        r = RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1",
                             amount_paise=6000, now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "amount_exceeds_remaining")
        RL.post_reversal(conn=self.conn, refund_id="rf_2", payment_id="pay_1", now=T0)
        r = RL.post_reversal(conn=self.conn, refund_id="rf_3", payment_id="pay_1", now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "already_fully_reversed")

    def test_refund_first_reversal_applies_when_credit_lands(self):
        # Refund webhook arrives before the payment webhook is consumed.
        r = RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1",
                             amount_paise=MINT, now=T0)
        self.assertTrue(r["created"])
        self.mint(now=T0 + D)  # credit lands a day later
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 61 * D)
        self.assertEqual((w["pending_paise"], w["available_paise"],
                          w["reversed_paise"]), (0, 0, MINT))
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 0)

    def test_refund_first_requires_explicit_amount(self):
        r = RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1",
                             now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "amount_required_refund_first")

    def test_refund_first_over_amount_capped_at_credit(self):
        # A refund-first row written for more than the eventual credit takes
        # only the credit amount (fold cap), never drives the wallet negative.
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1",
                         amount_paise=7000, now=T0)
        self.mint(now=T0 + D)
        w = RS.member_wallet(self.conn, "TSAP1", now=T0 + 61 * D)
        self.assertEqual((w["available_paise"], w["reversed_paise"]), (0, MINT))
        self.assertEqual(w["wallet_state"], RS.WALLET_OK)

    def test_new_referral_after_reversal_counts_again(self):
        # The reversed referred member is spent (entitlement stands), but the
        # referrer's NEXT referred member counts normally.
        self.mint()
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1", now=T0)
        r = RL.post_commission(conn=self.conn, provider="razorpay",
                               payment_id="pay_1b", referrer="TSAP1",
                               referred="TSAP2", amount_paise=MINT,
                               settled_at=T0, now=T0)
        self.assertFalse(r["created"])  # entitlement for TSAP2 is spent
        self.mint(referred="TSAP3", payment_id="pay_2")
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 1)
        w = RS.member_wallet(self.conn, "TSAP1", now=T0)
        self.assertEqual(w["pending_paise"], MINT)
        self.assertEqual(w["reversed_paise"], MINT)


class TestStatement(StateCase):
    def test_statement_newest_first_with_states(self):
        self.mint()
        RL.post_reversal(conn=self.conn, refund_id="rf_1", payment_id="pay_1",
                         amount_paise=2000, now=T0 + 10 * D)
        st = RS.member_statement(self.conn, "TSAP1", now=T0 + 10 * D)
        self.assertEqual([r["type"] for r in st], ["reversal", "referral_commission"])
        self.assertEqual(st[0]["state"], "REVERSAL")
        self.assertEqual(st[0]["amount_paise"], -2000)
        self.assertEqual(st[1]["state"], "PENDING")

    def test_statement_is_read_only(self):
        self.mint()
        rows_before = self.conn.execute("SELECT * FROM entries ORDER BY id").fetchall()
        fingerprint = repr([tuple(r) for r in rows_before])
        RS.member_statement(self.conn, "TSAP1")
        RS.member_wallet(self.conn, "TSAP1")
        RS.member_progress(self.conn, "TSAP1")
        rows_after = self.conn.execute("SELECT * FROM entries ORDER BY id").fetchall()
        self.assertEqual(fingerprint, repr([tuple(r) for r in rows_after]))
        self.assertFalse(self.conn.in_transaction)

    def test_statement_validates_member_and_limit(self):
        self.mint()
        with self.assertRaises(RL.LedgerError):
            RS.member_statement(self.conn, "")
        with self.assertRaises(RL.LedgerError):
            RS.member_statement(self.conn, None)
        for bad in (-1, True, 2.9, "3"):
            with self.assertRaises(ValueError):
                RS.member_statement(self.conn, "TSAP1", limit=bad)
        self.assertEqual(len(RS.member_statement(self.conn, "TSAP1", limit=0)), 0)


if __name__ == "__main__":
    unittest.main()

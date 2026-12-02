"""Tests for the SQLite referral money ledger (build step 3).

Covers the plan's step-3 acceptance: idempotency keys, append-only
enforcement, one entitlement per referred member, achievement generations,
refund-first ordering, and the two-worker race (unique index as backstop
under BEGIN IMMEDIATE).
"""
import json
import multiprocessing
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_ledger as RL  # noqa: E402

UTC = timezone.utc
T0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def fresh_db():
    fd, path = tempfile.mkstemp(suffix=".sqlite3")
    os.close(fd)
    os.unlink(path)          # connect() must create from scratch
    return path


def post_n_commissions(conn, referrer, n, base_tsap=9000):
    """Mint n distinct qualifying commissions for one referrer."""
    keys = []
    for i in range(n):
        r = RL.post_commission(
            conn, provider="razorpay", payment_id=f"pay_{referrer}_{i}",
            referrer=referrer, referred=f"TSAP{base_tsap + i}",
            amount_paise=5000, settled_at=T0, now=T0)
        assert r["created"], r
        keys.append(r["key"])
    return keys


class LedgerBasics(unittest.TestCase):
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

    def test_commission_mints_once_per_payment(self):
        r1 = RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                                referrer="TSAP1", referred="TSAP2",
                                amount_paise=5000, settled_at=T0, now=T0)
        self.assertTrue(r1["created"])
        r2 = RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                                referrer="TSAP1", referred="TSAP2",
                                amount_paise=5000, settled_at=T0, now=T0)
        self.assertFalse(r2["created"])
        self.assertEqual(r2["reason"], "duplicate")
        rows = self.conn.execute("SELECT * FROM entries").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["amount_paise"], 5000)

    def test_one_entitlement_per_referred_member(self):
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                           referrer="TSAP1", referred="TSAP2",
                           amount_paise=5000, settled_at=T0, now=T0)
        r = RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_2",
                               referrer="TSAP1", referred="TSAP2",
                               amount_paise=5000, settled_at=T0, now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "entitlement_exists")
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 1)

    def test_amounts_must_be_int_paise(self):
        for bad in (50.0, "5000", True, 0):
            with self.assertRaises(RL.LedgerError):
                RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_x",
                                   referrer="TSAP1", referred="TSAP2",
                                   amount_paise=bad, settled_at=T0, now=T0)

    def test_append_only_enforced_by_db(self):
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                           referrer="TSAP1", referred="TSAP2",
                           amount_paise=5000, settled_at=T0, now=T0)
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE entries SET amount_paise=1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM entries")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE entitlements SET referrer='X'")

    def test_availability_is_time_derived(self):
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                           referrer="TSAP1", referred="TSAP2",
                           amount_paise=5000, settled_at=T0, now=T0)
        b = RL.balance_paise(self.conn, "TSAP1", now=T0)
        self.assertEqual((b["pending_paise"], b["available_paise"], b["holdback_paise"]),
                         (5000, 0, 0))
        b = RL.balance_paise(self.conn, "TSAP1", now=T0 + timedelta(days=31))
        self.assertEqual((b["pending_paise"], b["available_paise"], b["holdback_paise"]),
                         (0, 4000, 1000))
        b = RL.balance_paise(self.conn, "TSAP1", now=T0 + timedelta(days=61))
        self.assertEqual((b["pending_paise"], b["available_paise"], b["holdback_paise"]),
                         (0, 5000, 0))

    def test_reversal_full_and_count_drops(self):
        post_n_commissions(self.conn, "TSAP1", 2)
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 2)
        r = RL.post_reversal(conn=self.conn, refund_id="rfnd_1", payment_id="pay_TSAP1_0", now=T0)
        self.assertTrue(r["created"])
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 1)
        b = RL.balance_paise(self.conn, "TSAP1", now=T0)
        self.assertEqual(b["pending_paise"], 5000)
        self.assertEqual(b["reversed_paise"], 5000)
        # replayed refund id is a no-op
        r2 = RL.post_reversal(conn=self.conn, refund_id="rfnd_1", payment_id="pay_TSAP1_0", now=T0)
        self.assertFalse(r2["created"])

    def test_refund_before_credit_stored_then_applies(self):
        r = RL.post_reversal(conn=self.conn, refund_id="rfnd_early", payment_id="pay_late",
                             amount_paise=5000, now=T0)
        self.assertTrue(r["created"])
        c = RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_late",
                               referrer="TSAP1", referred="TSAP2",
                               amount_paise=5000, settled_at=T0, now=T0 + timedelta(minutes=5))
        self.assertTrue(c["created"])
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 0)
        b = RL.balance_paise(self.conn, "TSAP1", now=T0 + timedelta(minutes=6))
        self.assertEqual(b["pending_paise"], 0)
        self.assertEqual(b["reversed_paise"], 5000)

    def test_achievement_one_live_per_threshold_and_reearn(self):
        post_n_commissions(self.conn, "TSAP1", 5)
        n = RL.count_qualifying(self.conn, "TSAP1")
        r1 = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                 qualifying_count=n, settled_at=T0, now=T0)
        self.assertTrue(r1["created"])
        self.assertEqual(r1["key"], "achievement:TSAP1:5:1")
        r2 = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                 qualifying_count=n, settled_at=T0, now=T0)
        self.assertFalse(r2["created"])
        self.assertEqual(r2["reason"], "live_bonus_exists")
        # count drops below 5 -> full reversal -> generation 2 can mint
        RL.post_reversal(conn=self.conn, refund_id="rfnd_9", payment_id="pay_TSAP1_0", now=T0)
        rr = RL.reverse_achievement(conn=self.conn, referrer="TSAP1", n=5,
                                    refund_id="rfnd_9", now=T0)
        self.assertTrue(rr["created"])
        r_extra = RL.post_commission(
            conn=self.conn, provider="razorpay", payment_id="pay_TSAP1_re",
            referrer="TSAP1", referred="TSAP9500",
            amount_paise=5000, settled_at=T0, now=T0)
        assert r_extra["created"], r_extra
        n = RL.count_qualifying(self.conn, "TSAP1")
        self.assertEqual(n, 5)
        r3 = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                 qualifying_count=n, settled_at=T0, now=T0)
        self.assertTrue(r3["created"])
        self.assertEqual(r3["key"], "achievement:TSAP1:5:2")

    def test_achievement_refuses_when_count_short(self):
        post_n_commissions(self.conn, "TSAP1", 4)
        r = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                qualifying_count=4, settled_at=T0, now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "count_below_threshold")

    def test_negative_balance_after_late_reversal(self):
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                           referrer="TSAP1", referred="TSAP2",
                           amount_paise=5000, settled_at=T0, now=T0)
        later = T0 + timedelta(days=61)
        self.assertEqual(RL.balance_paise(self.conn, "TSAP1", now=later)["available_paise"], 5000)
        RL.post_reversal(conn=self.conn, refund_id="rfnd_late", payment_id="pay_1", now=later)
        b = RL.balance_paise(self.conn, "TSAP1", now=later)
        self.assertEqual(b["available_paise"], 0)
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 0)


def _worker_post(path, barrier, results, idx):
    """Two-process race target: both post the SAME commission key."""
    import referral_ledger as RL2
    conn = RL2.connect(path)
    barrier.wait()
    r = RL2.post_commission(conn=conn, provider="razorpay", payment_id="pay_race",
                            referrer="TSAP1", referred="TSAP2",
                            amount_paise=5000, settled_at=T0, now=T0)
    results[idx] = r["created"]
    conn.close()


def _worker_achievement(path, barrier, results, idx):
    import referral_ledger as RL2
    conn = RL2.connect(path)
    barrier.wait()
    r = RL2.post_achievement(conn=conn, referrer="TSAP1", n=5, amount_paise=10000,
                             qualifying_count=5, settled_at=T0, now=T0)
    results[idx] = r["created"]
    conn.close()


class TwoWorkerRace(unittest.TestCase):
    """The unique index is the backstop: two workers racing the same mint
    produce exactly one row, and both callers get a consistent answer."""

    def setUp(self):
        self.path = fresh_db()

    def tearDown(self):
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suffix)
            except OSError:
                pass

    def _race(self, target):
        barrier = multiprocessing.Barrier(2)
        results = multiprocessing.Array("b", 2)
        ps = [multiprocessing.Process(target=target, args=(self.path, barrier, results, i))
              for i in range(2)]
        for p in ps:
            p.start()
        for p in ps:
            p.join(30)
            self.assertFalse(p.is_alive(), "worker hung")
        return list(results)

    def test_two_workers_one_commission(self):
        outcomes = self._race(_worker_post)
        self.assertEqual(sorted(outcomes), [False, True])
        conn = RL.connect(self.path)
        self.assertEqual(conn.execute("SELECT COUNT(*) c FROM entries").fetchone()["c"], 1)
        self.assertEqual(conn.execute("SELECT COUNT(*) c FROM entitlements").fetchone()["c"], 1)
        conn.close()

    def test_two_workers_one_achievement(self):
        conn = RL.connect(self.path)
        post_n_commissions(conn, "TSAP1", 5)
        conn.close()
        outcomes = self._race(_worker_achievement)
        self.assertEqual(sorted(outcomes), [False, True])
        conn = RL.connect(self.path)
        rows = conn.execute(
            "SELECT * FROM entries WHERE type='milestone_bonus'").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["generation"], 1)
        conn.close()


if __name__ == "__main__":
    unittest.main()

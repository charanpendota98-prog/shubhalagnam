"""Tests for the SQLite referral money ledger (build step 3).

Covers the plan's step-3 acceptance: idempotency keys, append-only
enforcement, one entitlement per referred member, achievement generations,
refund-first ordering, reversal caps, and the two-worker race (unique index
as backstop, with a trace assertion that writers really issue
BEGIN IMMEDIATE).
"""
import json
import multiprocessing
import os
import sqlite3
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


class NowIso(unittest.TestCase):
    def test_now_iso_rejects_non_datetime(self):
        # Step-5 Arena minor fix: a non-datetime `now` must raise LedgerError,
        # not an AttributeError (regression pin, Arena PR #268 round 1).
        for bad in ("2026-12-01T09:00:00+00:00", 1, object()):
            with self.assertRaises(RL.LedgerError, msg=repr(bad)):
                RL._now_iso(bad)
        naive = datetime(2026, 12, 1, 9, 0, 0)
        with self.assertRaises(RL.LedgerError):
            RL._now_iso(naive)
        self.assertEqual(RL._now_iso(T0), "2026-12-01T09:00:00+00:00")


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
        self.assertIsNotNone(r2["row"])
        self.assertEqual(r2["row"]["amount_paise"], 5000)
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
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE entries SET amount_paise=1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM entries")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE entitlements SET referrer='X'")

    def test_insert_or_replace_blocked_by_trigger(self):
        # recursive_triggers=ON: REPLACE must fire the append-only DELETE
        # trigger instead of silently overwriting the committed money row.
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                           referrer="TSAP1", referred="TSAP2",
                           amount_paise=5000, settled_at=T0, now=T0)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT OR REPLACE INTO entries (key,type,member,amount_paise,created_at)"
                " VALUES ('commission:razorpay:pay_1','referral_commission','TSAP1',1,'x')")
        row = RL.get_by_key(self.conn, "commission:razorpay:pay_1")
        self.assertEqual(row["amount_paise"], 5000)

    def test_connection_usable_after_ledger_error(self):
        # Validation runs before BEGIN, and any in-transaction failure rolls
        # back: the connection must never be left inside a transaction.
        with self.assertRaises(RL.LedgerError):
            RL.post_reversal(conn=self.conn, refund_id="r1", payment_id="p1",
                             amount_paise=0, now=T0)
        self.assertFalse(self.conn.in_transaction)
        r = RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                               referrer="TSAP1", referred="TSAP2",
                               amount_paise=5000, settled_at=T0, now=T0)
        self.assertTrue(r["created"])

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
        # replayed refund id is a no-op returning the existing row
        r2 = RL.post_reversal(conn=self.conn, refund_id="rfnd_1", payment_id="pay_TSAP1_0", now=T0)
        self.assertFalse(r2["created"])
        self.assertIsNotNone(r2["row"])

    def test_reversal_amount_capped_at_remaining(self):
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_1",
                           referrer="TSAP1", referred="TSAP2",
                           amount_paise=5000, settled_at=T0, now=T0)
        r = RL.post_reversal(conn=self.conn, refund_id="rfnd_big", payment_id="pay_1",
                             amount_paise=9000, now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "amount_exceeds_remaining")
        r = RL.post_reversal(conn=self.conn, refund_id="rfnd_a", payment_id="pay_1",
                             amount_paise=4000, now=T0)
        self.assertTrue(r["created"])
        r = RL.post_reversal(conn=self.conn, refund_id="rfnd_b", payment_id="pay_1",
                             amount_paise=2000, now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "amount_exceeds_remaining")
        r = RL.post_reversal(conn=self.conn, refund_id="rfnd_c", payment_id="pay_1", now=T0)
        self.assertTrue(r["created"])      # default = remaining 1000
        r = RL.post_reversal(conn=self.conn, refund_id="rfnd_d", payment_id="pay_1", now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "already_fully_reversed")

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

    def test_refund_first_bucket_split_at_day31(self):
        # Fold order must not depend on the query plan: at day 31 the credit
        # splits 4000 available / 1000 holdback and the refund-first reversal
        # then eats both, leaving all-zero buckets (not -1000/+1000).
        RL.post_reversal(conn=self.conn, refund_id="rfnd_first", payment_id="pay_x",
                         amount_paise=5000, now=T0)
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_x",
                           referrer="TSAP1", referred="TSAP2",
                           amount_paise=5000, settled_at=T0, now=T0 + timedelta(minutes=5))
        b = RL.balance_paise(self.conn, "TSAP1", now=T0 + timedelta(days=31))
        self.assertEqual((b["pending_paise"], b["available_paise"], b["holdback_paise"]),
                         (0, 0, 0))
        self.assertEqual(b["reversed_paise"], 5000)

    def test_refund_first_over_amount_clamped_at_fold(self):
        # A refund-first row written for MORE than the eventual credit can
        # never take more than the credit minted.
        RL.post_reversal(conn=self.conn, refund_id="rfnd_over", payment_id="pay_y",
                         amount_paise=9000, now=T0)
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_y",
                           referrer="TSAP1", referred="TSAP2",
                           amount_paise=5000, settled_at=T0, now=T0 + timedelta(minutes=5))
        b = RL.balance_paise(self.conn, "TSAP1", now=T0 + timedelta(days=31))
        self.assertEqual((b["pending_paise"], b["available_paise"], b["holdback_paise"]),
                         (0, 0, 0))
        self.assertEqual(b["reversed_paise"], 5000)   # clamped to the credit
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 0)

    def test_achievement_one_live_per_threshold_and_reearn(self):
        post_n_commissions(self.conn, "TSAP1", 5)
        r1 = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                 settled_at=T0, now=T0)
        self.assertTrue(r1["created"])
        self.assertEqual(r1["key"], "achievement:TSAP1:5:1")
        r2 = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                 settled_at=T0, now=T0)
        self.assertFalse(r2["created"])
        self.assertEqual(r2["reason"], "live_bonus_exists")
        self.assertIsNotNone(r2["row"])
        self.assertEqual(r2["row"]["key"], "achievement:TSAP1:5:1")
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
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 5)
        r3 = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                 settled_at=T0, now=T0)
        self.assertTrue(r3["created"])
        self.assertEqual(r3["key"], "achievement:TSAP1:5:2")

    def test_achievement_count_checked_inside_lock(self):
        # A caller working from a stale count (5 qualifying, then one
        # reversed) must not mint: the count is re-derived inside the writer
        # transaction.
        post_n_commissions(self.conn, "TSAP1", 4)
        r = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                settled_at=T0, now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "count_below_threshold")
        RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_TSAP1_4",
                           referrer="TSAP1", referred="TSAP9004",
                           amount_paise=5000, settled_at=T0, now=T0)
        RL.post_reversal(conn=self.conn, refund_id="rfnd_stale", payment_id="pay_TSAP1_4", now=T0)
        r = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                settled_at=T0, now=T0)
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "count_below_threshold")

    def test_writer_rolls_back_on_in_transaction_error(self):
        # An exception raised INSIDE the writer transaction (here from a
        # patched count_qualifying) must roll back: the connection is never
        # left inside a failed transaction and later writes succeed.
        post_n_commissions(self.conn, "TSAP1", 5)
        orig = RL.count_qualifying
        RL.count_qualifying = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
        try:
            with self.assertRaises(RuntimeError):
                RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                    settled_at=T0, now=T0)
        finally:
            RL.count_qualifying = orig
        self.assertFalse(self.conn.in_transaction)
        r = RL.post_commission(conn=self.conn, provider="razorpay", payment_id="pay_after",
                               referrer="TSAP1", referred="TSAP7777",
                               amount_paise=5000, settled_at=T0, now=T0)
        self.assertTrue(r["created"])
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) c FROM entries WHERE type='milestone_bonus'").fetchone()["c"], 0)

    def test_count_check_holds_writer_lock(self):
        # The achievement count check must run while the BEGIN IMMEDIATE
        # write lock is held: a second connection attempting a write during
        # the count must get 'database is locked'.
        post_n_commissions(self.conn, "TSAP1", 5)
        orig = RL.count_qualifying
        holder = {}

        def spy(conn, referrer):
            other = sqlite3.connect(self.path, timeout=0.1)
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    other.execute("BEGIN IMMEDIATE")
                    other.execute("ROLLBACK")   # only reached if the lock was NOT held
            finally:
                other.close()
            holder["called"] = True
            return orig(conn, referrer)

        RL.count_qualifying = spy
        try:
            r = RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                                    settled_at=T0, now=T0)
        finally:
            RL.count_qualifying = orig
        self.assertTrue(holder.get("called"))
        self.assertTrue(r["created"])

    def test_reverse_achievement_requires_dropped_count(self):
        post_n_commissions(self.conn, "TSAP1", 5)
        RL.post_achievement(conn=self.conn, referrer="TSAP1", n=5, amount_paise=10000,
                            settled_at=T0, now=T0)
        # count still 5: reversal refused
        rr = RL.reverse_achievement(conn=self.conn, referrer="TSAP1", n=5,
                                    refund_id="rfnd_x", now=T0)
        self.assertFalse(rr["created"])
        self.assertEqual(rr["reason"], "count_still_supports")
        # count drops: reversal allowed; replay of the same refund id is a
        # duplicate carrying the stored row
        RL.post_reversal(conn=self.conn, refund_id="rfnd_x", payment_id="pay_TSAP1_0", now=T0)
        rr = RL.reverse_achievement(conn=self.conn, referrer="TSAP1", n=5,
                                    refund_id="rfnd_x", now=T0)
        self.assertTrue(rr["created"])
        rr2 = RL.reverse_achievement(conn=self.conn, referrer="TSAP1", n=5,
                                     refund_id="rfnd_x", now=T0)
        self.assertFalse(rr2["created"])
        self.assertEqual(rr2["reason"], "duplicate")
        self.assertIsNotNone(rr2["row"])

    def _collision_proxy(self, target_key, state):
        """A connection wrapper whose INSERT of target_key raises
        IntegrityError once, as if a concurrent worker committed the same
        key first (the race the unique index backstops)."""
        test = self

        class Proxy:
            def __init__(self, real):
                self._real = real

            def __getattr__(self, name):
                return getattr(self._real, name)

            def execute(self, sql, params=()):
                if (not state["fired"] and isinstance(sql, str)
                        and sql.lstrip().startswith("INSERT INTO entries")
                        and params and params[0] == target_key):
                    state["fired"] = True
                    raise sqlite3.IntegrityError("UNIQUE constraint failed: entries.key")
                return self._real.execute(sql, params)

        return Proxy(self.conn)

    def test_achievement_integrity_error_returns_colliding_row(self):
        # Backstop path: the generation check passes but the INSERT collides.
        # The duplicate return carries the existing row for that exact key.
        post_n_commissions(self.conn, "TSAP1", 5)
        target_key = "achievement:TSAP1:5:1"
        planted = {"key": target_key, "type": "milestone_bonus", "member": "TSAP1",
                   "amount_paise": 10000, "achievement_n": 5, "generation": 1}
        state = {"fired": False}
        proxy = self._collision_proxy(target_key, state)
        orig_get = RL.get_by_key
        RL.get_by_key = lambda conn, key: planted if key == target_key else orig_get(conn, key)
        try:
            r = RL.post_achievement(conn=proxy, referrer="TSAP1", n=5, amount_paise=10000,
                                    settled_at=T0, now=T0)
        finally:
            RL.get_by_key = orig_get
        self.assertTrue(state["fired"])
        self.assertFalse(r["created"])
        self.assertEqual(r["reason"], "duplicate")
        self.assertIsNotNone(r["row"])
        self.assertEqual(r["row"]["key"], target_key)
        self.assertFalse(self.conn.in_transaction)

    def test_achievement_integrity_error_reraises_when_not_duplicate(self):
        # An IntegrityError NOT explained by the key we tried to insert is a
        # real error and must propagate, not be mislabelled a duplicate.
        post_n_commissions(self.conn, "TSAP1", 5)
        target_key = "achievement:TSAP1:5:1"
        state = {"fired": False}
        proxy = self._collision_proxy(target_key, state)
        with self.assertRaises(sqlite3.IntegrityError):
            RL.post_achievement(conn=proxy, referrer="TSAP1", n=5, amount_paise=10000,
                                settled_at=T0, now=T0)
        self.assertTrue(state["fired"])
        self.assertFalse(self.conn.in_transaction)

    def test_reverse_achievement_validates_n(self):
        for bad in (0, -1, True, "5"):
            with self.assertRaises(RL.LedgerError):
                RL.reverse_achievement(conn=self.conn, referrer="TSAP1", n=bad,
                                       refund_id="rfnd_bad", now=T0)
        self.assertFalse(self.conn.in_transaction)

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
    """Two-process race target: both post the SAME commission key. The trace
    log proves the writer really issued BEGIN IMMEDIATE."""
    import referral_ledger as RL2
    conn = RL2.connect(path)
    trace = []
    conn.set_trace_callback(trace.append)
    barrier.wait()
    r = RL2.post_commission(conn=conn, provider="razorpay", payment_id="pay_race",
                            referrer="TSAP1", referred="TSAP2",
                            amount_paise=5000, settled_at=T0, now=T0)
    results[idx] = r["created"]
    with open(f"{path}.trace{idx}", "w") as fh:
        fh.write("\n".join(trace))
    conn.close()


def _worker_achievement(path, barrier, results, idx):
    import referral_ledger as RL2
    conn = RL2.connect(path)
    trace = []
    conn.set_trace_callback(trace.append)
    barrier.wait()
    r = RL2.post_achievement(conn=conn, referrer="TSAP1", n=5, amount_paise=10000,
                             settled_at=T0, now=T0)
    results[idx] = r["created"]
    with open(f"{path}.trace{idx}", "w") as fh:
        fh.write("\n".join(trace))
    conn.close()


class TwoWorkerRace(unittest.TestCase):
    """The unique index is the backstop: two workers racing the same mint
    produce exactly one row, both callers get a consistent answer, and both
    workers provably ran their check-then-insert under BEGIN IMMEDIATE."""

    def setUp(self):
        self.path = fresh_db()

    def tearDown(self):
        for suffix in ("", "-wal", "-shm", ".trace0", ".trace1"):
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

    def _assert_begin_immediate(self):
        for idx in (0, 1):
            with open(f"{self.path}.trace{idx}") as fh:
                statements = fh.read().splitlines()
            self.assertTrue(
                any(s.strip().upper() == "BEGIN IMMEDIATE" for s in statements),
                f"worker {idx} did not issue BEGIN IMMEDIATE: {statements!r}")

    def test_two_workers_one_commission(self):
        outcomes = self._race(_worker_post)
        self.assertEqual(sorted(outcomes), [False, True])
        self._assert_begin_immediate()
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
        self._assert_begin_immediate()
        conn = RL.connect(self.path)
        rows = conn.execute(
            "SELECT * FROM entries WHERE type='milestone_bonus'").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["generation"], 1)
        conn.close()


if __name__ == "__main__":
    unittest.main()

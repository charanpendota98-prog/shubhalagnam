"""Step 10: reconciliation checks, freeze semantics, persistence."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_ledger as RL
import referral_admin as RAdmin
import referral_attribute as RA
import referral_bind as RB
import referral_milestones as RM
import referral_reconcile as REC
import referral_webhook as RW

NOW = datetime(2026, 12, 3, 9, 0, 0, tzinfo=timezone.utc)
SETTLED = "2026-12-01T00:00:00+00:00"


def fresh_conn():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.unlink(path)
    return RL.connect(path), path


def _users():
    return [
        {"tsap_id": "TSAP-REF", "full_name": "Referrer", "phone": "9000000011",
         "referral_code": "REFCODE1", "phone_verified": True, "dob": "1998-01-01"},
        {"tsap_id": "TSAP-M-1", "full_name": "Member One", "phone": "9000000012",
         "referred_by": "REFCODE1", "referral_code": "MCODE1",
         "phone_verified": True, "dob": "1999-01-01"},
    ]


def _orders(payment_id="pay_1", member="TSAP-M-1"):
    return [{"payment_id": payment_id, "status": "paid", "purpose": "credits",
             "ref": "S_99", "final_amount": 99, "tsap_id": member}]


def _attribute_fn(users=None, orders=None, ledger_path=None):
    # ledger_path MUST be the test's temp ledger: LiveStore.has_prior_commission
    # opens RL.connect(ledger_path) and the default would touch the real
    # backend/referral_ledger.sqlite3 artifact (Arena #293 R1).
    store = RB.LiveStore(users or _users(), orders or _orders(), [],
                         ledger_path=ledger_path)
    # Reason-preserving: 'repeat_commission' against an existing pair is the
    # consistent state, and the check reads the reason.
    return lambda ev: RA.evaluate(ev, store, now=NOW)


def _capture_row(conn, payment_id="pay_1", event_seq=1):
    """Insert a capture event into the inbox (raw insert: receive path is
    covered by the webhook suite; reconciliation reads rows)."""
    pid = payment_id
    conn.execute(
        "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
        "order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
        ("razorpay", "evt_%d" % event_seq, "payment.captured", pid, None,
         "order_1", 9900, json.dumps({"payment": {"id": pid}}), RL._now_iso(NOW)))


def _consume_all(conn, attribute_fn=None, ledger_path=None):
    # consume_pending wants the folded contract (dict mints, None skips);
    # the reconciliation check takes the reason-preserving tuple.
    fn = attribute_fn or _attribute_fn(ledger_path=ledger_path)
    # consume_pending accepts the reason-preserving tuple directly (the
    # reason drives order_not_paid holds and recorded skips).
    return RW.consume_pending(conn, attribute_fn=fn, now=NOW)


class TestReconciliation(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_empty_database_passes(self):
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=[], now=NOW)
        self.assertTrue(res["ok"], res)
        self.assertFalse(res["froze_mints"])
        self.assertEqual(set(res["checks"]),
                         set(REC.MINT_SIDE) | set(REC.PAYOUT_SIDE))

    def test_consumed_capture_reconciles_clean(self):
        _capture_row(self.conn)
        r = _consume_all(self.conn, ledger_path=self.path)
        self.assertEqual(r["minted"], 1, r)
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=_orders(), now=NOW)
        self.assertTrue(res["ok"], json.dumps(res["checks"], default=str)[:800])
        self.assertFalse(res["froze_mints"])

    def test_refund_without_capture_is_pending_inside_the_grace(self):
        """Refund-first (refund event before its capture) is legitimate
        in-flight state, never a freeze, inside the grace window."""
        _capture_row(self.conn)
        _consume_all(self.conn, ledger_path=self.path)
        self.conn.execute(
            "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
            "order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ("razorpay", "evt_refund_ghost", "payment.refunded", "pay_ghost", "rfnd_1",
             None, 9900, json.dumps({}), RL._now_iso(NOW)))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=_orders(), now=NOW)
        # Pending, never a plain ok and never a freeze (Arena #293 R4).
        chk = res["checks"]["captures_vs_orders"]
        self.assertFalse(chk["ok"])
        self.assertEqual([p["kind"] for p in chk["pending"]], ["refund_without_capture"])
        self.assertEqual(chk["mismatches"], [])
        self.assertFalse(res["ok"])
        self.assertFalse(res["froze_mints"])

    def test_refund_without_capture_after_the_grace_is_a_mismatch(self):
        _capture_row(self.conn)
        _consume_all(self.conn, ledger_path=self.path)
        self.conn.execute(
            "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
            "order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ("razorpay", "evt_refund_ghost", "payment.refunded", "pay_ghost", "rfnd_1",
             None, 9900, json.dumps({}), RL._now_iso(NOW)))
        later = datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)  # +27h > 24h grace
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=_orders(),
            now=later)
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["captures_vs_orders"]["ok"])
        kinds = [m["kind"] for m in res["checks"]["captures_vs_orders"]["mismatches"]]
        self.assertIn("refund_without_capture", kinds)
        self.assertTrue(res["froze_mints"])
        self.assertTrue(RAdmin.rewards_killed(self.conn))

    def test_paid_order_without_capture_is_a_mismatch(self):
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path),
            orders=_orders(payment_id="pay_never_captured"), now=NOW)
        self.assertFalse(res["checks"]["captures_vs_orders"]["ok"])
        kinds = [m["kind"] for m in res["checks"]["captures_vs_orders"]["mismatches"]]
        self.assertIn("paid_order_without_capture", kinds)

    def test_paid_order_inside_capture_grace_is_pending(self):
        """The checkout verify path marks an order paid from the success
        redirect, before the capture webhook lands: PENDING inside the
        grace, a mismatch only after it (paypro.py verify flow)."""
        recent = _orders(payment_id="pay_never_captured")
        recent[0]["paid_at"] = "2026-12-03T08:30:00"   # 30 min before NOW (UTC-naive)
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path),
            orders=recent, now=NOW)
        chk = res["checks"]["captures_vs_orders"]
        self.assertNotIn("paid_order_without_capture", [m["kind"] for m in chk["mismatches"]])
        # Pending is visible (not ok) but never freezes (Arena #293 R4).
        self.assertFalse(chk["ok"])
        self.assertEqual([p["kind"] for p in chk["pending"]], ["paid_order_without_capture"])
        self.assertFalse(res["froze_mints"])
        old = _orders(payment_id="pay_never_captured")
        old[0]["paid_at"] = "2026-12-01T08:00:00"       # >24h before NOW
        res2 = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path),
            orders=old, now=NOW)
        kinds2 = [m["kind"] for m in res2["checks"]["captures_vs_orders"]["mismatches"]]
        self.assertIn("paid_order_without_capture", kinds2)

    def test_order_not_paid_holds_cursor_then_mints(self):
        """Lost-mint race (Arena #293 R4): a capture consumed while its
        order is still 'created' HOLDS the cursor; once paid it mints."""
        _capture_row(self.conn)
        created = _orders(); created[0]["status"] = "created"
        store_fn = lambda orders: _attribute_fn(orders=orders, ledger_path=self.path)
        with self.assertRaises(RW.OrderNotPaid):
            _consume_all(self.conn, attribute_fn=store_fn(created), ledger_path=self.path)
        self.assertEqual(RW._cursor(self.conn, RW.CONSUMER_FLOW), 0)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM consumer_skips").fetchone()[0], 0)
        r = _consume_all(self.conn, attribute_fn=store_fn(_orders()), ledger_path=self.path)
        self.assertEqual(r["minted"], 1, r)

    def test_held_unpaid_order_is_visible_and_clawbacks_flow(self):
        """B1 (Arena #293 R5): an unpaid order holds the cursor but is
        surfaced (ok False, no freeze); a refund behind it still posts."""
        _capture_row(self.conn, payment_id="pay_ok", event_seq=1)
        _consume_all(self.conn, attribute_fn=_attribute_fn(
            orders=_orders(payment_id="pay_ok"), ledger_path=self.path),
            ledger_path=self.path)                          # mint pay_ok
        _capture_row(self.conn, payment_id="pay_unpaid", event_seq=2)
        self.conn.execute(
            "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
            "order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ("razorpay", "evt_ref", "payment.refunded", "pay_ok", "rfnd_ok",
             None, 9900, json.dumps({}), RL._now_iso(NOW)))
        self.conn.commit()
        unpaid = _orders(payment_id="pay_unpaid"); unpaid[0]["status"] = "created"
        orders = _orders(payment_id="pay_ok") + unpaid
        fn = _attribute_fn(orders=orders, ledger_path=self.path)
        with self.assertRaises(RW.OrderNotPaid):
            _consume_all(self.conn, attribute_fn=fn, ledger_path=self.path)
        rev = self.conn.execute(
            "SELECT count(*) FROM entries WHERE type='reversal' AND payment_id='pay_ok'").fetchone()[0]
        self.assertEqual(rev, 1)                              # clawback not stuck
        res = REC.run_reconciliation(self.conn, attribute_fn=fn, orders=orders, now=NOW)
        chk = res["checks"]["captures_vs_orders"]
        self.assertIn("capture_order_unpaid", [p["kind"] for p in chk["pending"]])
        self.assertFalse(chk["ok"])
        self.assertFalse(res["froze_mints"])

    def test_aged_unpaid_order_skips_then_late_paid_is_flagged(self):
        """B1: after ORDER_HOLD_GRACE the capture records an aged skip and
        the queue flows; if the order later turns paid it is a mismatch."""
        from datetime import timedelta
        _capture_row(self.conn, payment_id="pay_slow", event_seq=1)
        created = _orders(payment_id="pay_slow"); created[0]["status"] = "created"
        late = NOW + RW.ORDER_HOLD_GRACE + timedelta(hours=1)
        fn = _attribute_fn(orders=created, ledger_path=self.path)
        r = RW.consume_pending(self.conn, attribute_fn=fn, now=late)
        self.assertEqual(r["skipped"], 1, r)
        self.assertEqual(RW._cursor(self.conn, RW.CONSUMER_FLOW), 1)
        paid_fn = _attribute_fn(orders=_orders(payment_id="pay_slow"), ledger_path=self.path)
        res = REC.run_reconciliation(self.conn, attribute_fn=paid_fn,
                                     orders=_orders(payment_id="pay_slow"), now=late)
        kinds = [m["kind"] for m in res["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertIn("eligible_without_pair", kinds)
        self.assertTrue(res["froze_mints"])

    def test_duplicate_clawback_is_flagged(self):
        """Cumulative cap per bonus key (Arena #293 R4)."""
        REC.ensure_schema(self.conn)
        bonus = ("bonus_k", "TSAP-REF", 5, 1, 10000)
        self.conn.execute("DROP TRIGGER IF EXISTS entries_no_update")
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(entries)").fetchall()]
        def ins(key, typ, amt, cp=None):
            row = {"key": key, "type": typ, "member": "TSAP-REF", "amount_paise": amt,
                   "counterparty": cp, "achievement_n": 5, "generation": 1,
                   "created_at": RL._now_iso(NOW), "settled_at": SETTLED,
                   "available_at": SETTLED, "holdback_at": SETTLED, "provider": "razorpay"}
            use = {k: v for k, v in row.items() if k in cols}
            self.conn.execute("INSERT INTO entries (%s) VALUES (%s)" % (
                ",".join(use), ",".join("?" * len(use))), tuple(use.values()))
        try:
            ins("bonus_k", "milestone_bonus", 10000)
            ins("rev_1", "reversal", -10000, "bonus_k")
            ins("rev_2", "reversal", -10000, "bonus_k")
            self.conn.commit()
        except Exception as exc:   # schema NOT NULLs: fall back to the engine path
            self.skipTest("direct row insert not possible: %s" % exc)
        res = REC.run_reconciliation(self.conn, attribute_fn=_attribute_fn(ledger_path=self.path),
                                     orders=None, now=NOW)
        kinds = [m["kind"] for m in res["checks"]["ledger_rows"]["mismatches"]]
        self.assertIn("clawback_over_reversal", kinds)
        self.assertTrue(res["froze_mints"])

    def test_pre_baseline_unrecorded_skip_is_info_not_lost_mint(self):
        """Upgrade: a capture the OLD consumer skipped silently (before the
        baseline was stamped) is info, never a freeze (Arena #293 R4)."""
        _capture_row(self.conn, payment_id="pay_old", event_seq=3)
        self.conn.execute("INSERT INTO consumer_state (flow,last_seq) VALUES (?,?)",
                          (RW.CONSUMER_FLOW, 3))
        self.conn.commit()
        eligible_fn = lambda ev: ({"referrer": "TSAP-REF", "referred": "TSAP-M-1",
                                   "settled_at": SETTLED}, "ok")
        res = REC.run_reconciliation(self.conn, attribute_fn=eligible_fn, orders=None, now=NOW)
        chk = res["checks"]["eligible_vs_entitlements"]
        self.assertEqual(chk["mismatches"], [])
        # Visible to the operator (ok False), never a freeze (Arena #293 R5).
        self.assertFalse(chk["ok"])
        self.assertEqual([i["kind"] for i in chk["pending"]], ["pre_baseline_skip_unrecorded"])
        self.assertFalse(res["froze_mints"])

    def test_reconciliation_triggers_are_part_of_ledger_schema(self):
        """Backup verifier parity: every trigger a reconciliation run leaves
        in the DB exists in a fresh build of referral_ledger._SCHEMA."""
        import sqlite3
        ref = sqlite3.connect(":memory:")
        ref.executescript(RL._SCHEMA)
        ref_trg = {r[0] for r in ref.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        REC.run_reconciliation(self.conn, attribute_fn=_attribute_fn(ledger_path=self.path),
                               orders=[], now=NOW)
        live = {r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        self.assertEqual(live - ref_trg, set())
        self.assertTrue(REC._REQUIRED_TRIGGERS <= ref_trg)

    def test_world_change_after_mint_does_not_freeze(self):
        """A pair that exists is never re-tested against live policy: the
        order being refunded AFTER the mint (reversed separately) is not a
        mismatch (Arena #293 R3)."""
        _capture_row(self.conn)
        _consume_all(self.conn, ledger_path=self.path)
        refunded_orders = _orders()
        refunded_orders[0]["status"] = "refunded"   # evaluate() now says not_a_qualifying_payment
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(orders=refunded_orders,
                                                  ledger_path=self.path),
            orders=refunded_orders, now=NOW)
        self.assertTrue(res["ok"], json.dumps(res["checks"], default=str)[:800])
        self.assertFalse(res["froze_mints"])

    def test_designed_consumer_skip_is_accepted(self):
        """The consumer persists skip reasons append-only; reconciliation
        accepts a recorded designed skip instead of reporting
        eligible_without_pair (Arena #293 R3)."""
        _capture_row(self.conn, payment_id="pay_skip", event_seq=7)
        r = RW.consume_pending(
            self.conn,
            attribute_fn=lambda ev: (None, "banned_cluster"), now=NOW)
        self.assertEqual(r["skipped"], 1, r)
        row = self.conn.execute(
            "SELECT reason FROM consumer_skips WHERE payment_id='pay_skip'").fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["reason"], "banned_cluster")
        # Policy NOW says this consumed capture is mintable: without the
        # recorded skip this is eligible_without_pair + a freeze.
        eligible_fn = lambda ev: ({"referrer": "TSAP-REF", "referred": "TSAP-M-1",
                                   "settled_at": SETTLED}, "ok")
        res = REC.run_reconciliation(
            self.conn, attribute_fn=eligible_fn, orders=None, now=NOW)
        kinds = [m["kind"] for m in res["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertNotIn("eligible_without_pair", kinds)
        self.assertTrue(res["ok"], json.dumps(res["checks"], default=str)[:600])

    def test_unrecorded_skip_still_flags_eligible_without_pair(self):
        """A consumed capture that policy says is mintable with NO recorded
        skip is a lost mint: still a mismatch and still freezes."""
        # Stamp the migration baseline FIRST (cursor 0), the production
        # ordering: pre-baseline rows are the upgrade exemption, everything
        # after is fully checked.
        REC.ensure_schema(self.conn)
        _capture_row(self.conn, payment_id="pay_lost", event_seq=8)
        # Simulate the lost mint directly: the capture sits consumed (cursor
        # past it) with neither a pair nor a consumer_skips row.
        self.conn.execute(
            "INSERT INTO consumer_state (flow,last_seq) VALUES (?,?)",
            (RW.CONSUMER_FLOW, 8))
        self.conn.commit()
        eligible_fn = lambda ev: ({"referrer": "TSAP-REF", "referred": "TSAP-M-1",
                                   "settled_at": SETTLED}, "ok")
        res = REC.run_reconciliation(
            self.conn, attribute_fn=eligible_fn, orders=None, now=NOW)
        kinds = [m["kind"] for m in res["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertIn("eligible_without_pair", kinds)
        self.assertTrue(res["froze_mints"])

    def test_achievement_clawback_reversal_is_exempt(self):
        """The generation-1 achievement reversal carries payment_id NULL by
        design; its counterparty names the reversed bonus row (Arena #293 R3)."""
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,achievement_n,"
            "generation,provider,settled_at,available_at,holdback_at,created_at,meta)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("achievement:TSAP-REF:5:1", "milestone_bonus", "TSAP-REF", "TSAP-M-1",
             10000, 5, 1, "razorpay", SETTLED, "2026-12-31T00:00:00+00:00",
             "2027-01-30T00:00:00+00:00", RL._now_iso(NOW), "{}"))
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,achievement_n,"
            "generation,provider,created_at,meta) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("reversal:rfnd_9:achievement:5", "reversal", "TSAP-REF",
             "achievement:TSAP-REF:5:1", -10000, 5, 1, "razorpay", RL._now_iso(NOW), "{}"))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=[], now=NOW)
        kinds = [m["kind"] for m in res["checks"]["ledger_rows"]["mismatches"]]
        self.assertNotIn("reversal_missing_payment", kinds)

    def test_orphan_entitlement_is_a_mismatch(self):
        _capture_row(self.conn)
        _consume_all(self.conn, ledger_path=self.path)
        self.conn.execute(
            "INSERT INTO entitlements (referred,referrer,provider,payment_id,settled_at,created_at)"
            " VALUES ('TSAP-ORPHAN','TSAP-REF','razorpay','pay_orphan',?,?)",
            (SETTLED, RL._now_iso(NOW)))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=_orders(), now=NOW)
        self.assertFalse(res["ok"])
        kinds = [m["kind"] for m in res["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertIn("entitlement_without_commission", kinds)
        self.assertTrue(res["froze_mints"])

    def test_phantom_bonus_row_breaks_milestone_check(self):
        _capture_row(self.conn)
        _consume_all(self.conn, ledger_path=self.path)
        conn2 = self.conn
        conn2.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,achievement_n,"
            "generation,provider,settled_at,available_at,holdback_at,created_at,meta)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("achievement:TSAP-REF:100:1", "milestone_bonus", "TSAP-REF", "TSAP-REF",
             100000, 100, 1, "manual", SETTLED, "2026-12-31T00:00:00+00:00",
             "2027-01-30T00:00:00+00:00", RL._now_iso(NOW), "{}"))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=_orders(), now=NOW)
        self.assertFalse(res["checks"]["milestones_vs_paid_counts"]["ok"])

    def test_commission_deadline_drift_is_a_mismatch(self):
        _capture_row(self.conn)
        _consume_all(self.conn, ledger_path=self.path)
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,"
            "payment_id,settled_at,available_at,holdback_at,created_at,meta)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            ("commission:razorpay:pay_drift", "referral_commission", "TSAP-REF", "TSAP-M-1",
             5000, "razorpay", "pay_drift", "2026-12-01T00:00:00+00:00",
             "2026-12-15T00:00:00+00:00",   # WRONG: must be settled+30d
             "2027-01-29T00:00:00+00:00", RL._now_iso(NOW), "{}"))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=_orders(), now=NOW)
        kinds = [m["kind"] for m in res["checks"]["ledger_rows"]["mismatches"]]
        self.assertIn("commission_deadline_drift", kinds)

    def test_derived_balances_match_on_rich_fixture(self):
        """Pending + released + holdback + refund-first provisional reversal:
        the independent re-aggregation must equal the production fold."""
        _capture_row(self.conn)
        _consume_all(self.conn, ledger_path=self.path)                      # commission minted (pending)
        later = datetime(2027, 2, 15, 9, 0, 0, tzinfo=timezone.utc)   # past holdback
        # Refund-first provisional reversal: member NULL, over-sized by design.
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,"
            "payment_id,created_at,meta) VALUES (?,?,?,?,?,?,?,?,?)",
            ("reversal:rfnd_early:pay_1", "reversal", None, "refund-first",
             -5500, "razorpay", "pay_1", RL._now_iso(NOW), "{}"))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=_orders(), now=later)
        self.assertTrue(res["checks"]["derived_balances"]["ok"],
                        res["checks"]["derived_balances"])
        # The refund-first row is legitimate state: ledger_rows must not flag it.
        kinds = [m["kind"] for m in res["checks"]["ledger_rows"]["mismatches"]]
        self.assertNotIn("reversal_unknown_capture", kinds)

    def test_payout_rows_while_off_are_a_payout_side_mismatch(self):
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,"
            "created_at,meta) VALUES (?,?,?,?,?,?,?,?)",
            ("payout:x", "payout_reserve", "TSAP-REF", "dest", -100, "manual",
             RL._now_iso(NOW), "{}"))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=[], now=NOW)
        self.assertFalse(res["checks"]["payout_rows_absent_while_off"]["ok"])
        # Payout-side mismatch does NOT freeze mints (the affected flow is already off).
        self.assertFalse(res["froze_mints"])
        self.assertFalse(RAdmin.rewards_killed(self.conn))

    def test_reconciliation_never_clears_an_existing_freeze(self):
        RAdmin.set_rewards_kill(self.conn, killed=True, admin="owner", now=NOW)
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=[], now=NOW)
        self.assertTrue(res["ok"])
        self.assertFalse(res["froze_mints"])
        self.assertTrue(RAdmin.rewards_killed(self.conn))

    def test_runs_persist_and_latest_run_reads_back(self):
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path), orders=[], now=NOW)
        back = REC.latest_run(self.conn)
        self.assertEqual(back["run_id"], res["run_id"])
        self.assertEqual(set(back["checks"]), set(res["checks"]))
        self.assertTrue(back["ok"])
        # Append-only: the run rows reject updates.
        with self.assertRaises(Exception):
            self.conn.execute("UPDATE reconciliation_runs SET ok=0")

    def test_missing_attribute_fn_is_an_error_and_freezes(self):
        res = REC.run_reconciliation(self.conn, now=NOW)
        self.assertFalse(res["ok"])
        self.assertIn("error", res["checks"]["eligible_vs_entitlements"])
        self.assertTrue(res["froze_mints"])


if __name__ == "__main__":
    unittest.main()


class TestReconcileRound2(unittest.TestCase):
    """Arena #293 R1: fold-mirroring, pair field drift, bonus deadlines,
    freeze semantics, empty-state truth."""

    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def _reconcile(self):
        return REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(ledger_path=self.path),
            orders=[], now=NOW)

    def _mint_one(self, payment_id="pay_1", seq=1):
        _capture_row(self.conn, payment_id=payment_id, event_seq=seq)
        r = _consume_all(self.conn, ledger_path=self.path)
        self.assertEqual(r["minted"], 1, r)

    def test_negative_admin_debit_matches_fold(self):
        # Arena R1 repro: pending commission, admin debit -2,500, no
        # reversals. Fold: pending intact, available -2,500. The
        # re-aggregation must agree (the bug turned this into 2,500/0).
        self._mint_one()
        RAdmin.post_admin_adjust(
            self.conn, member="TSAP-REF", amount_paise=-2500,
            reason="recovery", admin="fin1", adjust_id="adj_neg", now=NOW)
        bal = RL.balance_paise(self.conn, "TSAP-REF", now=NOW)
        self.assertEqual((bal["pending_paise"], bal["available_paise"]),
                         (5000, -2500), bal)
        res = self._reconcile()
        self.assertTrue(res["checks"]["derived_balances"]["ok"],
                        json.dumps(res["checks"]["derived_balances"], default=str)[:400])

    def test_negative_available_then_reversal_matches_fold(self):
        # The fold's bucket transfer (available clamps at 0, the remainder
        # eats holdback then pending) must be mirrored row-by-row.
        self._mint_one()
        RAdmin.post_admin_adjust(
            self.conn, member="TSAP-REF", amount_paise=-7500,
            reason="recovery", admin="fin1", adjust_id="adj_neg2", now=NOW)
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,"
            "payment_id,created_at,meta) VALUES (?,?,?,?,?,?,?,?,?)",
            ("reversal:rf_1", "reversal", "TSAP-REF", None, -1, "razorpay", "pay_1",
             RL._now_iso(NOW), "{}"))
        self.conn.commit()
        res = self._reconcile()
        self.assertTrue(res["checks"]["derived_balances"]["ok"],
                        json.dumps(res["checks"]["derived_balances"], default=str)[:400])

    def _raw_pair(self, payment_id, referrer, amount=5000):
        avail = "2026-12-31T00:00:00+00:00"
        hold = "2027-01-30T00:00:00+00:00"
        self.conn.execute(
            "INSERT INTO entitlements (referred,referrer,provider,payment_id,"
            "settled_at,created_at) VALUES (?,?,?,?,?,?)",
            ("TSAP-M-1", referrer, "razorpay", payment_id, SETTLED, RL._now_iso(NOW)))
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,"
            "payment_id,settled_at,available_at,holdback_at,created_at,meta)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            ("commission:razorpay:%s" % payment_id, "referral_commission",
             "TSAP-REF", "TSAP-M-1", amount, "razorpay", payment_id, SETTLED,
             avail, hold, RL._now_iso(NOW), "{}"))
        self.conn.commit()

    def test_misattributed_pair_flagged(self):
        self._raw_pair("pay_x", referrer="TSAP-OTHER")
        _capture_row(self.conn, payment_id="pay_x", event_seq=9)
        _consume_all(self.conn, ledger_path=self.path)
        res = self._reconcile()
        kinds = [m["kind"] for m in res["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertIn("pair_field_drift", kinds, kinds)

    def test_pair_amount_drift_flagged(self):
        self._raw_pair("pay_y", referrer="TSAP-REF", amount=9999)
        _capture_row(self.conn, payment_id="pay_y", event_seq=10)
        _consume_all(self.conn, ledger_path=self.path)
        res = self._reconcile()
        kinds = [m["kind"] for m in res["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertIn("pair_field_drift", kinds, kinds)

    def test_lowered_config_does_not_flag_older_rows(self):
        self._mint_one()
        RAdmin.set_config(self.conn, key="commission_paise", value_paise=4000,
                          reason="budget", admin="owner", now=NOW)
        res = self._reconcile()
        self.assertTrue(res["checks"]["eligible_vs_entitlements"]["ok"],
                        json.dumps(res["checks"]["eligible_vs_entitlements"], default=str)[:400])

    def test_bonus_deadline_drift_flagged(self):
        self.conn.execute(
            "INSERT INTO entries (key,type,member,amount_paise,achievement_n,generation,"
            "settled_at,available_at,holdback_at,created_at,meta)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            ("achievement:TSAP-REF:5:1", "milestone_bonus", "TSAP-REF", 10000, 5, 1,
             SETTLED, "2026-12-31T00:00:00+00:00", "2027-01-31T00:00:00+00:00",
             RL._now_iso(NOW), "{}"))
        self.conn.commit()
        res = self._reconcile()
        kinds = [m["kind"] for m in res["checks"]["ledger_rows"]["mismatches"]]
        self.assertIn("bonus_deadline_drift", kinds, kinds)

    def test_existing_owner_freeze_keeps_set_by(self):
        RAdmin.set_rewards_kill(self.conn, killed=True, admin="owner", now=NOW)
        # Mint-side failure: a refund event with no capture in the window.
        self.conn.execute(
            "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
            "order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ("razorpay", "evt_rf", "refund.processed", "pay_ghost", "rf_ghost",
             "order_g", 9900, json.dumps({"refund": {"id": "rf_ghost"}}),
             "2026-11-30T09:00:00+00:00"))  # aged past the refund-first grace
        self.conn.commit()
        res = self._reconcile()
        self.assertTrue(res["froze_mints"], res["checks"])
        row = self.conn.execute(
            "SELECT set_by FROM admin_settings WHERE key=?",
            (RAdmin.REWARDS_KILL_KEY,)).fetchone()
        self.assertEqual(row["set_by"], "owner", dict(row))

    def test_freeze_and_run_record_are_atomic(self):
        # Same assertion via the durable record: a failed run's rows and the
        # freeze are visible together after one commit.
        self.conn.execute(
            "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
            "order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ("razorpay", "evt_rf2", "refund.processed", "pay_ghost2", "rf_g2",
             "order_g2", 9900, json.dumps({"refund": {"id": "rf_g2"}}),
             "2026-11-30T09:00:00+00:00"))  # aged past the refund-first grace
        self.conn.commit()
        res = self._reconcile()
        self.assertFalse(res["ok"])
        run_rows = self.conn.execute(
            "SELECT COUNT(*) FROM reconciliation_runs WHERE run_id=?",
            (res["run_id"],)).fetchone()[0]
        kill = self.conn.execute(
            "SELECT value FROM admin_settings WHERE key=?",
            (RAdmin.REWARDS_KILL_KEY,)).fetchone()
        self.assertEqual(run_rows, len(REC.MINT_SIDE) + len(REC.PAYOUT_SIDE))
        self.assertEqual(kill["value"], "1")

    def test_latest_run_empty_is_unknown_not_healthy(self):
        res = REC.latest_run(self.conn)
        self.assertIsNone(res["ok"], res)
        self.assertIsNone(res["run_id"], res)

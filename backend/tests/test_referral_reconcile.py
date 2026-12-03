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


def _attribute_fn(users=None, orders=None):
    store = RB.LiveStore(users or _users(), orders or _orders(), [])
    return RA.make_attribute_fn(store, now=NOW)


def _capture_row(conn, payment_id="pay_1", event_seq=1):
    """Insert a capture event into the inbox (raw insert: receive path is
    covered by the webhook suite; reconciliation reads rows)."""
    pid = payment_id
    conn.execute(
        "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
        "order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
        ("razorpay", "evt_%d" % event_seq, "payment.captured", pid, None,
         "order_1", 9900, json.dumps({"payment": {"id": pid}}), RL._now_iso(NOW)))


def _consume_all(conn, attribute_fn=None):
    return RW.consume_pending(conn, attribute_fn=attribute_fn or _attribute_fn(), now=NOW)


class TestReconciliation(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_empty_database_passes(self):
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=[], now=NOW)
        self.assertTrue(res["ok"], res)
        self.assertFalse(res["froze_mints"])
        self.assertEqual(set(res["checks"]),
                         set(REC.MINT_SIDE) | set(REC.PAYOUT_SIDE))

    def test_consumed_capture_reconciles_clean(self):
        _capture_row(self.conn)
        r = _consume_all(self.conn)
        self.assertEqual(r["minted"], 1, r)
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=_orders(), now=NOW)
        self.assertTrue(res["ok"], json.dumps(res["checks"], default=str)[:800])
        self.assertFalse(res["froze_mints"])

    def test_refund_without_capture_is_a_mismatch_and_freezes_mints(self):
        _capture_row(self.conn)
        _consume_all(self.conn)
        self.conn.execute(
            "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
            "order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
            ("razorpay", "evt_refund_ghost", "payment.refunded", "pay_ghost", "rfnd_1",
             None, 9900, json.dumps({}), RL._now_iso(NOW)))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=_orders(), now=NOW)
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["captures_vs_orders"]["ok"])
        self.assertTrue(res["froze_mints"])
        self.assertTrue(RAdmin.rewards_killed(self.conn))

    def test_paid_order_without_capture_is_a_mismatch(self):
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(),
            orders=_orders(payment_id="pay_never_captured"), now=NOW)
        self.assertFalse(res["checks"]["captures_vs_orders"]["ok"])
        kinds = [m["kind"] for m in res["checks"]["captures_vs_orders"]["mismatches"]]
        self.assertIn("paid_order_without_capture", kinds)

    def test_orphan_entitlement_is_a_mismatch(self):
        _capture_row(self.conn)
        _consume_all(self.conn)
        self.conn.execute(
            "INSERT INTO entitlements (referred,referrer,provider,payment_id,settled_at,created_at)"
            " VALUES ('TSAP-ORPHAN','TSAP-REF','razorpay','pay_orphan',?,?)",
            (SETTLED, RL._now_iso(NOW)))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=_orders(), now=NOW)
        self.assertFalse(res["ok"])
        kinds = [m["kind"] for m in res["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertIn("entitlement_without_commission", kinds)
        self.assertTrue(res["froze_mints"])

    def test_phantom_bonus_row_breaks_milestone_check(self):
        _capture_row(self.conn)
        _consume_all(self.conn)
        conn2 = self.conn
        conn2.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,achievement_n,"
            "generation,provider,settled_at,available_at,holdback_at,created_at,meta)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("achievement:TSAP-REF:100:1", "milestone_bonus", "TSAP-REF", "TSAP-REF",
             100000, 100, 1, "manual", SETTLED, "2026-12-31T00:00:00+00:00",
             "2027-01-30T00:00:00+00:00", RL._now_iso(NOW), "{}"))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=_orders(), now=NOW)
        self.assertFalse(res["checks"]["milestones_vs_paid_counts"]["ok"])

    def test_commission_deadline_drift_is_a_mismatch(self):
        _capture_row(self.conn)
        _consume_all(self.conn)
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,"
            "payment_id,settled_at,available_at,holdback_at,created_at,meta)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            ("commission:razorpay:pay_drift", "referral_commission", "TSAP-REF", "TSAP-M-1",
             5000, "razorpay", "pay_drift", "2026-12-01T00:00:00+00:00",
             "2026-12-15T00:00:00+00:00",   # WRONG: must be settled+30d
             "2027-01-29T00:00:00+00:00", RL._now_iso(NOW), "{}"))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=_orders(), now=NOW)
        kinds = [m["kind"] for m in res["checks"]["ledger_rows"]["mismatches"]]
        self.assertIn("commission_deadline_drift", kinds)

    def test_derived_balances_match_on_rich_fixture(self):
        """Pending + released + holdback + refund-first provisional reversal:
        the independent re-aggregation must equal the production fold."""
        _capture_row(self.conn)
        _consume_all(self.conn)                      # commission minted (pending)
        later = datetime(2027, 2, 15, 9, 0, 0, tzinfo=timezone.utc)   # past holdback
        # Refund-first provisional reversal: member NULL, over-sized by design.
        self.conn.execute(
            "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,"
            "payment_id,created_at,meta) VALUES (?,?,?,?,?,?,?,?,?)",
            ("reversal:rfnd_early:pay_1", "reversal", None, "refund-first",
             -5500, "razorpay", "pay_1", RL._now_iso(NOW), "{}"))
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=_orders(), now=later)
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
            self.conn, attribute_fn=_attribute_fn(), orders=[], now=NOW)
        self.assertFalse(res["checks"]["payout_rows_absent_while_off"]["ok"])
        # Payout-side mismatch does NOT freeze mints (the affected flow is already off).
        self.assertFalse(res["froze_mints"])
        self.assertFalse(RAdmin.rewards_killed(self.conn))

    def test_reconciliation_never_clears_an_existing_freeze(self):
        RAdmin.set_rewards_kill(self.conn, killed=True, admin="owner", now=NOW)
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=[], now=NOW)
        self.assertTrue(res["ok"])
        self.assertFalse(res["froze_mints"])
        self.assertTrue(RAdmin.rewards_killed(self.conn))

    def test_runs_persist_and_latest_run_reads_back(self):
        res = REC.run_reconciliation(
            self.conn, attribute_fn=_attribute_fn(), orders=[], now=NOW)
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

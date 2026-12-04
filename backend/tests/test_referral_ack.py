"""Step 12b: append-only acknowledgement of PENDING reconciliation items."""
import os, sys, sqlite3, unittest
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import referral_reconcile as REC
import referral_webhook as RW
from test_referral_reconcile import NOW, _attribute_fn, _capture_row, _orders, fresh_conn

ACK_KINDS = REC.ACKABLE_KINDS
LATE = NOW + RW.ORDER_HOLD_GRACE + timedelta(hours=1)


class TestAck(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close(); os.unlink(self.path)

    def _unpaid_pending(self):
        _capture_row(self.conn, payment_id="pay_u", event_seq=1)
        o = _orders(payment_id="pay_u"); o[0]["status"] = "created"
        fn = _attribute_fn(orders=o, ledger_path=self.path)
        with self.assertRaises(RW.OrderNotPaid):
            RW.consume_pending(self.conn, attribute_fn=fn, now=NOW)  # held, not aged
        return o, fn

    def _run(self, o, fn):
        return REC.run_reconciliation(self.conn, attribute_fn=fn, orders=o, now=NOW)

    def test_acked_pending_goes_non_red_but_stays_visible(self):
        o, fn = self._unpaid_pending()
        r = self._run(o, fn)
        c = r["checks"]["captures_vs_orders"]
        self.assertFalse(c["ok"]); self.assertTrue(c["pending"])
        self.assertFalse(r["froze_mints"])
        a = REC.acknowledge_pending(self.conn, kind="capture_order_unpaid",
                                    payment_id="pay_u", admin="owner", note="abandoned",
                                    attribute_fn=fn, orders=o, now=NOW)
        self.assertEqual(a["reason"], "acked")
        c = self._run(o, fn)["checks"]["captures_vs_orders"]
        self.assertTrue(c["ok"]); self.assertEqual(c["pending"], [])
        self.assertEqual([i["payment_id"] for i in c["acked"]], ["pay_u"])

    def test_ack_is_idempotent_and_append_only(self):
        o, fn = self._unpaid_pending()
        kw = dict(kind="capture_order_unpaid", payment_id="pay_u", admin="owner",
                  attribute_fn=fn, orders=o, now=NOW)
        REC.acknowledge_pending(self.conn, **kw)
        self.assertEqual(REC.acknowledge_pending(self.conn, **kw)["reason"], "already_acked")
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE reconcile_acks SET note='x'")
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("DELETE FROM reconcile_acks")

    def test_mismatch_kinds_cannot_be_acked(self):
        o, fn = self._unpaid_pending()
        for k in ("eligible_without_pair", "capture_unknown_order", "bogus", None):
            self.assertEqual(REC.acknowledge_pending(
                self.conn, kind=k, payment_id="pay_u", admin="o",
                attribute_fn=fn, orders=o)["reason"], "not_ackable")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM reconcile_acks").fetchone()[0], 0)

    def test_ack_never_hides_a_mismatch_for_the_same_payment(self):
        # aged then paid late: eligible_without_pair is a MISMATCH; an ack row
        # of the pending kind for that payment must not clear it or the freeze.
        _capture_row(self.conn, payment_id="pay_s", event_seq=1)
        o = _orders(payment_id="pay_s"); o[0]["status"] = "created"
        RW.consume_pending(self.conn, attribute_fn=_attribute_fn(orders=o, ledger_path=self.path), now=LATE)
        paid = _orders(payment_id="pay_s")
        # a mismatch (late-paid aged capture) is not pending: ack refused
        for k in ACK_KINDS:
            self.assertEqual(REC.acknowledge_pending(
                self.conn, kind=k, payment_id="pay_s", admin="o", now=LATE,
                attribute_fn=_attribute_fn(orders=paid, ledger_path=self.path),
                orders=paid)["reason"], "not_pending")
        r = REC.run_reconciliation(self.conn, attribute_fn=_attribute_fn(orders=paid, ledger_path=self.path),
                                   orders=paid, now=LATE)
        kinds = [m["kind"] for m in r["checks"]["eligible_vs_entitlements"]["mismatches"]]
        self.assertIn("eligible_without_pair", kinds)
        self.assertTrue(r["froze_mints"])

    def test_cannot_pre_ack_an_item_that_turns_pending_later(self):
        # capture whose order is PAID now: nothing pending, ack refused ...
        _capture_row(self.conn, payment_id="pay_f", event_seq=1)
        paid = _orders(payment_id="pay_f")
        fn = _attribute_fn(orders=paid, ledger_path=self.path)
        self.assertEqual(REC.acknowledge_pending(
            self.conn, kind="capture_order_unpaid", payment_id="pay_f", admin="o",
            attribute_fn=fn, orders=paid, now=NOW)["reason"], "not_pending")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM reconcile_acks").fetchone()[0], 0)
        # ... so when the order later shows unpaid the item is pending, not acked
        unpaid = _orders(payment_id="pay_f"); unpaid[0]["status"] = "created"
        c = REC.run_reconciliation(self.conn, attribute_fn=fn, orders=unpaid,
                                   now=NOW)["checks"]["captures_vs_orders"]
        self.assertTrue(c["pending"]); self.assertNotIn("acked", c)

    def test_pre_baseline_pending_can_be_acked(self):
        _capture_row(self.conn, payment_id="pay_b", event_seq=3)
        self.conn.execute("INSERT INTO consumer_state (flow,last_seq) VALUES (?,?)", (RW.CONSUMER_FLOW, 3))
        self.conn.commit(); RW.ensure_skip_schema(self.conn)
        fn = lambda ev: ({"referrer": "TSAP-REF", "referred": "TSAP-M-1"}, "ok")
        r = REC.run_reconciliation(self.conn, attribute_fn=fn, orders=_orders(payment_id="pay_b"), now=NOW)
        self.assertTrue(r["checks"]["eligible_vs_entitlements"]["pending"])
        self.assertEqual(REC.acknowledge_pending(
            self.conn, kind="pre_baseline_skip_unrecorded", payment_id="pay_b", admin="o",
            attribute_fn=fn, orders=_orders(payment_id="pay_b"), now=NOW)["reason"], "acked")
        r = REC.run_reconciliation(self.conn, attribute_fn=fn, orders=_orders(payment_id="pay_b"), now=NOW)
        c = r["checks"]["eligible_vs_entitlements"]
        self.assertEqual(c["pending"], []); self.assertEqual(len(c["acked"]), 1)

    def test_missing_attribute_fn_fails_closed(self):
        _capture_row(self.conn, payment_id="pay_g", event_seq=1)
        self.conn.execute("INSERT INTO consumer_state (flow,last_seq) VALUES (?,?)", (RW.CONSUMER_FLOW, 1))
        self.conn.commit(); RW.ensure_skip_schema(self.conn)
        self.assertEqual(REC.acknowledge_pending(
            self.conn, kind="pre_baseline_skip_unrecorded", payment_id="pay_g", admin="o",
            now=NOW)["reason"], "not_pending")

    def test_unknown_payment_and_bad_ids_refused(self):
        self.assertEqual(REC.acknowledge_pending(self.conn, kind="capture_order_unpaid",
                         payment_id="nope", admin="o")["reason"], "no_capture_event")
        for bad in ("", None, "x" * 200):
            self.assertEqual(REC.acknowledge_pending(self.conn, kind="capture_order_unpaid",
                             payment_id=bad, admin="o")["reason"], "bad_payment_id")

    def test_acks_table_has_required_triggers(self):
        names = {r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        self.assertLessEqual({"reconcile_acks_no_update", "reconcile_acks_no_delete"}, names)


if __name__ == "__main__":
    unittest.main()

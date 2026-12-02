"""Tests for the signed-webhook inbox + single ordered consumer (step 4).

Covers: signature fail-closed, enqueue idempotency (replayed delivery),
ordered capture/refund processing in receipt order (refund-first and
release-first), the constant mint amount (never the event amount), the
attribution seam, cursor semantics, poison vs transient failures, and the
append-only inbox.
"""
import hashlib
import hmac
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_ledger as RL  # noqa: E402
import referral_rules as RR  # noqa: E402
import referral_webhook as WH  # noqa: E402

UTC = timezone.utc
T0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)
SECRET = "whsec_test"


def sign(body: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def capture_body(payment_id="pay_1", order_id="order_1", amount=9900):
    return json.dumps({
        "event": "payment.captured",
        "payload": {"payment": {"entity": {
            "id": payment_id, "order_id": order_id,
            "amount": amount, "currency": "INR", "status": "captured"}}},
    }).encode()


def refund_body(refund_id="rfnd_1", payment_id="pay_1", amount=9900):
    return json.dumps({
        "event": "payment.refunded",
        "payload": {"refund": {"entity": {
            "id": refund_id, "payment_id": payment_id, "amount": amount}}},
    }).encode()


def eligible(referrer="TSAP1", referred="TSAP2"):
    return {"referrer": referrer, "referred": referred, "settled_at": T0}


class WebhookTestBase(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        os.unlink(self.path)
        self.conn = RL.connect(self.path)
        self._old_secret = os.environ.get("RAZORPAY_WEBHOOK_SECRET")
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = SECRET

    def tearDown(self):
        self.conn.close()
        if self._old_secret is None:
            os.environ.pop("RAZORPAY_WEBHOOK_SECRET", None)
        else:
            os.environ["RAZORPAY_WEBHOOK_SECRET"] = self._old_secret
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suffix)
            except OSError:
                pass

    def receive(self, body, event_id, secret=SECRET):
        return WH.receive_razorpay(self.conn, raw_body=body,
                                   signature=sign(body, secret), event_id=event_id, now=T0)


class SignatureAndEnqueue(WebhookTestBase):
    def test_bad_signature_rejected_not_enqueued(self):
        body = capture_body()
        r = WH.receive_razorpay(self.conn, raw_body=body, signature="0" * 64,
                                event_id="evt_1", now=T0)
        self.assertEqual(r, {"accepted": False, "reason": "bad_signature"})
        n = self.conn.execute("SELECT COUNT(*) c FROM webhook_inbox").fetchone()["c"]
        self.assertEqual(n, 0)

    def test_missing_secret_fails_closed(self):
        os.environ.pop("RAZORPAY_WEBHOOK_SECRET")
        body = capture_body()
        r = WH.receive_razorpay(self.conn, raw_body=body, signature=sign(body),
                                event_id="evt_1", now=T0)
        self.assertFalse(r["accepted"])

    def test_unparseable_body_rejected(self):
        body = b"{not json"
        r = WH.receive_razorpay(self.conn, raw_body=body, signature=sign(body),
                                event_id="evt_1", now=T0)
        self.assertEqual(r, {"accepted": False, "reason": "bad_payload"})

    def test_unknown_event_ignored_not_enqueued(self):
        body = json.dumps({"event": "payment.authorized", "payload": {}}).encode()
        r = self.receive(body, "evt_auth")
        self.assertTrue(r["accepted"])
        self.assertTrue(r["ignored"])
        n = self.conn.execute("SELECT COUNT(*) c FROM webhook_inbox").fetchone()["c"]
        self.assertEqual(n, 0)

    def test_event_id_required(self):
        body = capture_body()
        with self.assertRaises(RL.LedgerError):
            WH.receive_razorpay(self.conn, raw_body=body, signature=sign(body),
                                event_id="", now=T0)

    def test_replayed_delivery_is_duplicate(self):
        body = capture_body()
        r1 = self.receive(body, "evt_1")
        self.assertTrue(r1["created"])
        r2 = self.receive(body, "evt_1")
        self.assertFalse(r2["created"])
        self.assertEqual(r2["reason"], "duplicate")
        self.assertEqual(r2["id"], r1["id"])
        n = self.conn.execute("SELECT COUNT(*) c FROM webhook_inbox").fetchone()["c"]
        self.assertEqual(n, 1)

    def test_inbox_is_append_only(self):
        self.receive(capture_body(), "evt_1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE webhook_inbox SET payment_id='x'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM webhook_inbox")


class Consumer(WebhookTestBase):
    def test_capture_mints_constant_amount_not_event_amount(self):
        self.receive(capture_body(amount=19900), "evt_1")   # Rs.199 sale
        res = WH.consume_pending(self.conn, attribute_fn=lambda e: eligible(), now=T0)
        self.assertEqual((res["minted"], res["skipped"], res["errors"]), (1, 0, []))
        row = RL.get_by_key(self.conn, "commission:razorpay:pay_1")
        self.assertEqual(row["amount_paise"], RR.COMMISSION_PER_PAID_REFERRAL_PAISE)
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 1)

    def test_ineligible_payment_skips_and_advances(self):
        self.receive(capture_body(), "evt_1")
        self.receive(capture_body(payment_id="pay_2", order_id="order_2"), "evt_2")
        calls = []

        def attr(event):
            calls.append(event["payment_id"])
            return None if event["payment_id"] == "pay_1" else eligible(referred="TSAP3")

        res = WH.consume_pending(self.conn, attribute_fn=attr, now=T0)
        self.assertEqual((res["skipped"], res["minted"]), (1, 1))
        # second run: nothing left
        res2 = WH.consume_pending(self.conn, attribute_fn=attr, now=T0)
        self.assertEqual(res2["processed"], 0)

    def test_refund_first_ordering(self):
        # Refund enqueued BEFORE its capture: stored refund-first, applied
        # when the capture lands; day-31 buckets are all zero.
        self.receive(refund_body(), "evt_refund")
        self.receive(capture_body(), "evt_capture")
        res = WH.consume_pending(self.conn, attribute_fn=lambda e: eligible(), now=T0)
        self.assertEqual((res["reversed"], res["minted"]), (1, 1))
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 0)
        b = RL.balance_paise(self.conn, "TSAP1", now=T0 + timedelta(days=31))
        self.assertEqual((b["pending_paise"], b["available_paise"], b["holdback_paise"]),
                         (0, 0, 0))
        self.assertEqual(b["reversed_paise"], RR.COMMISSION_PER_PAID_REFERRAL_PAISE)

    def test_release_first_ordering(self):
        self.receive(capture_body(), "evt_capture")
        self.receive(refund_body(), "evt_refund")
        res = WH.consume_pending(self.conn, attribute_fn=lambda e: eligible(), now=T0)
        self.assertEqual((res["minted"], res["reversed"]), (1, 1))
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 0)
        b = RL.balance_paise(self.conn, "TSAP1", now=T0 + timedelta(days=61))
        self.assertEqual(b["available_paise"], 0)

    def test_replayed_webhook_end_to_end(self):
        body = capture_body()
        self.receive(body, "evt_1")
        self.receive(body, "evt_1")          # redelivery
        res = WH.consume_pending(self.conn, attribute_fn=lambda e: eligible(), now=T0)
        self.assertEqual(res["minted"], 1)
        res2 = WH.consume_pending(self.conn, attribute_fn=lambda e: eligible(), now=T0)
        self.assertEqual(res2["processed"], 0)
        n = self.conn.execute(
            "SELECT COUNT(*) c FROM entries WHERE type='referral_commission'").fetchone()["c"]
        self.assertEqual(n, 1)

    def test_poison_event_recorded_and_queue_continues(self):
        self.receive(capture_body(), "evt_bad")
        self.receive(capture_body(payment_id="pay_2", order_id="order_2"), "evt_good")

        def attr(event):
            if event["payment_id"] == "pay_1":
                return {"referrer": "", "referred": "TSAP2", "settled_at": T0}  # bad data
            return eligible(referred="TSAP3")

        res = WH.consume_pending(self.conn, attribute_fn=attr, now=T0)
        self.assertEqual(len(res["errors"]), 1)
        self.assertEqual(res["errors"][0]["reason"], "referrer_required")
        self.assertEqual(res["minted"], 1)   # later event still processed
        self.assertEqual(RL.count_qualifying(self.conn, "TSAP1"), 1)

    def test_transient_attribution_failure_retries_next_run(self):
        self.receive(capture_body(), "evt_1")

        def broken(event):
            raise RuntimeError("user store down")

        with self.assertRaises(RuntimeError):
            WH.consume_pending(self.conn, attribute_fn=broken, now=T0)
        # cursor did not advance: the event is still pending
        res = WH.consume_pending(self.conn, attribute_fn=lambda e: eligible(), now=T0)
        self.assertEqual(res["minted"], 1)

    def test_two_consumers_cannot_double_mint(self):
        # Correctness never depends on consumer exclusivity: replaying the
        # same events on a second connection produces duplicate no-ops.
        self.receive(capture_body(), "evt_1")
        res1 = WH.consume_pending(self.conn, attribute_fn=lambda e: eligible(), now=T0)
        self.assertEqual(res1["minted"], 1)
        other = RL.connect(self.path)
        try:
            res2 = WH.consume_pending(other, attribute_fn=lambda e: eligible(), now=T0)
            self.assertEqual(res2["minted"], 0)
        finally:
            other.close()
        n = self.conn.execute(
            "SELECT COUNT(*) c FROM entries WHERE type='referral_commission'").fetchone()["c"]
        self.assertEqual(n, 1)


if __name__ == "__main__":
    unittest.main()

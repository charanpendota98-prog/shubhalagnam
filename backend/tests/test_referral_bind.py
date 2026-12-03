"""Tests for the live-store binding of the referral webhook pipeline (step 7a).

Covers: LiveStore field mapping over paypro/main/referral shapes, the
event-id passthrough + HTTP replay (one mint per delivery id), the route
wiring never breaking fulfillment, fail-closed behaviour with no secret,
staff-phone env, and has_prior_commission batch consistency against the
real ledger store.
"""
import hashlib
import hmac
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("referral-bind")
os.environ.update(APP_ENV="test", ENV="test")

import paypro as PP  # noqa: E402
import referral as REFERRAL  # noqa: E402
import referral_attribute as RA  # noqa: E402
import referral_bind as RB  # noqa: E402
import referral_ledger as RL  # noqa: E402
import referral_webhook as WH  # noqa: E402

SECRET = "whsec_bind_test"


def sign(body: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def capture_body(payment_id="pay_BIND1", order_id="order_BIND1", amount=19900):
    return json.dumps({
        "event": "payment.captured",
        "payload": {"payment": {"entity": {
            "id": payment_id, "order_id": order_id,
            "amount": amount, "currency": "INR", "status": "captured"}}},
    }).encode()


def make_user(tsap_id, phone, code="", referred_by="", dob="1995-06-15"):
    return {
        "tsap_id": tsap_id, "partner_id": "", "phone": phone, "email": "",
        "full_name": "Test " + tsap_id, "dob": dob, "age": 31,
        "phone_verified": True, "status": "active", "active": True,
        "referral_code": code, "referred_by": referred_by, "device_hash": "",
    }


def paid_order(payment_id="pay_BIND1", tsap_id="TSAPB", final_amount=199):
    return {
        "id": "pay_ord_bind1", "tsap_id": tsap_id, "purpose": "credits",
        "ref": "S_199", "amount": final_amount, "final_amount": final_amount,
        "discount": 0, "offer_code": "", "label": "S_199", "mode": "razorpay",
        "status": "paid", "rzp_order_id": "", "rzp_amount": 0,
        "payment_id": payment_id, "utr": "", "created_at": "", "paid_at": "",
    }


class LiveStoreMappingTest(unittest.TestCase):
    def setUp(self):
        self.referrer = make_user("TSAPA", "9000000001", code="REFA")
        self.referred = make_user("TSAPB", "9000000002", referred_by="REFA")
        self.order = paid_order()
        self.payouts = [{"tsap_id": "TSAPA", "upi_id": "referrer@okhdfcbank",
                         "bank": {"account_no": "1234567890"}}]
        # Isolate from the default ledger file: has_prior_commission reads it
        # when no explicit path is given, and leftovers from other suites
        # (e.g. RouteReplayTest before this fix) poisoned this test.
        fd, self._ledger_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        os.unlink(self._ledger_path)
        self.addCleanup(self._remove_ledger)

    def _remove_ledger(self):
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self._ledger_path + suffix)
            except OSError:
                pass

    def store(self, ledger_path=None):
        return RB.LiveStore([self.referrer, self.referred], [self.order],
                            self.payouts,
                            ledger_path=ledger_path or self._ledger_path)

    def test_order_mapping_rupees_to_paise(self):
        o = self.store().order_for_payment("pay_BIND1")
        self.assertIsNotNone(o)
        self.assertEqual(o["status"], "paid")
        self.assertEqual(o["purpose"], "credits")
        self.assertEqual(o["plan_code"], "S_199")
        self.assertEqual(o["final_amount_paise"], 19900)
        self.assertEqual(o["member"], "TSAPB")
        self.assertFalse(o["discounted"])

    def test_paise_conversion_boundary_values_exact(self):
        # Decimal seam: boundary amounts must convert exactly (no binary
        # float rounding), and unparseable amounts map to 0 so the gate
        # blocks them as amount_too_small instead of poisoning the queue.
        cases = [(199, 19900), (99, 9900), ("99", 9900), ("199.99", 19999),
                 (0, 0), (None, 0), ("", 0), ("garbage", 0), ("1,999", 0),
                 ("Infinity", 0), ("-Infinity", 0), (float("inf"), 0)]
        for raw, expected in cases:
            self.assertEqual(RB.LiveStore._paise(raw), expected, repr(raw))
        self.order["final_amount"] = "garbage"
        self.assertEqual(self.store().order_for_payment("pay_BIND1")["final_amount_paise"], 0)

    def test_order_mapping_discount_blocks(self):
        self.order["discount"] = 20
        self.assertTrue(self.store().order_for_payment("pay_BIND1")["discounted"])

    def test_order_lookup_matches_utr_and_misses_unknown(self):
        self.order["payment_id"] = ""
        self.order["utr"] = "UTR123"
        self.assertIsNotNone(self.store().order_for_payment("UTR123"))
        self.assertIsNone(self.store().order_for_payment("pay_NOPE"))
        self.assertIsNone(self.store().order_for_payment(""))

    def test_member_and_referral_code_resolution(self):
        s = self.store()
        self.assertIs(s.member("TSAPB"), self.referred)
        self.assertIsNone(s.member(""))
        self.assertIsNone(s.member("TSAPZZZ"))
        self.assertIs(s.member_by_referral_code("REFA"), self.referrer)
        self.assertIsNone(s.member_by_referral_code("NO_SUCH_CODE"))

    def test_payout_destinations(self):
        self.assertEqual(self.store().payout_destinations("TSAPA"),
                         ["referrer@okhdfcbank", "1234567890"])
        self.assertEqual(self.store().payout_destinations("TSAPB"), [])
        self.assertEqual(self.store().payout_destinations(""), [])

    def test_staff_phones_from_env(self):
        s = self.store()
        self.assertFalse(s.is_test_or_staff_phone("9000000001"))
        old = os.environ.get(RB.STAFF_PHONES_ENV)
        os.environ[RB.STAFF_PHONES_ENV] = "9000000001, 9000000099"
        try:
            self.assertTrue(s.is_test_or_staff_phone("9000000001"))
            self.assertFalse(s.is_test_or_staff_phone("9000000002"))
        finally:
            if old is None:
                os.environ.pop(RB.STAFF_PHONES_ENV, None)
            else:
                os.environ[RB.STAFF_PHONES_ENV] = old

    def test_evaluate_end_to_end_over_live_shapes(self):
        attr, reason = RA.evaluate(
            {"payment_id": "pay_BIND1", "payload": json.loads(capture_body())},
            self.store())
        self.assertEqual(reason, "ok")
        self.assertEqual(attr["referrer"], "TSAPA")
        self.assertEqual(attr["referred"], "TSAPB")


class PriorCommissionBatchTest(unittest.TestCase):
    """LiveStore.has_prior_commission agrees with the real ledger store
    across a batch of mints (not a mocked flag)."""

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

    def test_batch_consistency(self):
        minted = [f"TSAPREF{i}" for i in range(5)]
        attributions = {f"pay_{i}": {"referrer": "TSAPREFERRER",
                                     "referred": rid,
                                     "settled_at": "2026-12-01T09:00:00+00:00"}
                        for i, rid in enumerate(minted)}
        for i in range(len(minted)):
            body = capture_body(payment_id=f"pay_{i}", order_id=f"order_{i}")
            r = WH.receive_razorpay(self.conn, raw_body=body, signature=sign(body),
                                    event_id=f"evt_{i}")
            self.assertTrue(r["accepted"])
        WH.consume_pending(self.conn,
                           attribute_fn=lambda ev: attributions.get(ev["payment_id"]))
        store = RB.LiveStore([], [], [], ledger_path=self.path)
        for rid in minted:
            self.assertTrue(store.has_prior_commission(rid), rid)
        self.assertFalse(store.has_prior_commission("TSAPREF99"))
        self.assertFalse(store.has_prior_commission(""))
        entitlements = self.conn.execute("SELECT referred FROM entitlements").fetchall()
        self.assertEqual(sorted(r["referred"] for r in entitlements), sorted(minted))


class WireWebhookTest(unittest.TestCase):
    """wire_webhook over the live-shaped lists: mint once, replay dedupes,
    failures contained (never raised)."""

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        os.unlink(self.path)
        self._old_secret = os.environ.get("RAZORPAY_WEBHOOK_SECRET")
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = SECRET
        self._old_rewards = os.environ.get("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED")
        os.environ["MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"] = "1"
        self.users = [make_user("TSAPA", "9000000001", code="REFA"),
                      make_user("TSAPB", "9000000002", referred_by="REFA")]
        self.orders = [paid_order()]

    def tearDown(self):
        if self._old_secret is None:
            os.environ.pop("RAZORPAY_WEBHOOK_SECRET", None)
        else:
            os.environ["RAZORPAY_WEBHOOK_SECRET"] = self._old_secret
        if self._old_rewards is None:
            os.environ.pop("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", None)
        else:
            os.environ["MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"] = self._old_rewards
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suffix)
            except OSError:
                pass

    def commissions(self):
        conn = RL.connect(self.path)
        try:
            return conn.execute(
                "SELECT * FROM entries WHERE type='referral_commission'").fetchall()
        finally:
            conn.close()

    def reversals(self):
        conn = RL.connect(self.path)
        try:
            return conn.execute(
                "SELECT * FROM entries WHERE type='reversal'").fetchall()
        finally:
            conn.close()

    def test_mint_once_and_replay_dedupes(self):
        body = capture_body()
        sig = sign(body)
        r1 = RB.wire_webhook(body, sig, "evt_BIND1", users=self.users,
                             orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertTrue(r1["ok"])
        self.assertTrue(r1["received"]["accepted"])
        self.assertEqual(r1["consumed"]["minted"], 1)
        rows = self.commissions()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["amount_paise"], 5000)   # Rs.50 flat, never the event amount
        self.assertEqual(rows[0]["member"], "TSAPA")
        self.assertEqual(rows[0]["counterparty"], "TSAPB")
        # Same delivery replayed (same X-Razorpay-Event-Id): no second mint.
        r2 = RB.wire_webhook(body, sig, "evt_BIND1", users=self.users,
                             orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertTrue(r2["ok"])
        self.assertFalse(r2["received"].get("created"))
        self.assertEqual(r2["received"].get("reason"), "duplicate")
        self.assertEqual(len(self.commissions()), 1)

    def test_no_secret_fail_closed(self):
        os.environ.pop("RAZORPAY_WEBHOOK_SECRET", None)
        body = capture_body()
        r = RB.wire_webhook(body, sign(body), "evt_BIND1", users=self.users,
                            orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertTrue(r["ok"])
        self.assertEqual(r["received"]["reason"], "bad_signature")
        self.assertEqual(self.commissions(), [])

    def test_missing_event_id_contained(self):
        body = capture_body()
        r = RB.wire_webhook(body, sign(body), "", users=self.users,
                            orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertFalse(r["ok"])          # contained, never raised
        self.assertEqual(self.commissions(), [])

    def test_bad_signature_contained(self):
        body = capture_body()
        r = RB.wire_webhook(body, "0" * 64, "evt_BIND1", users=self.users,
                            orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertTrue(r["ok"])
        self.assertFalse(r["received"]["accepted"])
        self.assertEqual(self.commissions(), [])

    def test_rewards_disabled_gate(self):
        """Kill switch (v2.3 step 7b, Arena finding 3): with the rewards flag
        off the delivery is still enqueued but the drain is skipped - nothing
        mints; turning the flag on drains the held event."""
        os.environ.pop("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", None)
        body = capture_body()
        r1 = RB.wire_webhook(body, sign(body), "evt_BIND1", users=self.users,
                             orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertTrue(r1["ok"])
        self.assertTrue(r1["received"]["accepted"])
        self.assertIsNone(r1["consumed"])
        self.assertEqual(r1.get("drained"), "rewards_disabled")
        self.assertEqual(self.commissions(), [])
        # Flag on: a fresh delivery drains the held event and mints once.
        os.environ["MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"] = "1"
        r2 = RB.wire_webhook(body, sign(body), "evt_BIND2", users=self.users,
                             orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertTrue(r2["ok"])
        self.assertEqual(r2["consumed"]["minted"], 1)
        rows = self.commissions()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["amount_paise"], 5000)

    def test_rewards_disabled_still_reverses(self):
        """Clawbacks are never flag-gated (Arena round-2 finding 1): the
        capture mints with the flag on; the refund arrives with the flag
        off and the reversal still posts; when the flag turns back on the
        drain sees a duplicate, never a second reversal."""
        body = capture_body()
        r1 = RB.wire_webhook(body, sign(body), "evt_BIND1", users=self.users,
                             orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertEqual(r1["consumed"]["minted"], 1)
        os.environ.pop("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", None)
        rbody = json.dumps({
            "event": "payment.refunded",
            "payload": {"refund": {"entity": {
                "id": "rfnd_BIND1", "payment_id": "pay_BIND1", "amount": 19900}}},
        }).encode()
        r2 = RB.wire_webhook(rbody, sign(rbody), "evt_BINDR", users=self.users,
                             orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertTrue(r2["ok"])
        self.assertEqual(r2.get("drained"), "rewards_disabled")
        self.assertEqual(r2["reversals"]["reversed"], 1)
        self.assertEqual(len(self.reversals()), 1)
        # Flag back on: the next delivery drains the held refund event as a
        # duplicate - still exactly one reversal.
        os.environ["MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"] = "1"
        body2 = capture_body(payment_id="pay_BINDX", order_id="order_BINDX")
        r3 = RB.wire_webhook(body2, sign(body2), "evt_BIND2", users=self.users,
                             orders=self.orders, payouts=[], ledger_path=self.path)
        self.assertTrue(r3["ok"])
        self.assertEqual(r3["consumed"]["duplicates"], 1)
        self.assertEqual(len(self.reversals()), 1)


class RouteReplayTest(unittest.TestCase):
    """HTTP: the live /api/pay/webhook route wires the referral pipeline."""

    @classmethod
    def setUpClass(cls):
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = SECRET
        cls._old_rewards = os.environ.get("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED")
        os.environ["MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"] = "1"
        import main as M
        from fastapi.testclient import TestClient
        cls.M = M
        cls.client = TestClient(M.app)

    def setUp(self):
        self.M.DB_USERS.clear()
        self.M.DB_USERS.extend([
            make_user("TSAPA", "9000000001", code="REFA"),
            make_user("TSAPB", "9000000002", referred_by="REFA"),
        ])
        PP.PAY_ORDERS.clear()
        PP.PAY_ORDERS.append(paid_order())
        # The live route and ledger_rows() both connect through
        # RL.LEDGER_FILE; point it at a fresh temp file per test so no state
        # survives across tests or leaks into the developer's default file.
        fd, self._ledger_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        os.unlink(self._ledger_path)
        self._old_ledger_file = RL.LEDGER_FILE
        RL.LEDGER_FILE = self._ledger_path

    def tearDown(self):
        RL.LEDGER_FILE = self._old_ledger_file
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self._ledger_path + suffix)
            except OSError:
                pass

    def ledger_rows(self):
        conn = RL.connect()
        try:
            return conn.execute(
                "SELECT * FROM entries WHERE type='referral_commission'").fetchall()
        finally:
            conn.close()

    def post(self, body, sig, event_id):
        return self.client.post("/api/pay/webhook", content=body, headers={
            "X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": event_id})

    @classmethod
    def tearDownClass(cls):
        if cls._old_rewards is None:
            os.environ.pop("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", None)
        else:
            os.environ["MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"] = cls._old_rewards

    def test_replay_mints_exactly_once(self):
        # Event order_id matches no paypro rzp_order_id: PP ignores it
        # (fulfillment path untouched here), the referral pipeline attributes
        # by payment_id against the already-paid order.
        body = capture_body()
        sig = sign(body)
        r1 = self.post(body, sig, "evt_HTTP1")
        self.assertEqual(r1.status_code, 200)
        rows = self.ledger_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["amount_paise"], 5000)
        self.assertEqual(rows[0]["member"], "TSAPA")
        r2 = self.post(body, sig, "evt_HTTP1")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(len(self.ledger_rows()), 1)
        # A different delivery id for the same payment also mints nothing new
        # (one commission per referred member, per provider+payment id).
        r3 = self.post(body, sig, "evt_HTTP1_redelivery")
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(len(self.ledger_rows()), 1)

    def test_bad_signature_rejected_and_nothing_enqueued(self):
        body = capture_body()
        r = self.post(body, "0" * 64, "evt_HTTP2")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.ledger_rows(), [])
        conn = RL.connect()
        try:
            inbox = conn.execute("SELECT COUNT(*) c FROM webhook_inbox").fetchone()
            self.assertEqual(inbox["c"], 0)
        finally:
            conn.close()

    def test_fulfillment_result_unaffected_by_referral_stage(self):
        # PP ignores the unknown order; the route response carries PP's
        # result, and the referral stage still minted on top.
        body = capture_body(payment_id="pay_BIND2", order_id="order_BIND2")
        PP.PAY_ORDERS.append(paid_order(payment_id="pay_BIND2"))
        r = self.post(body, sign(body), "evt_HTTP3")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json().get("ignored"))
        self.assertEqual(len(self.ledger_rows()), 1)

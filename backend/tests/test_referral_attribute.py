"""Tests for the eligibility + hard fraud gate (build step 6).

Every plan-section-6 BLOCK rule gets its own test, plus the qualifying
rules, the normalizers, missing-data semantics (missing never convicts),
transient store failure propagation, and an end-to-end run through the
webhook consumer proving the gate is what stands between a signed event
and a mint.
"""
import hashlib
import hmac
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_attribute as RA  # noqa: E402
import referral_ledger as RL  # noqa: E402
import referral_webhook as WH  # noqa: E402

UTC = timezone.utc
NOW = datetime(2026, 12, 1, 12, 0, 0, tzinfo=UTC)
SECRET = "whsec_test"


def make_member(tsap="TSAP-M-1", phone="9000000001", email="payer@gmail.com",
                dob="1998-06-15", verified=True, referred_by="REF1",
                referral_code="OWN1", device_hash="dev-payer", **over):
    m = {"tsap_id": tsap, "phone": phone, "email": email, "dob": dob,
         "phone_verified": verified, "referred_by": referred_by,
         "referral_code": referral_code, "device_hash": device_hash,
         "status": "active", "deleted": False}
    m.update(over)
    return m


def make_referrer(tsap="TSAP-R-1", phone="9000000002", email="referrer@gmail.com",
                  device_hash="dev-referrer", **over):
    m = make_member(tsap=tsap, phone=phone, email=email,
                    referred_by="", referral_code="REF1", device_hash=device_hash)
    m.update(over)
    return m


class FakeStore:
    def __init__(self, order=None, referred=None, referrer=None,
                 destinations=(), test_phones=(), prior_commission=False,
                 bans=()):
        self._order = order
        self._referred = referred
        self._referrer = referrer
        self._destinations = list(destinations)
        self._test_phones = {RA.norm_phone(p) for p in test_phones}
        self._prior_commission = prior_commission
        self._bans = list(bans)

    def order_for_payment(self, payment_id):
        return self._order

    def member(self, member_id):
        return self._referred

    def member_by_referral_code(self, code):
        return self._referrer

    def payout_destinations(self, member_id):
        return list(self._destinations)

    def is_test_or_staff_phone(self, phone):
        return RA.norm_phone(phone) in self._test_phones

    def has_prior_commission(self, referred_id):
        return self._prior_commission

    def ban_matches(self, *, members=(), phones=(), devices=(),
                    instruments=(), destinations=()):
        return list(self._bans)


def good_order(**over):
    o = {"member": "TSAP-M-1", "plan_code": "S_99", "purpose": "credits",
         "final_amount_paise": 9900, "status": "paid",
         "reward_funded": False, "discounted": False}
    o.update(over)
    return o


def event(payload=None, **over):
    e = {"provider": "razorpay", "event_id": "evt_1", "payment_id": "pay_1",
         "order_id": "order_1", "amount_paise": 9900, "payload": payload or {}}
    e.update(over)
    return e


CAPTURED_AT = int(NOW.timestamp()) - 60   # one minute before NOW


def upi_payload(vpa="payer@okhdfc"):
    return {"payload": {"payment": {"entity": {
        "id": "pay_1", "method": "upi", "vpa": vpa, "captured_at": CAPTURED_AT}}}}


def ok_store(**kw):
    kw.setdefault("order", good_order())
    kw.setdefault("referred", make_member())
    kw.setdefault("referrer", make_referrer())
    return FakeStore(**kw)


class TestQualifying(unittest.TestCase):
    def test_eligible_capture_attributes(self):
        attr, reason = RA.evaluate(event(payload=upi_payload()), ok_store(), now=NOW)
        self.assertEqual(reason, "ok")
        self.assertEqual(attr["referrer"], "TSAP-R-1")
        self.assertEqual(attr["referred"], "TSAP-M-1")
        expected = datetime.fromtimestamp(CAPTURED_AT, tz=UTC).isoformat(timespec="seconds")
        self.assertEqual(attr["settled_at"], expected)  # from captured_at

    def test_settled_at_falls_back_to_now(self):
        attr, reason = RA.evaluate(event(), ok_store(), now=NOW)
        self.assertEqual(reason, "ok")
        self.assertEqual(attr["settled_at"], NOW.isoformat(timespec="seconds"))

    def test_each_plan_code_qualifies(self):
        for code, price in RA.PLAN_LIST_PRICE_PAISE.items():
            store = ok_store(order=good_order(plan_code=code, final_amount_paise=price))
            _, reason = RA.evaluate(event(), store, now=NOW)
            self.assertEqual(reason, "ok", code)

    def test_unknown_or_unpaid_payment(self):
        _, r1 = RA.evaluate(event(), ok_store(order=None), now=NOW)
        _, r2 = RA.evaluate(event(), ok_store(order=good_order(status="created")), now=NOW)
        _, r3 = RA.evaluate(event(payment_id=""), ok_store(), now=NOW)
        # An existing-but-unpaid order is TRANSIENT (order_not_paid: the
        # consumer holds the cursor), not a designed skip (Arena #293 R4).
        self.assertEqual((r1, r2, r3),
                         ("not_a_qualifying_payment", "order_not_paid",
                          "not_a_qualifying_payment"))
        _, r4 = RA.evaluate(event(), ok_store(order=good_order(status="expired")), now=NOW)
        self.assertEqual(r4, "not_a_qualifying_payment")

    def test_ineligible_plans(self):
        for bad in ("ADDON", "BUREAU", "BOOST", "", "s_99x"):
            store = ok_store(order=good_order(plan_code=bad))
            _, reason = RA.evaluate(event(), store, now=NOW)
            self.assertEqual(reason, "ineligible_plan", bad)
        store = ok_store(order=good_order(purpose="boost"))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "ineligible_plan")

    def test_amount_floor(self):
        store = ok_store(order=good_order(final_amount_paise=9899))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "amount_too_small")

    def test_reward_funded_and_discounted_never_count(self):
        _, r1 = RA.evaluate(event(), ok_store(order=good_order(reward_funded=True)), now=NOW)
        _, r2 = RA.evaluate(event(), ok_store(order=good_order(discounted=True)), now=NOW)
        self.assertEqual((r1, r2), ("discounted_purchase",) * 2)

    def test_not_referred_and_self_referral(self):
        _, r1 = RA.evaluate(event(), ok_store(referred=make_member(referred_by="")), now=NOW)
        self.assertEqual(r1, "not_referred")
        _, r2 = RA.evaluate(event(), ok_store(referred=make_member(referred_by="OWN1")), now=NOW)
        self.assertEqual(r2, "self_referral")
        ref = make_referrer(tsap="TSAP-M-1")  # code resolves back to the payer
        _, r3 = RA.evaluate(event(), ok_store(referrer=ref), now=NOW)
        self.assertEqual(r3, "self_referral")

    def test_referrer_not_found(self):
        _, reason = RA.evaluate(event(), ok_store(referrer=None), now=NOW)
        self.assertEqual(reason, "referrer_not_found")


class TestHardGates(unittest.TestCase):
    def test_test_and_staff_phones(self):
        _, r1 = RA.evaluate(event(), ok_store(test_phones=["9000000001"]), now=NOW)
        _, r2 = RA.evaluate(event(), ok_store(test_phones=["9000000002"]), now=NOW)
        _, r3 = RA.evaluate(event(), ok_store(referred=make_member(phone="0001234567")), now=NOW)
        _, r4 = RA.evaluate(event(), ok_store(referrer=make_referrer(phone="1112223334")), now=NOW)
        self.assertEqual((r1, r2, r3, r4), ("test_phone",) * 4)

    def test_referred_must_be_phone_verified(self):
        store = ok_store(referred=make_member(verified=False))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "referred_not_verified")

    def test_age_gate(self):
        eighteen = (NOW - timedelta(days=18 * 365 + 6)).strftime("%Y-%m-%d")
        store = ok_store(referred=make_member(dob=eighteen))
        _, r_ok = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(r_ok, "ok")
        almost = (NOW - timedelta(days=18 * 365 - 6)).strftime("%Y-%m-%d")
        store = ok_store(referred=make_member(dob=almost))
        _, r_under = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(r_under, "referred_underage")
        # Missing DOB falls back to the registration age field.
        store = ok_store(referred=make_member(dob="", age=19))
        _, r_age = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(r_age, "ok")
        # Missing DOB and no usable age fails closed.
        store = ok_store(referred=make_member(dob="not-a-date", age="old"))
        _, r_closed = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(r_closed, "referred_underage")

    def test_deleted_inactive_banned(self):
        for over in ({"deleted": True}, {"is_deleted": True},
                     {"status": "deleted"}, {"status": "inactive"},
                     {"status": "banned"}, {"active": False}):
            store = ok_store(referred=make_member(**over))
            _, reason = RA.evaluate(event(), store, now=NOW)
            self.assertEqual(reason, "referred_inactive", over)

    def test_same_phone_blocked(self):
        store = ok_store(referrer=make_referrer(phone="+91 90000 00001"))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "same_phone")

    def test_unicode_fullwidth_digits_cannot_bypass_phone_gates(self):
        # Arena PR #268 round 1: Python's non-ASCII \D leaves full-width
        # digits (U+FF10-FF19) unconverted, so one real phone number in two
        # spellings failed to match and slipped both hard gates.
        fw = "\uff19\uff10\uff10\uff10\uff10\uff10\uff10\uff10\uff10\uff11"  # "9000000001"
        self.assertEqual(RA.norm_phone(fw), "9000000001")
        store = ok_store(referrer=make_referrer(phone=fw))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "same_phone")
        fw_test = "\uff10\uff10\uff10\uff11\uff12\uff13\uff14\uff15\uff16\uff17"  # "0001234567"
        store = ok_store(referred=make_member(phone=fw_test))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "test_phone")

    def test_same_email_root_blocked(self):
        for eq in ("payer+offer@gmail.com", "p.a.y.e.r@gmail.com", "PAYER@googlemail.com"):
            store = ok_store(referrer=make_referrer(email=eq))
            _, reason = RA.evaluate(event(), store, now=NOW)
            self.assertEqual(reason, "same_email_root", eq)
        # Same local root on a non-Gmail domain keeps dots significant.
        store = ok_store(referrer=make_referrer(email="pa.yer@yahoo.com"))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "ok")

    def test_same_device_blocked(self):
        store = ok_store(referrer=make_referrer(device_hash="dev-payer"))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "same_device")

    def test_missing_device_never_convicts(self):
        store = ok_store(referred=make_member(device_hash=""),
                         referrer=make_referrer(device_hash=""))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "ok")
        store = ok_store(referrer=make_referrer(device_hash=""))
        _, reason = RA.evaluate(event(), store, now=NOW)
        self.assertEqual(reason, "ok")

    def test_repeat_commission_blocked(self):
        # ONE_COMMISSION_PER_REFERRED_MEMBER: the referred member's second
        # qualifying purchase (a different payment_id) mints nothing.
        store = ok_store(prior_commission=True)
        _, reason = RA.evaluate(event(payment_id="pay_second"), store, now=NOW)
        self.assertEqual(reason, "repeat_commission")

    def test_payer_instrument_matches_destination(self):
        store = ok_store(destinations=["payer@okhdfc"])
        _, r1 = RA.evaluate(event(payload=upi_payload("Payer@okhdfc ")), store, now=NOW)
        self.assertEqual(r1, "payer_matches_destination")
        card_payload = {"payload": {"payment": {"entity": {
            "id": "pay_1", "method": "card", "card_id": "card_ABC123",
            "captured_at": CAPTURED_AT}}}}
        store = ok_store(destinations=["card_abc123"])
        _, r2 = RA.evaluate(event(payload=card_payload), store, now=NOW)
        self.assertEqual(r2, "payer_matches_destination")

    def test_other_instruments_pass(self):
        store = ok_store(destinations=["someoneelse@okicici"])
        _, r1 = RA.evaluate(event(payload=upi_payload("payer@okhdfc")), store, now=NOW)
        self.assertEqual(r1, "ok")
        # No instrument in the payload cannot match.
        _, r2 = RA.evaluate(event(payload={}), ok_store(destinations=["payer@okhdfc"]), now=NOW)
        self.assertEqual(r2, "ok")


class TestSemantics(unittest.TestCase):
    def test_store_failure_propagates(self):
        class Flaky(FakeStore):
            def order_for_payment(self, payment_id):
                raise ConnectionError("store down")
        with self.assertRaises(ConnectionError):
            RA.evaluate(event(), Flaky(), now=NOW)

    def test_naive_now_rejected(self):
        with self.assertRaises(ValueError):
            RA.evaluate(event(), ok_store(), now=datetime(2026, 12, 1))

    def test_normalizers(self):
        self.assertEqual(RA.norm_phone("+91 90000-00001"), "9000000001")
        self.assertEqual(RA.norm_email_root("Payer+tag@gmail.com"), "payer@gmail.com")
        self.assertEqual(RA.norm_email_root("p.a@gmail.com"), "pa@gmail.com")
        self.assertEqual(RA.norm_email_root("p.a@yahoo.com"), "p.a@yahoo.com")
        self.assertEqual(RA.norm_instrument(" Payer@okhdfc\n"), "payer@okhdfc")


class TestConsumerIntegration(unittest.TestCase):
    """The gate end-to-end: a signed capture only mints through the gate."""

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

    def receive(self, body, event_id):
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = SECRET  # read per call
        sig = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
        return WH.receive_razorpay(self.conn, raw_body=body, signature=sig,
                                   event_id=event_id, now=NOW)

    def capture_body(self, payment_id, vpa="payer@okhdfc"):
        return json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {
            "id": payment_id, "order_id": "order_1", "amount": 9900,
            "currency": "INR", "status": "captured", "method": "upi",
            "vpa": vpa, "captured_at": CAPTURED_AT}}}}).encode()

    def test_blocked_event_mints_nothing_and_advances(self):
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = SECRET
        self.receive(self.capture_body("pay_blocked"), "evt_b1")
        store = ok_store(referred=make_member(verified=False))  # hard-blocked
        res = WH.consume_pending(self.conn, attribute_fn=RA.make_attribute_fn(store, now=NOW), now=NOW)
        self.assertEqual((res["processed"], res["minted"], res["skipped"]), (1, 0, 1))
        self.assertEqual(RL.balance_paise(self.conn, "TSAP-R-1", now=NOW)["lifetime_credited_paise"], 0)

    def test_eligible_event_mints_flat_constant(self):
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = SECRET
        self.receive(self.capture_body("pay_ok"), "evt_b2")
        res = WH.consume_pending(self.conn, attribute_fn=RA.make_attribute_fn(ok_store(), now=NOW), now=NOW)
        self.assertEqual((res["processed"], res["minted"]), (1, 1))
        w = RL.balance_paise(self.conn, "TSAP-R-1", now=NOW)
        self.assertEqual((w["pending_paise"], w["lifetime_credited_paise"]), (5000, 5000))

    def test_transient_store_failure_holds_cursor(self):
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = SECRET
        self.receive(self.capture_body("pay_flaky"), "evt_b3")

        class Flaky(FakeStore):
            def order_for_payment(self, payment_id):
                raise ConnectionError("store down")
        with self.assertRaises(ConnectionError):
            WH.consume_pending(self.conn, attribute_fn=RA.make_attribute_fn(Flaky(), now=NOW), now=NOW)
        # Cursor held: the next run with a healthy store still mints.
        res = WH.consume_pending(self.conn, attribute_fn=RA.make_attribute_fn(ok_store(), now=NOW), now=NOW)
        self.assertEqual((res["processed"], res["minted"]), (1, 1))


if __name__ == "__main__":
    unittest.main()

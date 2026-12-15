"""Paid membership checkout (₹200 tier): the flag, the happy path, and every
failure path, proven against the mock provider.

What this suite is allowed to prove: no network call leaves the process (the
socket is blocked for the whole module), no real gateway is contacted, no money
moves, and nothing is granted except for a captured payment that matches one
order exactly. Disposable stores; no live data.
"""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import os
import socket
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

MOCK_SECRET = "membership-suite-secret"


@pytest.fixture(scope="module")
def M():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("membership-checkout")
    import main
    return main


@pytest.fixture(autouse=True)
def no_external_network(monkeypatch):
    """The checkout must never reach a gateway in this suite: prove it by blocking."""
    def forbidden(*args, **kwargs):
        raise AssertionError("The membership suite must not open a network connection")
    monkeypatch.setattr(socket.socket, "connect", forbidden)


class Fixture:
    """One fictional member per test, plus a clean payment ledger to restore."""

    def __init__(self, main_module, monkeypatch):
        import paypro
        self.M = main_module
        self.PP = paypro
        self.n = 0
        monkeypatch.setenv("PAY_MEMBERSHIP_CHECKOUT_ENABLED", "true")
        monkeypatch.setenv("PAY_MEMBERSHIP_PROVIDER", "mock")
        monkeypatch.setenv("MEMBERSHIP_MOCK_SECRET", MOCK_SECRET)
        monkeypatch.setenv("APP_ENV", "test")
        self._orders = copy.deepcopy(list(paypro.PAY_ORDERS))
        self._users = copy.deepcopy(list(main_module.DB_USERS))
        self._payments = copy.deepcopy(list(main_module.DB_PAYMENTS))
        self._index = dict(paypro.PAYMENT_INDEX)
        self._receipts = dict(paypro.RECEIPTS)
        self.client = TestClient(main_module.app)

    def member(self, credits: int = 0) -> dict:
        import hardening as H
        self.n += 1
        tsap = "MEMCHK%03d" % self.n
        user = {"tsap_id": tsap, "name": "Fictional Member %d" % self.n,
                "phone": "90000000%02d" % self.n, "credits": credits,
                "plan": "FREE", "is_approved": True}
        self.M.DB_USERS.append(user)
        self.M._reindex_users()
        self.tokens = getattr(self, "tokens", {})
        self.tokens[tsap] = {"x-tsap-token": H.sign_token(tsap)}
        return user

    def auth(self, user: dict) -> dict:
        return dict(self.tokens[str(user["tsap_id"])])

    def admin(self) -> dict:
        import hardening as H
        return {"x-admin-key": os.environ.get("ADMIN_KEY") or H.ADMIN_KEY}

    def create(self, user: dict, **extra) -> dict:
        body = {"tsap_id": user["tsap_id"]}
        body.update(extra)
        r = self.client.post("/api/pay/membership/order", json=body, headers=self.auth(user))
        assert r.status_code == 200, r.text
        return r.json()

    def restore(self):
        self.PP.PAY_ORDERS[:] = self._orders
        self.M.DB_USERS[:] = self._users
        self.M.DB_PAYMENTS[:] = self._payments
        self.PP.PAYMENT_INDEX.clear()
        self.PP.PAYMENT_INDEX.update(self._index)
        self.PP.RECEIPTS.clear()
        self.PP.RECEIPTS.update(self._receipts)
        self.M._reindex_users()


@pytest.fixture
def fx(M, monkeypatch):
    f = Fixture(M, monkeypatch)
    yield f
    f.restore()


def _sign(order_ref: str, payment_id: str, status: str, amount_paise: int, secret: str = MOCK_SECRET) -> str:
    payload = "%s|%s|%s|%s" % (order_ref, payment_id, status, int(amount_paise))
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def _webhook(order: dict, *, payment_id="mockpay_TEST1", status="captured",
             amount_paise=20000, currency="INR", secret=MOCK_SECRET):
    body = json.dumps({"event": "payment.captured", "provider_order_id": order["provider_order_id"],
                       "order_ref": order["id"], "payment_id": payment_id, "status": status,
                       "amount_paise": amount_paise, "currency": currency}).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return body, {"x-mock-signature": signature}


def _order(fx: Fixture, order_id: str) -> dict:
    import membership_checkout as MCHECK
    return MCHECK.get_order(order_id)


def _membership(fx: Fixture, user: dict) -> dict:
    import membership
    return membership.status(user)


# --- flag OFF: the checkout does not exist for a visitor ---------------------

def test_every_membership_route_is_404_while_the_flag_is_off(M, monkeypatch):
    import paypro
    monkeypatch.setenv("PAY_MEMBERSHIP_CHECKOUT_ENABLED", "")
    monkeypatch.setenv("MEMBERSHIP_MOCK_SECRET", MOCK_SECRET)
    c = TestClient(M.app)
    orders_before = copy.deepcopy(list(paypro.PAY_ORDERS))
    assert c.get("/api/pay/membership/config").status_code == 404
    assert c.post("/api/pay/membership/order", json={"tsap_id": "ANYONE"}).status_code == 404
    assert c.post("/api/pay/membership/verify", json={"order_id": "pay_ord_00001"}).status_code == 404
    assert c.get("/api/pay/membership/status/pay_ord_00001").status_code == 404
    assert c.post("/api/pay/membership/webhook/mock", content=b"{}").status_code == 404
    # A hidden route leaves no trace in the money ledger.
    assert list(paypro.PAY_ORDERS) == orders_before


def test_free_launch_payment_config_is_unchanged_by_the_new_routes(fx):
    r = fx.client.get("/api/pay/config")
    assert r.status_code == 200
    body = r.json()
    assert "membership" not in body
    assert body["plans"]


# --- order creation ---------------------------------------------------------

def test_order_is_server_priced_and_ignores_a_client_amount(fx):
    user = fx.member()
    d = fx.create(user, amount=1, price=1, final_amount=1, amount_paise=100)
    order = d["order"]
    assert order["final_amount"] == 200
    assert order["amount"] == 200
    assert order["ref"] == "MEMBER_200"
    assert d["checkout"]["amount_paise"] == 20000
    assert order["status"] == "created"


def test_provider_without_credentials_fails_closed_and_creates_no_order(fx, monkeypatch):
    user = fx.member()
    before = len(fx.PP.PAY_ORDERS)
    monkeypatch.delenv("MEMBERSHIP_MOCK_SECRET", raising=False)
    r = fx.client.post("/api/pay/membership/order", json={"tsap_id": user["tsap_id"]},
                       headers=fx.auth(user))
    assert r.status_code == 400
    assert len(fx.PP.PAY_ORDERS) == before
    assert fx.M._find_user(user["tsap_id"])["credits"] == 0


def test_a_real_gateway_without_keys_fails_closed(fx, monkeypatch):
    """The checkout is provider-agnostic: switching the provider is one env var,
    and an unconfigured gateway is 'not available yet', never a fake checkout."""
    user = fx.member()
    monkeypatch.setenv("PAY_MEMBERSHIP_PROVIDER", "razorpay")
    for key in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY", "RAZORPAY_KEY_SECRET", "RAZORPAY_SECRET"):
        monkeypatch.delenv(key, raising=False)
    r = fx.client.post("/api/pay/membership/order", json={"tsap_id": user["tsap_id"]},
                       headers=fx.auth(user))
    assert r.status_code == 400
    cfg = fx.client.get("/api/pay/membership/config").json()
    assert cfg["provider"] == "razorpay" and cfg["provider_ready"] is False
    assert "RAZORPAY_KEY_ID" in cfg["provider_missing"]


def test_an_order_cannot_be_created_for_another_member(fx):
    mine = fx.member()
    theirs = fx.member()
    r = fx.client.post("/api/pay/membership/order", json={"tsap_id": theirs["tsap_id"]},
                       headers=fx.auth(mine))
    assert r.status_code in (401, 403)


# --- happy path -------------------------------------------------------------

def test_captured_webhook_grants_membership_exactly_once(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"])
    r = fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["granted"] is True

    order = _order(fx, d["order"]["id"])
    assert order["status"] == "paid"
    assert order["payment_id"] == "mockpay_TEST1"
    assert order["receipt"]["purpose"] == "membership"
    # The shared payment index now owns this provider payment.
    assert fx.PP.payment_id_owner("mockpay_TEST1") == order["id"]

    state = _membership(fx, user)
    assert state["active"] is True and state["code"] == "MEMBER_200"
    assert state["credits_granted"] == 12
    assert user["plan"] == "MEMBER_200"
    assert user["credits"] == 12
    # Core payment history (admin revenue, CSV export) sees the money.
    assert any(str(p.get("order_id")) == order["id"] for p in fx.M.DB_PAYMENTS)


def test_duplicate_webhook_never_grants_twice(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"])
    assert fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers).json()["granted"] is True
    for _ in range(3):
        r = fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
        assert r.status_code == 200
        assert r.json().get("duplicate") is True
        assert r.json().get("granted") is False
    assert user["credits"] == 12
    assert _order(fx, d["order"]["id"])["status"] == "paid"


def test_browser_return_grants_once_and_is_idempotent(fx):
    user = fx.member()
    d = fx.create(user)
    payload = {"order_id": d["order"]["id"], "provider_order_id": d["order"]["provider_order_id"],
               "payment_id": "mockpay_RETURN1", "status": "captured", "amount_paise": 20000,
               "currency": "INR", "signature": _sign(d["order"]["id"], "mockpay_RETURN1", "captured", 20000)}
    r = fx.client.post("/api/pay/membership/verify", json=payload, headers=fx.auth(user))
    assert r.status_code == 200, r.text
    assert r.json()["success"] is True
    assert user["credits"] == 12
    again = fx.client.post("/api/pay/membership/verify", json=payload, headers=fx.auth(user))
    assert again.status_code == 200
    assert again.json().get("duplicate") is True
    assert user["credits"] == 12


def test_status_endpoint_reports_the_membership_to_its_owner_only(fx):
    user = fx.member()
    other = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"])
    fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    ok = fx.client.get("/api/pay/membership/status/%s" % d["order"]["id"], headers=fx.auth(user))
    assert ok.status_code == 200
    assert ok.json()["membership"]["active"] is True
    denied = fx.client.get("/api/pay/membership/status/%s" % d["order"]["id"], headers=fx.auth(other))
    assert denied.status_code in (401, 403)


# --- failure paths ----------------------------------------------------------

def test_declined_payment_grants_nothing(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"], status="failed")
    r = fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    assert r.status_code == 200
    assert r.json()["granted"] is False
    assert _order(fx, d["order"]["id"])["status"] == "failed"
    assert user["credits"] == 0 and _membership(fx, user)["active"] is False


def test_abandoned_order_expires_and_a_late_payment_is_refused(fx):
    user = fx.member()
    d = fx.create(user)
    order = _order(fx, d["order"]["id"])
    order["created_at"] = (datetime.utcnow() - timedelta(hours=25)).strftime("%Y-%m-%dT%H:%M:%S")
    body, headers = _webhook(d["order"], payment_id="mockpay_LATE1")
    r = fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    assert r.status_code == 200
    assert r.json()["granted"] is False
    assert _order(fx, d["order"]["id"])["status"] == "expired"
    assert user["credits"] == 0


def test_amount_mismatch_is_refused_even_with_a_valid_signature(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"], amount_paise=100, secret=MOCK_SECRET)
    r = fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    assert r.status_code == 200
    assert r.json()["success"] is False and r.json()["reason"] == "amount_mismatch"
    assert user["credits"] == 0
    assert _order(fx, d["order"]["id"])["status"] == "created"


def test_currency_other_than_inr_is_refused(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"], currency="USD")
    r = fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    assert r.json()["success"] is False and r.json()["reason"] == "currency_mismatch"
    assert user["credits"] == 0


def test_forged_webhook_signature_is_rejected(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"], secret="attacker-secret")
    r = fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    assert r.status_code == 401
    assert _order(fx, d["order"]["id"])["status"] == "created"
    assert user["credits"] == 0


def test_forged_browser_return_is_rejected(fx):
    user = fx.member()
    d = fx.create(user)
    payload = {"order_id": d["order"]["id"], "provider_order_id": d["order"]["provider_order_id"],
               "payment_id": "mockpay_FAKE1", "status": "captured", "amount_paise": 20000,
               "currency": "INR", "signature": _sign(d["order"]["id"], "mockpay_FAKE1", "captured", 20000, "wrong")}
    r = fx.client.post("/api/pay/membership/verify", json=payload, headers=fx.auth(user))
    assert r.status_code == 400
    assert user["credits"] == 0


def test_one_payment_cannot_pay_two_orders(fx):
    first = fx.member()
    second = fx.member()
    a = fx.create(first)
    b = fx.create(second)
    body, headers = _webhook(a["order"], payment_id="mockpay_SHARED")
    assert fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers).json()["granted"] is True
    body2, headers2 = _webhook(b["order"], payment_id="mockpay_SHARED")
    r = fx.client.post("/api/pay/membership/webhook/mock", content=body2, headers=headers2)
    assert r.json()["success"] is False and r.json()["reason"] == "payment_already_used"
    assert second["credits"] == 0


def test_webhook_for_an_unknown_order_is_ignored(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"], payment_id="mockpay_ORPHAN1")
    body = body.replace(d["order"]["provider_order_id"].encode(), b"mockord_doesnotexist")
    headers = {"x-mock-signature": hmac.new(MOCK_SECRET.encode(), body, hashlib.sha256).hexdigest()}
    r = fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    assert r.status_code == 200
    assert r.json().get("ignored") is True
    assert user["credits"] == 0


def test_an_unverified_gateway_notification_never_grants(fx, monkeypatch):
    """CCAvenue-style payloads carry no MAC: unverified stays unfulfilled."""
    user = fx.member()
    monkeypatch.setenv("PAY_MEMBERSHIP_PROVIDER", "ccavenue")
    monkeypatch.setenv("CCAVENUE_WORKING_KEY", "test-working-key-123")
    monkeypatch.setenv("CCAVENUE_MERCHANT_ID", "1")
    monkeypatch.setenv("CCAVENUE_ACCESS_CODE", "x")
    import pay_providers as PROV
    # A CCAvenue notification can never verify itself (no MAC), so the adapter
    # reports it as unverified. Starting a payment is simulated so an order exists.
    monkeypatch.setattr(PROV.CcavenueProvider, "create_payment",
                        lambda self, **kw: {"ok": True, "provider_order_id": "cca_TESTORDER",
                                            "amount_paise": kw["amount_paise"], "currency": "INR",
                                            "checkout": {"kind": "cca_form"}})
    d = fx.create(user)
    monkeypatch.setattr(PROV.CcavenueProvider, "parse_webhook",
                        lambda self, raw_body, headers: {"ok": True, "reason": "", "event": "order_status",
                                                        "provider_order_id": "cca_TESTORDER",
                                                        "provider_payment_id": "", "amount_paise": 20000,
                                                        "currency": "INR", "status": PROV.UNVERIFIED})
    r = fx.client.post("/api/pay/membership/webhook/ccavenue", data={"encResp": "00"})
    assert r.status_code == 200, r.text
    assert r.json()["granted"] is False
    assert user["credits"] == 0
    assert _order(fx, d["order"]["id"])["status"] == "created"


# --- refund -----------------------------------------------------------------

def test_refund_reverses_the_exact_grant_and_is_idempotent(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"], payment_id="mockpay_REFUND1")
    fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    assert user["credits"] == 12

    r = fx.client.post("/api/admin/membership/%s/refund" % d["order"]["id"],
                       json={"reason": "customer_request"}, headers=fx.admin())
    assert r.status_code == 200, r.text
    assert r.json()["success"] is True
    order = _order(fx, d["order"]["id"])
    assert order["status"] == "refunded" and order["refund_id"].startswith("mockrefund_")
    assert user["credits"] == 0
    assert user["plan"] == "FREE"
    assert _membership(fx, user)["active"] is False
    assert any("credits -12" in item for item in order["refund_reversal"]["reversed"])

    again = fx.client.post("/api/admin/membership/%s/refund" % d["order"]["id"],
                           json={"reason": "again"}, headers=fx.admin())
    assert again.status_code == 200 and again.json().get("duplicate") is True
    assert user["credits"] == 0


def test_refund_needs_admin(fx):
    user = fx.member()
    d = fx.create(user)
    body, headers = _webhook(d["order"])
    fx.client.post("/api/pay/membership/webhook/mock", content=body, headers=headers)
    r = fx.client.post("/api/admin/membership/%s/refund" % d["order"]["id"],
                       json={"reason": "mine"}, headers=fx.auth(user))
    assert r.status_code == 403
    assert _order(fx, d["order"]["id"])["status"] == "paid"


def test_refund_of_an_unpaid_order_is_refused(fx):
    user = fx.member()
    d = fx.create(user)
    r = fx.client.post("/api/admin/membership/%s/refund" % d["order"]["id"],
                       json={"reason": "nothing paid"}, headers=fx.admin())
    assert r.status_code == 400
    assert r.json()["detail"] == "not_paid"


# --- the entitlement itself -------------------------------------------------

def test_membership_grant_is_idempotent_per_order():
    import membership
    user = {"tsap_id": "MEMCHKIDEMP", "credits": 0, "plan": "FREE"}
    first = membership.grant(user, "pay_ord_09999")
    assert first["ok"] is True and not first.get("duplicate")
    balance = user["credits"]
    again = membership.grant(user, "pay_ord_09999")
    assert again.get("duplicate") is True
    assert user["credits"] == balance


def test_revoking_one_order_leaves_a_later_membership_alone():
    import membership
    user = {"tsap_id": "MEMCHKREVOKE", "credits": 0, "plan": "FREE"}
    membership.grant(user, "pay_ord_00001")
    membership.revoke(user, "pay_ord_00001")
    assert user["plan"] == "FREE"
    membership.grant(user, "pay_ord_00002")
    late = membership.revoke(user, "pay_ord_00001")
    assert late.get("reversed") == []
    assert user["plan"] == "MEMBER_200"
    assert membership.status(user)["order_id"] == "pay_ord_00002"

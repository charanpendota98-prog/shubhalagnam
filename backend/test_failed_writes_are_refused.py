#!/usr/bin/env python3
"""A route that changes money or access must not answer success when its own write failed.

Four routes on main called `_persist_core_state()` and ignored the return:

    /api/pay/verify                        the payment is verified, the record is not
    /api/pay/webhook                       a 2xx stops the provider's retry
    /api/admin/payments/{order_id}/confirm the operator is told a manual payment is recorded
    /api/verification/{tsap_id}/request    the badge renders as recorded either way

The refund route was the fifth and is fixed separately (#1017, main.py:18818).

Each test here replaces the writer with a function returning False - the write fails and
nothing else does - and asserts the route REFUSES rather than reporting success. That is
the failure direction on purpose: asserting that a successful write lands is a different
property, and for an unpaid order the route correctly does not force a snapshot at all.

Run from the repository root:  python backend/test_failed_writes_are_refused.py
Synthetic members and isolated stores only.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("failed-writes-refused"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-failed-writes-secret-" + "x" * 32,
    "ADMIN_KEY": "pytest-failed-writes-admin-" + "x" * 32,
})

from fastapi.testclient import TestClient  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402
import paypro as PP  # noqa: E402
import safety  # noqa: E402

C = TestClient(M.app)
H_ADMIN = {"x-admin-key": H.ADMIN_KEY}


def as_member(tsap_id):
    return {"Authorization": f"Bearer {H.sign_token(tsap_id)}"}
PASS = 0
FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  ok: {name}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} {detail}")


class failing_write:
    """The write fails and nothing else does. Restored on the way out, always."""

    def __enter__(self):
        self._original = M._persist_core_state
        M._persist_core_state = lambda *a, **k: False
        return self

    def __exit__(self, *exc):
        M._persist_core_state = self._original
        return False


def member(tsap_id="MV8001", **extra):
    user = {
        "tsap_id": tsap_id, "full_name": "Synthetic Failed Write", "gender": "male",
        "status": "active", "approved": True, "email": f"{tsap_id.lower()}@example.test",
        "email_verified": True, "phone": "9000000001", "credits": 3,
        "profile": {}, "verification": {},
    }
    user.update(extra)
    M.DB_USERS.append(user)
    return user


print("== /api/pay/verify refuses when its own write fails ==")
member("MV8001")
PP.PAY_ORDERS.append({"id": "POF1", "tsap_id": "MV8001", "status": "pending",
                      "mode": "razorpay", "final_amount": 199})
_orig_verify = PP.verify_payment
PP.verify_payment = lambda *a, **k: {"success": True, "duplicate": False,
                                     "receipt": {"tsap_id": "MV8001", "payment_id": "pay_f1", "amount": 199}}
try:
    with failing_write():
        r = C.post("/api/pay/verify", json={"order_id": "POF1", "razorpay_order_id": "o",
                                            "razorpay_payment_id": "p", "razorpay_signature": "s"},
                   headers=as_member("MV8001"))
finally:
    PP.verify_payment = _orig_verify
check("a verified payment whose record did not save is not reported as success",
      r.status_code != 200, f"status {r.status_code} {r.text[:200]}")
check("the refusal tells the member not to pay again", "pay again" in r.text.lower(),
      f"body {r.text[:200]}")

print("== /api/pay/webhook refuses so the provider retries ==")
_orig_wsig = PP.verify_webhook_signature
_orig_whandle = PP.handle_razorpay_webhook
PP.verify_webhook_signature = lambda raw, sig: True
PP.handle_razorpay_webhook = lambda event: {"ok": True, "duplicate": False, "ignored": False,
                                            "receipt": {"pay_order_id": "POF2", "payment_id": "pay_f2",
                                                        "amount": 199}}
try:
    with failing_write():
        r = C.post("/api/pay/webhook", content=b'{"event":"payment.captured"}',
                   headers={"X-Razorpay-Signature": "s", "X-Razorpay-Event-Id": "evt_f2"})
finally:
    PP.verify_webhook_signature = _orig_wsig
    PP.handle_razorpay_webhook = _orig_whandle
check("a fulfilled webhook whose record did not save answers a retryable failure",
      r.status_code >= 500, f"status {r.status_code} {r.text[:200]}")

print("== /api/admin/payments/{id}/confirm refuses when its own write fails ==")
_orig_confirm = PP.confirm_manual
PP.confirm_manual = lambda order_id, utr: {"success": True, "duplicate": False,
                                           "receipt": {"utr": utr, "amount": 199, "tsap_id": "MV8001"}}
try:
    with failing_write():
        r = C.post("/api/admin/payments/POF3/confirm", headers=H_ADMIN, json={"utr": "UTR000000001"})
finally:
    PP.confirm_manual = _orig_confirm
check("a confirmed manual payment whose record did not save is not reported as success",
      r.status_code != 200, f"status {r.status_code} {r.text[:200]}")
check("the refusal says the record did not save", "saved" in r.text.lower(), f"body {r.text[:200]}")

print("== the verification request refuses when its own write fails ==")
member("MV8002", gender="female")
_orig_setver = safety.set_verification
safety.set_verification = lambda u, kind: (True, "phone", None)
_orig_badge = safety.verification_badge
safety.verification_badge = lambda u: {"telugu": "x", "next_step_telugu": "y"}
try:
    with failing_write():
        r = C.post("/api/verify/request",
                   json={"tsap_id": "MV8002", "kind": "phone"},
                   headers=as_member("MV8002"))
finally:
    safety.set_verification = _orig_setver
    safety.verification_badge = _orig_badge
check("a verification whose record did not save is not reported as success",
      r.status_code != 200, f"status {r.status_code} {r.text[:200]}")
check("the refusal invites a retry rather than claiming the badge", "try again" in r.text.lower(),
      f"body {r.text[:200]}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)

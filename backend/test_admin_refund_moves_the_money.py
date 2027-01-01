#!/usr/bin/env python3
"""An admin refund must move the money, not merely answer 200.

The route at /api/admin/payments/{order_id}/refund had no test that reads back what it
wrote: the only refund coverage named the member request flow, and the admin route was
exercised only by the generic CSRF/auth sweep, which asserts who may call it and never
what it changes. So an admin could click refund and nothing in the suite would notice if
the order never left "paid".

The assertions here read the order and the wallet back out of the store after the call.
The response body is not evidence; the store is.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("admin-refund-money"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-admin-refund-secret-" + "x" * 32,
    "ADMIN_KEY": "pytest-admin-refund-admin-" + "x" * 32,
})

from fastapi.testclient import TestClient  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402
import paypro as PP  # noqa: E402

C = TestClient(M.app)
H_ADMIN = {"x-admin-key": H.ADMIN_KEY}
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


def make_paid_order(order_id="PO9001", amount=199):
    order = {
        "id": order_id, "tsap_id": "MV9001", "purpose": "plan", "status": "paid",
        "mode": "manual_upi", "final_amount": amount, "amount": amount,
        "created_at": "2026-01-01T00:00:00", "paid_at": "2026-01-01T00:05:00",
        "payment_id": "pay_test_9001",
    }
    PP.PAY_ORDERS.append(order)
    return order


def store_order(order_id="PO9001"):
    return next((o for o in PP.PAY_ORDERS if o.get("id") == order_id), None)


print("== a refund moves the order out of paid, and the store says so ==")
make_paid_order()
before = dict(store_order())
r = C.post("/api/admin/payments/PO9001/refund", headers=H_ADMIN,
           json={"reason": "customer_request", "note": "UTR 123456789012"})
check("the route accepts the refund", r.status_code == 200, f"status {r.status_code} {r.text[:160]}")
after = store_order()
check("the order is no longer paid", after and after.get("status") == "refunded",
      f"status is {after.get('status') if after else 'missing'!r}")
check("a refund id was recorded on the order", bool(after and after.get("refund_id")),
      f"refund_id {after.get('refund_id') if after else 'missing'!r}")
check("the refund time was recorded", bool(after and after.get("refunded_at")))
check("the amount was not silently changed", after and int(after.get("final_amount", 0)) == int(before["final_amount"]))

print("== a second refund of the same order does not move money twice ==")
r2 = C.post("/api/admin/payments/PO9001/refund", headers=H_ADMIN,
            json={"reason": "again", "note": "UTR 123456789012"})
body = r2.json()
check("the duplicate is reported as a duplicate", body.get("duplicate") is True, f"body {str(body)[:160]}")
check("the order stays refunded once", store_order().get("status") == "refunded")

print("== an unpaid order is refused and is not moved ==")
PP.PAY_ORDERS.append({"id": "PO9002", "tsap_id": "MV9001", "status": "pending",
                      "mode": "manual_upi", "final_amount": 199})
r3 = C.post("/api/admin/payments/PO9002/refund", headers=H_ADMIN, json={"reason": "x", "note": "UTR 1"})
check("an unpaid order is refused", r3.status_code == 400, f"status {r3.status_code}")
check("an unpaid order keeps its status", store_order("PO9002").get("status") == "pending",
      f"status {store_order('PO9002').get('status')!r}")

print("== a refund whose record cannot be saved does not report success ==")
# The route calls _persist_core_state() after the money has already moved at the provider. If that
# save fails, the store still reads "paid" while the member's money is gone - the one state nobody
# can reconstruct later. So the route must not answer 200 for it. This is the assertion that was
# missing: the route ignored the return value entirely.
make_paid_order("PO9003")
_original_persist = M._persist_core_state
M._persist_core_state = lambda: False
try:
    r4 = C.post("/api/admin/payments/PO9003/refund", headers=H_ADMIN,
                json={"reason": "customer_request", "note": "UTR 999999999999"})
finally:
    M._persist_core_state = _original_persist
check("a refund whose record did not save is not reported as success", r4.status_code != 200,
      f"status {r4.status_code} {r4.text[:200]}")
check("the refusal says the money moved and the record did not", "saved" in r4.text.lower(),
      f"body {r4.text[:200]}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)

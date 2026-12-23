#!/usr/bin/env python3
"""A manual payment confirm and a refund are both on disk before the route says yes.

Same shape as `test_pay_verify_durable_write.py`, for the two routes beside it:

* `POST /api/admin/payments/{order_id}/confirm` - the manual-UPI fallback. An operator reads a
  UTR off a bank statement and confirms the order; the member's credits are the money.
* `POST /api/admin/payments/{order_id}/refund` - the reversal. If the reversal is not durable, a
  member is refunded in the provider's books and still holds the credits.

Both run in a subprocess that is killed with `os._exit` immediately after the route answers, so
`db_store`'s `atexit` flush cannot write the in-memory state on the route's behalf. The store is
then read back by a second process, which is the store a restart reads.

The pre-state is written to disk before the action, so a failure reads as "the change was never
written" rather than "the member is not in the store at all".

THE FINDING THAT SHAPES THE RED PROOF: like the verify path, both routes have more than one
durable writer - `fulfill_order`/`refund_order` force a core snapshot themselves, the security
middleware autosaves after a 2xx POST, and the route calls `_persist_core_state()` at the end. A
mutation that removes one of them is a no-op. The red proof in the commit removes all three.

Run with ``python tests/test_money_routes_durable_writes.py`` or under pytest.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

UID = "MV-DW-ROUTES"


def _env(tmp_path):
    env = os.environ.copy()
    env.update({
        "APP_ENV": "test",
        "TSAP_AUTH_MODE": "off",
        "WA_TEST_FAST": "1",
        "DEMO_SEED_ENABLED": "0",
        "AUTO_POST_ON_REGISTER": "false",
        "PYTHONPATH": HERE,
        "ADMIN_KEY": "durable-routes-admin-" + "x" * 32,
        # A merchant UPI id so the order can be created in manual mode without a gateway call.
        "PAY_UPI_ID": "durable-routes@upi",
        "RAZORPAY_VERIFY_CAPTURE": "0",
        "TSAP_DB_FILE": str(tmp_path / "core.json"),
        "TSAP_TOKEN_VERSIONS_FILE": str(tmp_path / "token-versions.json"),
        "MANA_VIVAHA_PAYPRO_FILE": str(tmp_path / "paypro.json"),
        "MANA_VIVAHA_REFERRAL_FILE": str(tmp_path / "referral.json"),
        "MANA_VIVAHA_SMART12_FILE": str(tmp_path / "smart12.json"),
        "MANA_VIVAHA_MONEY_AUDIT_FILE": str(tmp_path / "money-audit.jsonl"),
        "CONTROL_AUDIT_FILE": str(tmp_path / "control-audit.jsonl"),
        "MANA_VIVAHA_MEDIA_DIR": str(tmp_path / "media"),
    })
    return env


def _run(script, env):
    done = subprocess.run([sys.executable, "-c", script], cwd=HERE, env=env,
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


# One script does the setup for both cases: a member, an order, and the pre-state on disk.
def _fill(script, **values):
    for key, value in values.items():
        script = script.replace("__%s__" % key.upper(), str(value))
    return script


SETUP = '''
import os, sys
import main
import paypro as PP
u = {"tsap_id": "__UID__", "full_name": "Durable Routes", "gender": "Groom",
     "phone": "9876530091", "credits": 3, "plan": "FREE", "status": "approved"}
main.DB_USERS.append(u)
main._reindex_users()
created = PP.create_pay_order("__UID__", "credits", "S_99")
assert created.get("success"), created
order_id = created["pay_order"]["id"]
assert PP._persist()
assert main._persist_core_state(), "the pre-state must be on disk before the action"
print(order_id)
'''

CONFIRM = '''
import os, sys
import main
import paypro as PP
from testutil_client import TestClient
order_id = "__ORDER__"
client = TestClient(main.app, raise_server_exceptions=False)
reply = client.post("/api/admin/payments/%s/confirm" % order_id,
                    json={"utr": "123456789012"}, headers={"X-Admin-Key": os.environ["ADMIN_KEY"]})
assert reply.status_code == 200, reply.text
body = reply.json()
assert body.get("success"), body
print("confirmed", body.get("receipt", {}).get("amount"))
sys.stdout.flush()
os._exit(0)   # a crash, so db_store's atexit flush cannot write the state for the route
'''

READ_CONFIRMED = '''
import db_store
snap = db_store.load() or {}
u = next((x for x in (snap.get("users") or []) if x.get("tsap_id") == "__UID__"), None)
print("after restart credits:", (u or {}).get("credits"), "plan:", (u or {}).get("plan"))
assert u is not None
assert int(u.get("credits", 0) or 0) == 8, u
assert str(u.get("plan", "")) == "S_99", u
'''

REFUND = '''
import os, sys
import main
import paypro as PP
from testutil_client import TestClient
order_id = "__ORDER__"
client = TestClient(main.app, raise_server_exceptions=False)
reply = client.post("/api/admin/payments/%s/refund" % order_id,
                    json={"reason": "synthetic durable-write check", "note": "harness"},
                    headers={"X-Admin-Key": os.environ["ADMIN_KEY"]})
assert reply.status_code == 200, reply.text
body = reply.json()
assert body.get("success"), body
print("refunded", body.get("reversed"))
sys.stdout.flush()
os._exit(0)
'''

READ_REFUNDED = '''
import db_store
snap = db_store.load() or {}
u = next((x for x in (snap.get("users") or []) if x.get("tsap_id") == "__UID__"), None)
payments = [p for p in (snap.get("payments") or []) if str(p.get("tsap_id")) == "__UID__"]
print("after restart credits:", (u or {}).get("credits"), "payments:", len(payments),
      "statuses:", [p.get("status") for p in payments])
assert u is not None
assert int(u.get("credits", 0) or 0) == 3, ("the refund must have taken the credits back: %r" % (u,))
assert payments, "the payment record must still be on disk after a refund"
assert any(str(p.get("status") or "").lower() in ("refunded", "reversed") for p in payments), payments
'''


def test_a_manual_confirm_is_in_the_store_a_new_process_reads(tmp_path):
    env = _env(tmp_path)
    order_id = _run(_fill(SETUP, uid=UID), env).strip().splitlines()[-1]
    _run(_fill(CONFIRM, order=order_id), env)
    _run(_fill(READ_CONFIRMED, uid=UID), env)


def test_a_refund_is_in_the_store_a_new_process_reads(tmp_path):
    env = _env(tmp_path)
    order_id = _run(_fill(SETUP, uid=UID), env).strip().splitlines()[-1]
    _run(_fill(CONFIRM, order=order_id), env)
    _run(_fill(REFUND, order=order_id), env)
    _run(_fill(READ_REFUNDED, uid=UID), env)

#!/usr/bin/env python3
"""A verified payment must still be worth something after the process that took it is gone.

The census that produced this file found that deleting `_persist_core_state()` from
`/api/pay/verify` changed nothing in 1709 tests. The question this file answers is the one
behind that number: after a member pays, is their entitlement in the file a NEW process reads,
or only in the memory of the one that handled the payment?

WHAT THE CENSUS'S MUTATION COULD NOT SHOW, found while proving this test red. The verify path
has THREE durable writers, and the route's own call is the least load-bearing of them:

1. `paypro.fulfill_order` persists the core state itself, through
   `persist_core_or_restore`, after applying the benefit.
2. `main._security_middleware` autosaves the core state after any 2xx POST, PUT, PATCH or
   DELETE, and `db_store.save` writes immediately rather than debouncing when the debounce
   window has elapsed.
3. The route's `_persist_core_state()`.

So removing any one of them, or any two, leaves this test green - the remaining writer covers
it. That is why the census's mutation was green, and it means an assertion that claims to pin
the route's write specifically would be a comment with a semicolon. This test pins the PROPERTY
instead, and its red is proved by removing all three, which is quoted in the commit message.

The process is killed with `os._exit` after the route answers, so `atexit` - where db_store
registers a flush - never runs. Without that, a clean exit writes the in-memory state to disk
whatever the route did, and every mutation reads green.

The pre-state is written to disk deliberately before the payment, so a failure says "the
entitlement was never written" (credits 3, plan FREE) rather than "the member was never
written", which is a different and less useful thing.

Run with ``python tests/test_pay_verify_durable_write.py`` or under pytest.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _env(tmp_path):
    env = os.environ.copy()
    env.update({
        "APP_ENV": "test",
        "TSAP_AUTH_MODE": "off",
        "WA_TEST_FAST": "1",
        "DEMO_SEED_ENABLED": "0",
        "AUTO_POST_ON_REGISTER": "false",
        "PYTHONPATH": HERE,
        # No gateway keys in the environment: the order is created in manual-UPI mode, which
        # makes no network call. The keys are set INSIDE the script, after the order exists and
        # before /api/pay/verify, because that route refuses to verify anything while the server
        # is in manual mode - the refusal the manual path relies on.
        # The provider-side capture check would call Razorpay; this file is about our own
        # durable write, so the deliberately-isolated test setting is explicit.
        "RAZORPAY_VERIFY_CAPTURE": "0",
        # A merchant UPI id so the order can be created in manual mode without a gateway call.
        "PAY_UPI_ID": "durable-test@upi",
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
                          capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


VERIFY = '''
import hashlib, hmac, os
import hardening
import main
import paypro as PP
from testutil_client import TestClient

uid = "MV-DW-VERIFY"
u = {"tsap_id": uid, "full_name": "Durable Payer", "gender": "Groom",
     "phone": "9876500091", "credits": 3, "plan": "FREE", "status": "pending"}
main.DB_USERS.append(u)
main._reindex_users()
created = PP.create_pay_order(uid, "credits", "S_99")
assert created.get("success"), created
order_id = created["pay_order"]["id"]
order = PP.get_pay_order(order_id)
order["rzp_order_id"] = "order_durable_1"
assert PP._persist()
# The PRE-state goes to disk before the payment, so the read-back can tell "the entitlement
# was never written" from "the member was never written": without this the member is absent
# from the file entirely and the failure says the wrong thing.
assert main._persist_core_state()
os.environ["RAZORPAY_KEY_ID"] = "rzp_test_durable"
os.environ["RAZORPAY_KEY_SECRET"] = "durable-write-test-secret"
assert PP.pay_config()["mode"] == "razorpay", PP.pay_config()
signature = hmac.new(
    os.environ["RAZORPAY_KEY_SECRET"].encode(),
    b"order_durable_1|pay_durable_1", hashlib.sha256).hexdigest()
client = TestClient(main.app)
reply = client.post("/api/pay/verify", json={
    "order_id": order_id, "razorpay_order_id": "order_durable_1",
    "razorpay_payment_id": "pay_durable_1", "razorpay_signature": signature,
}, headers={"x-tsap-token": hardening.sign_token(uid)})
assert reply.status_code == 200, reply.text
body = reply.json()
assert body.get("success"), body
print("in-process credits:", u.get("credits"), "plan:", u.get("plan"))
# CRASH, deliberately: os._exit skips atexit, and db_store registers an atexit flush. A clean
# exit would write the in-memory state to disk no matter what the route did, which is why the
# same mutation reads green against a test that lets the process finish. A process that dies
# right after answering is the case the durable write exists for.
import sys
sys.stdout.flush()
os._exit(0)
'''

READ_BACK = '''
import db_store
snap = db_store.load() or {}
users = snap.get("users") or []
u = next((x for x in users if x.get("tsap_id") == "MV-DW-VERIFY"), None)
print("after restart credits:", (u or {}).get("credits"), "plan:", (u or {}).get("plan"))
assert u is not None, "the member is not in the store a new process reads: %r" % (users[:2],)
assert int(u.get("credits", 0) or 0) == 8, u
assert str(u.get("plan", "")) == "S_99", u
'''


def test_a_verified_payment_is_in_the_store_a_new_process_reads(tmp_path):
    env = _env(tmp_path)
    _run(VERIFY, env)
    _run(READ_BACK, env)

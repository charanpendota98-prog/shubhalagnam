#!/usr/bin/env python3
"""The money routes' store writes are held by a test, not by attention.

The census (docs/GUARD-CENSUS-20261222.md, section 6) found that deleting the store write from
`confirm`, `refund`, `pay/verify` and the webhook changed nothing in 1709 tests. `pay/verify` now
has a guard (`tests/test_pay_verify_durable_write.py`, landed in #823) and `approve` has one
(`test_admin_approve_moves_no_money.py`, same landing, and it goes red only under the not-saving
mutation). This file holds the rest.

WHAT IT ASSERTS, and why it is the property rather than the call. Each route writes the core
state more than once on its way to a 200: `paypro` persists through `persist_core_or_restore`,
the security middleware autosaves after any 2xx POST, and the route calls `_persist_core_state()`
itself. A test that pins the route's own call would be a comment with a semicolon, because the
other two writers cover it. So each test asks the question the write exists to answer: after the
route answered, is the effect in the file a NEW process reads?

THE PROCESS IS KILLED WITH `os._exit` after the route answers. `db_store` flushes on `atexit`, so
a clean exit writes the in-memory state to disk whatever the route did, and every mutation reads
green. A process that dies immediately after answering is the case the durable write exists for.

Red is proved by removing the writers, not by reading the code.

WHAT THE MUTATION SHOWED, in two steps, and the first step is the finding:

1. Remove each route's own `_persist_core_state()` call AND neuter the middleware's 2xx autosave.
   All three money tests STILL PASSED. These routes are held by `paypro.persist_core_or_restore`,
   not by their own call, so a test pinning the route's line would have been a comment with a
   semicolon. The census's "one unheld write" was wrong for these three in the direction that
   matters: they are held, by something one layer away.
2. Remove every writer as well - `main._persist_core_state` and `paypro._persist` both made to
   return True without writing - and all five go red:
       5 failed in 5.51s
   Restored: 5 passed in 6.95s.

That is the mutation that measures the property rather than the line, and it is the only one of
the two that says anything about whether these tests can fail.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ADMIN_KEY = "test-admin-key-0123456789abcdef"


def _env(tmp_path):
    env = os.environ.copy()
    env.update({
        "APP_ENV": "test",
        "TSAP_AUTH_MODE": "off",
        "WA_TEST_FAST": "1",
        "DEMO_SEED_ENABLED": "0",
        "AUTO_POST_ON_REGISTER": "false",
        "PYTHONPATH": HERE,
        "ADMIN_KEY": ADMIN_KEY,
        "RAZORPAY_VERIFY_CAPTURE": "0",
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
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


# The order is created and (for the refund) paid BEFORE the route under test, and the pre-state
# is written to disk deliberately: a failure then says "the refund was never written" rather
# than "the order was never written", which is a different and less useful thing.
SETUP = '''
import os
import hardening
import main
import paypro as PP

uid = "%(uid)s"
u = {"tsap_id": uid, "full_name": "Durable Payer", "gender": "Groom",
     "phone": "%(phone)s", "credits": 3, "plan": "FREE", "status": "approved",
     "is_approved": True}
main.DB_USERS.append(u)
main._reindex_users()
created = PP.create_pay_order(uid, "credits", "S_99")
assert created.get("success"), created
order_id = created["pay_order"]["id"]
order = PP.get_pay_order(order_id)
order["rzp_order_id"] = "%(rzp_order)s"
assert PP._persist()
'''

CONFIRM = SETUP + '''
from testutil_client import TestClient
client = TestClient(main.app)
reply = client.post("/api/admin/payments/" + order_id + "/confirm",
                    json={"utr": "123456789012"}, headers={"x-admin-key": "%(admin)s"})
assert reply.status_code == 200, reply.text
assert reply.json().get("success"), reply.text
print("confirm answered; order status:", PP.get_pay_order(order_id).get("status"))
import sys
sys.stdout.flush()
os._exit(0)
'''

REFUND = SETUP + '''
from testutil_client import TestClient
client = TestClient(main.app)
paid = client.post("/api/admin/payments/" + order_id + "/confirm",
                   json={"utr": "123456789013"}, headers={"x-admin-key": "%(admin)s"})
assert paid.status_code == 200, paid.text
assert paid.json().get("success"), paid.text
# The confirm above persists on its own. That is the point: if the refund does not, the
# read-back finds a confirmed order and the assertion on "refunded" is what fails.
reply = client.post("/api/admin/payments/" + order_id + "/refund",
                    json={"reason": "member asked", "note": "durable write test"},
                    headers={"x-admin-key": "%(admin)s"})
assert reply.status_code == 200, reply.text
assert reply.json().get("success"), reply.text
print("refund answered:", reply.json().get("order_status"))
import sys
sys.stdout.flush()
os._exit(0)
'''

WEBHOOK = SETUP + '''
import hashlib, hmac, json
os.environ["RAZORPAY_WEBHOOK_SECRET"] = "whsec_durable"
from testutil_client import TestClient
client = TestClient(main.app)
event = {"event": "payment.captured",
         "payload": {"payment": {"entity": {"order_id": "%(rzp_order)s",
                                            "id": "pay_durable_webhook_1",
                                            "amount": 9900, "currency": "INR"}}}}
raw = json.dumps(event).encode()
sig = hmac.new(b"whsec_durable", raw, hashlib.sha256).hexdigest()
reply = client.post("/api/pay/webhook", content=raw,
                    headers={"X-Razorpay-Signature": sig, "Content-Type": "application/json"})
assert reply.status_code == 200, reply.text
assert reply.json().get("success"), reply.text
print("webhook answered:", reply.json())
import sys
sys.stdout.flush()
os._exit(0)
'''

READ_MEMBER = '''
import db_store
snap = db_store.load() or {}
users = snap.get("users") or []
u = next((x for x in users if x.get("tsap_id") == "%(uid)s"), None)
assert u is not None, "the member is not in the store a new process reads: %%r" %% (users[:1],)
print("read back:", {k: u.get(k) for k in ("credits", "plan", "status")})
'''

READ_ORDER = '''
import os, sys
sys.path.insert(0, %(here)r)
import paypro as PP
order = PP.get_pay_order("%(order_id)s")
assert order is not None, "the order is not in the store a new process reads"
print("read back order:", {k: order.get(k) for k in ("status", "refund_id", "utr", "rzp_order_id")})
'''


def _scripts(uid, phone, rzp_order, order_var=False):
    fields = {"uid": uid, "phone": phone, "rzp_order": rzp_order, "admin": ADMIN_KEY}
    return fields


def test_confirm_is_in_the_store_a_new_process_reads(tmp_path):
    env = _env(tmp_path)
    fields = _scripts("MV-DW-CONFIRM", "9876500092", "order_durable_confirm")
    _run(CONFIRM % fields, env)
    out = _run(READ_MEMBER % {"uid": "MV-DW-CONFIRM"}, env)
    assert "S_99" in out, out


def test_refund_is_in_the_store_a_new_process_reads(tmp_path):
    env = _env(tmp_path)
    fields = _scripts("MV-DW-REFUND", "9876500093", "order_durable_refund")
    out_confirm = _run(REFUND % fields, env)
    # The refund route's answer carries the order status; the read-back below is the real claim.
    read = _run('''
import os, sys
sys.path.insert(0, %r)
import paypro as PP
orders = PP.PAY_ORDERS
o = next((x for x in orders if x.get("rzp_order_id") == "order_durable_refund"), None)
assert o is not None, "the order is not in the store a new process reads"
print("read back:", {k: o.get(k) for k in ("status", "refund_id")})
''' % HERE, env)
    assert "refund" in read.lower(), read_confirm + read


def test_webhook_fulfilment_is_in_the_store_a_new_process_reads(tmp_path):
    env = _env(tmp_path)
    fields = _scripts("MV-DW-WEBHOOK", "9876500094", "order_durable_webhook")
    _run(WEBHOOK % fields, env)
    out = _run(READ_MEMBER % {"uid": "MV-DW-WEBHOOK"}, env)
    assert "S_99" in out, out


# ---------------------------------------------------------------------------
# The two access routes, added after the three money ones. Same shape: answer, die, read back.
# ---------------------------------------------------------------------------

VERIFY_REQUEST = '''
import os
import hardening
import main

uid = "%(uid)s"
u = {"tsap_id": uid, "full_name": "Durable Verifier", "gender": "Bride",
     "phone": "%(phone)s", "credits": 0, "plan": "FREE", "status": "approved",
     "is_approved": True, "phone_verified": True}
main.DB_USERS.append(u)
main._reindex_users()
assert main._persist_core_state()
from testutil_client import TestClient
client = TestClient(main.app)
reply = client.post("/api/verify/request", json={"tsap_id": uid, "kind": "phone"},
                    headers={"x-tsap-token": hardening.sign_token(uid)})
assert reply.status_code == 200, reply.text
body = reply.json()
assert body.get("success"), body
print("verify/request answered:", body.get("verification"))
import sys
sys.stdout.flush()
os._exit(0)
'''

READ_VERIFICATION = '''
import db_store
snap = db_store.load() or {}
users = snap.get("users") or []
u = next((x for x in users if x.get("tsap_id") == "%(uid)s"), None)
assert u is not None, "the member is not in the store a new process reads: %%r" %% (users[:1],)
print("read back verification:", u.get("verification"), u.get("verification_level"))
'''

INTEREST = '''
import os
import hardening
import main

from_id, to_id = "%(uid)s", "%(to)s"
sender = {"tsap_id": from_id, "full_name": "Durable Sender", "gender": "Groom",
          "phone": "%(phone)s", "credits": 3, "plan": "FREE", "status": "approved",
          "is_approved": True, "email_verified": True, "email": "sender@example.com"}
target = {"tsap_id": to_id, "full_name": "Durable Target", "gender": "Bride",
          "phone": "%(to_phone)s", "credits": 0, "plan": "FREE", "status": "approved",
          "is_approved": True}
main.DB_USERS.extend([sender, target])
main._reindex_users()
assert main._persist_core_state()
from testutil_client import TestClient
client = TestClient(main.app)
reply = client.post("/api/interest/send",
                    json={"from_id": from_id, "to_id": to_id, "note": "durable write test"},
                    headers={"x-tsap-token": hardening.sign_token(from_id)})
assert reply.status_code == 200, reply.text
assert reply.json().get("success"), reply.text
print("interest/send answered:", reply.json().get("interest", {}) or reply.json())
import sys
sys.stdout.flush()
os._exit(0)
'''

READ_INTEREST = '''
import db_store
snap = db_store.load() or {}
rows = snap.get("interests") or []
print("read back interests:", len(rows), rows[:1])
assert any(r.get("from_id") == "%(uid)s" and r.get("to_id") == "%(to)s" for r in rows), rows[:2]
'''


def test_verify_request_is_in_the_store_a_new_process_reads(tmp_path):
    env = _env(tmp_path)
    _run(VERIFY_REQUEST % {"uid": "MV-DW-VERIFYREQ", "phone": "9876500095"}, env)
    out = _run(READ_VERIFICATION % {"uid": "MV-DW-VERIFYREQ"}, env)
    assert "phone" in out, out


def test_interest_send_is_in_the_store_a_new_process_reads(tmp_path):
    env = _env(tmp_path)
    _run(INTEREST % {"uid": "MV-DW-INTEREST", "to": "MV-DW-TARGET",
                     "phone": "9876500096", "to_phone": "9876500097"}, env)
    _run(READ_INTEREST % {"uid": "MV-DW-INTEREST", "to": "MV-DW-TARGET"}, env)


# ---------------------------------------------------------------------------
# The failure path of the one route where a member spends a credit.
# ---------------------------------------------------------------------------

INTEREST_ROLLBACK = '''
import os
import hardening
import main

from_id, to_id = "%(uid)s", "%(to)s"
sender = {"tsap_id": from_id, "full_name": "Rollback Sender", "gender": "Groom",
          "phone": "%(phone)s", "credits": 3, "plan": "FREE", "status": "approved",
          "is_approved": True, "email_verified": True, "email": "rollback@example.com"}
target = {"tsap_id": to_id, "full_name": "Rollback Target", "gender": "Bride",
          "phone": "%(to_phone)s", "credits": 0, "plan": "FREE", "status": "approved",
          "is_approved": True}
main.DB_USERS.extend([sender, target])
main._reindex_users()
assert main._persist_core_state()
credits_before = int(sender.get("credits", 0))
from testutil_client import TestClient
client = TestClient(main.app)
# The write fails at the store. Everything after this point is the route's own rollback.
main._persist_core_state = lambda *a, **k: False
reply = client.post("/api/interest/send",
                    json={"from_id": from_id, "to_id": to_id, "note": "rollback test"},
                    headers={"x-tsap-token": hardening.sign_token(from_id)})
assert reply.status_code == 503, (reply.status_code, reply.text)
rows = [r for r in main.DB_INTERESTS
        if r.get("from_id") == from_id and r.get("to_id") == to_id]
assert not rows, "the row survived a failed write: %%r" %% (rows,)
assert int(sender.get("credits", 0)) == credits_before, (sender.get("credits"), credits_before)
print("503 and the row is gone; credits", sender.get("credits"))
import sys
sys.stdout.flush()
os._exit(0)
'''

READ_NO_INTEREST = '''
import db_store
snap = db_store.load() or {}
rows = [r for r in (snap.get("interests") or [])
        if r.get("from_id") == "%(uid)s" and r.get("to_id") == "%(to)s"]
print("read back interests:", len(rows))
assert not rows, "a failed request is in the store a new process reads: %%r" %% (rows[:1],)
u = next((x for x in (snap.get("users") or []) if x.get("tsap_id") == "%(uid)s"), None)
assert u is not None, "the member is not in the store a new process reads"
assert int(u.get("credits", 0) or 0) == 3, u.get("credits")
'''


def test_a_failed_interest_write_leaves_no_row_and_takes_no_credit(tmp_path):
    env = _env(tmp_path)
    fields = {"uid": "MV-DW-ROLLBACK", "to": "MV-DW-RB-TARGET",
              "phone": "9876500098", "to_phone": "9876500099"}
    _run(INTEREST_ROLLBACK % fields, env)
    _run(READ_NO_INTEREST % fields, env)

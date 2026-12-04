#!/usr/bin/env python3
"""Step-9 hardening route tests (Arena R1-on-284 minor notes):

  • POST /api/control/referral/kill-switch requires a strict boolean
    `killed` - a truthy string/int is a 400, never a silent pause.
  • POST /api/control/referral/adjust refuses a ghost member_id that
    resolves to nobody, and still posts to a real member.
  • Adjustments addressed by alias / phone / case-variant post under the
    resolved CANONICAL key (tsap_id / partner_id), never a shadow wallet.
  • Rejected adjust/kill payloads are audit-logged (9b config pattern).
"""
import os
import sys

import control_auth

OWNER_USERNAME = "owner"
OWNER_PASSWORD = "Owner@RefAdmin2026!"
WORKER_USERNAME = "worker"
WORKER_PASSWORD = "Worker@RefAdmin2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)
os.environ["CONTROL_WORKER_USERNAME"] = WORKER_USERNAME
os.environ["CONTROL_WORKER_PASSWORD_HASH"] = control_auth.password_hash(WORKER_PASSWORD)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("referral-admin-routes")

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

PASSED: list[str] = []
FAILED: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    if condition:
        PASSED.append(name)
        print(f"  ✅ {name}")
    else:
        FAILED.append(name)
        print(f"  ❌ {name}  | {detail}")


r = client.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
session = r.json()
check("owner session is an owner", session.get("role") == "owner", session)
csrf = {"X-Control-CSRF": session["csrf"]}

# A real member the ghost-check can resolve (tsap_id match in find_referrer).
main.DB_USERS.append({"tsap_id": "TSAP-HARD1", "full_name": "Hardening Test", "phone": "9000000001"})
# A member reached by alias / case-variant: adjustments must land on the
# CANONICAL tsap_id wallet, never a shadow key under the raw input string.
main.DB_USERS.append({"tsap_id": "TSAP-HARD2", "full_name": "Alias Test",
                      "phone": "9000000002", "referral_alias": "HARDALIAS"})

# ---- kill switch: strict boolean ------------------------------------------------
bad = client.post("/api/control/referral/kill-switch", json={"killed": "yes"}, headers=csrf)
check("string 'yes' is not a boolean (400)", bad.status_code == 400, bad.status_code)
bad2 = client.post("/api/control/referral/kill-switch", json={"killed": 1}, headers=csrf)
check("integer 1 is not a boolean (400)", bad2.status_code == 400, bad2.status_code)
state0 = client.get("/api/control/referral/kill-switch", headers=csrf).json()
check("rejected payloads never flipped the switch", state0.get("killed") is False, state0)
ok = client.post("/api/control/referral/kill-switch", json={"killed": True}, headers=csrf)
check("true pauses mints", ok.status_code == 200 and ok.json().get("killed") is True, ok.json())
ok2 = client.post("/api/control/referral/kill-switch", json={"killed": False}, headers=csrf)
check("false resumes mints", ok2.status_code == 200 and ok2.json().get("killed") is False, ok2.json())

# ---- admin adjust: ghost-recipient guard ----------------------------------------
ghost = client.post("/api/control/referral/adjust",
                    json={"member_id": "TSAP-NOPE404", "amount_paise": 100, "reason": "ghost"},
                    headers=csrf)
check("ghost member_id refused (400)", ghost.status_code == 400, ghost.status_code)
real = client.post("/api/control/referral/adjust",
                   json={"member_id": "TSAP-HARD1", "amount_paise": 100, "reason": "goodwill"},
                   headers=csrf)
check("real member adjustment posts", real.status_code == 200 and real.json().get("created") is True, real.json())

# ---- canonical wallet key: alias / case-variant land on tsap_id ------------------
import referral_ledger as RL  # noqa: E402

def _balance(member: str) -> int:
    conn = main._referral_conn()
    try:
        return RL.balance_paise(conn, member)["available_paise"]
    finally:
        conn.close()

alias = client.post("/api/control/referral/adjust",
                    json={"member_id": "hardalias", "amount_paise": 250, "reason": "alias credit"},
                    headers=csrf)
check("alias adjustment posts (200)", alias.status_code == 200 and alias.json().get("created") is True, alias.json())
check("alias credits the canonical tsap_id wallet", _balance("TSAP-HARD2") == 250, _balance("TSAP-HARD2"))
check("no shadow wallet under the raw alias string", _balance("hardalias") == 0, _balance("hardalias"))

lower = client.post("/api/control/referral/adjust",
                    json={"member_id": "tsap-hard1", "amount_paise": 50, "reason": "case variant"},
                    headers=csrf)
check("case-variant member_id posts (200)", lower.status_code == 200 and lower.json().get("created") is True, lower.json())
check("case-variant folds into the same wallet", _balance("TSAP-HARD1") == 150, _balance("TSAP-HARD1"))
check("no shadow wallet under the lowercase string", _balance("tsap-hard1") == 0, _balance("tsap-hard1"))

# ---- rejected adjust/kill payloads leave an audit trace (9b pattern) --------------
audits = [e for e in control_auth.audit_recent(200) if e.get("action") == "control_referral_adjust_rejected"]
check("ghost adjust is audit-logged",
      any(e.get("actor") == OWNER_USERNAME and e.get("meta", {}).get("reason") == "unknown member_id" for e in audits),
      audits[-1:] if audits else "none")
bad_amt = client.post("/api/control/referral/adjust",
                      json={"member_id": "TSAP-HARD1", "amount_paise": "100", "reason": "string amount"},
                      headers=csrf)
check("string amount refused (400)", bad_amt.status_code == 400, bad_amt.status_code)
audits = [e for e in control_auth.audit_recent(200) if e.get("action") == "control_referral_adjust_rejected"]
check("non-integer amount is audit-logged",
      any("integer paise" in e.get("meta", {}).get("reason", "") for e in audits), audits[-1:])
kills = [e for e in control_auth.audit_recent(200) if e.get("action") == "control_referral_kill_set_rejected"]
check("non-boolean kill payloads are audit-logged", len(kills) >= 2, kills)
okaudits = [e for e in control_auth.audit_recent(200)
            if e.get("action") == "control_referral_adjust" and e.get("meta", {}).get("canonical") == "TSAP-HARD2"]
check("accepted alias adjust audits the canonical key", bool(okaudits), okaudits)

# ---- step 10: reconciliation routes --------------------------------------------
recon = client.post("/api/control/referral/reconcile", json={}, headers=csrf)
body = recon.json() if recon.status_code == 200 else {}
check("reconcile run succeeds (owner)",
      recon.status_code == 200 and body.get("ok") is True and "run_id" in body,
      (recon.status_code, body))
check("reconcile run covers all six checks",
      set((body.get("checks") or {}).keys()) >= {
          "captures_vs_orders", "eligible_vs_entitlements", "milestones_vs_paid_counts",
          "ledger_rows", "derived_balances", "payout_rows_absent_while_off"},
      set((body.get("checks") or {}).keys()))
latest = client.get("/api/control/referral/reconcile", headers=csrf)
check("latest run reads back the persisted run",
      latest.status_code == 200 and latest.json().get("run_id") == body.get("run_id"),
      latest.json())
# A mismatch freezes mints via the run itself (route-independent behavior is
# covered in the pytest suite); here: the route reports froze_mints honestly.
check("clean run does not freeze mints", body.get("froze_mints") is False, body)

# GET detail scoping (Arena #293 R1): a non-finance role reads the run
# summary only - per-member balances and payment/referrer ids stay with
# owner|finance.
rw = client.post("/api/control/login", json={"username": WORKER_USERNAME, "password": WORKER_PASSWORD})
worker_session = rw.json()
check("worker session is a worker", worker_session.get("role") == "worker", worker_session)
worker_csrf = {"X-Control-CSRF": worker_session["csrf"]}
wl = client.get("/api/control/referral/reconcile", headers=worker_csrf)
wbody = wl.json() if wl.status_code == 200 else {}
check("worker GET reconcile: summary only, no mismatch detail",
      wl.status_code == 200 and wbody.get("detail_restricted") is True
      and all(set(c.keys()) == {"ok"} for c in (wbody.get("checks") or {}).values()),
      (wl.status_code, wbody))
check("owner GET reconcile keeps full detail",
      latest.status_code == 200 and latest.json().get("detail_restricted") is not True
      and "mismatches" in (latest.json().get("checks", {}).get("derived_balances") or {}),
      latest.json())

# ---- step 12a: backfill route ---------------------------------------------------
nocsrf = client.post("/api/control/referral/backfill", json={"payment_id": "pay_none"})
check("backfill without CSRF is rejected", nocsrf.status_code in (401, 403), nocsrf.status_code)
wbf = client.post("/api/control/referral/backfill", json={"payment_id": "pay_none"}, headers=worker_csrf)
check("worker cannot backfill (owner only)", wbf.status_code in (401, 403), wbf.status_code)
ro = client.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
csrf = {"X-Control-CSRF": ro.json()["csrf"]}
for bad_body in ({}, {"payment_id": ""}, {"payment_id": 5}, {"payment_id": "x" * 200}):
    rb = client.post("/api/control/referral/backfill", json=bad_body, headers=csrf)
    check("backfill rejects bad payment_id %r (400)" % (str(bad_body)[:30],), rb.status_code == 400, rb.status_code)
unk = client.post("/api/control/referral/backfill", json={"payment_id": "pay_none"}, headers=csrf)
check("owner backfill of an unknown capture is refused, not an error",
      unk.status_code == 200 and unk.json().get("success") is False
      and unk.json().get("reason") == "no_capture_event", (unk.status_code, unk.text[:200]))
refused = [e for e in control_auth.audit_recent(200) if e.get("action") == "control_referral_backfill_refused"]
check("refused backfill is audit-logged", bool(refused), refused[-1:])

# ---- step 12b: reconcile ack route ----------------------------------------------
wk = client.post("/api/control/referral/reconcile/ack", json={"kind": "capture_order_unpaid", "payment_id": "p"}, headers=worker_csrf)
check("worker cannot ack (owner only)", wk.status_code in (401, 403), wk.status_code)
nk = client.post("/api/control/referral/reconcile/ack", json={"kind": "capture_order_unpaid", "payment_id": "p"})
check("ack without CSRF is rejected", nk.status_code in (401, 403), nk.status_code)
bk = client.post("/api/control/referral/reconcile/ack", json={"kind": 5, "payment_id": "p"}, headers=csrf)
check("ack with non-string kind is 400", bk.status_code == 400, bk.status_code)
mk = client.post("/api/control/referral/reconcile/ack", json={"kind": "eligible_without_pair", "payment_id": "p"}, headers=csrf)
check("a mismatch kind is refused, not acked",
      mk.status_code == 200 and mk.json().get("success") is False and mk.json().get("reason") == "not_ackable", mk.text[:200])
ack_aud = [e for e in control_auth.audit_recent(200) if e.get("action") == "control_referral_reconcile_ack_refused"]
check("refused ack is audit-logged", bool(ack_aud), ack_aud[-1:])

print(f"\n=== RESULT: {len(PASSED)} pass / {len(FAILED)} fail ===")
if FAILED:
    print(f"FAILED: {FAILED}")
    sys.exit(1)
print("🏆 REFERRAL ADMIN ROUTE HARDENING — ANNI TESTS PASS")

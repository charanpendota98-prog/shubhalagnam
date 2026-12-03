#!/usr/bin/env python3
"""Step-9 hardening route tests (Arena R1-on-284 minor notes):

  • POST /api/control/referral/kill-switch requires a strict boolean
    `killed` - a truthy string/int is a 400, never a silent pause.
  • POST /api/control/referral/adjust refuses a ghost member_id that
    resolves to nobody, and still posts to a real member.
"""
import os
import sys

import control_auth

OWNER_USERNAME = "owner"
OWNER_PASSWORD = "Owner@RefAdmin2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)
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

print(f"\n=== RESULT: {len(PASSED)} pass / {len(FAILED)} fail ===")
if FAILED:
    print(f"FAILED: {FAILED}")
    sys.exit(1)
print("🏆 REFERRAL ADMIN ROUTE HARDENING — ANNI TESTS PASS")

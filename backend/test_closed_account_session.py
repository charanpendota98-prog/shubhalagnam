"""A closed account signs in, and reaches only the closed screen.

The promise made when a member closes an account is "until that date you can sign
in and take the account back". This test holds both halves of it together:

* sign-in resolves for a closed account, and says so;
* the credential it returns opens NO member route - not the profile, not the
  erasure preview, not the match list - only the closed screen and the restore;
* restoring from the closed screen hands back a live session in the same action.

Run from the repository root with the backend dependencies installed:
    python backend/test_closed_account_session.py

Isolated stores, synthetic member, nothing sent.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
import secrets as _secrets
os.environ["ADMIN_KEY"] = "test-only-" + _secrets.token_urlsafe(32)
from test_storage import isolate_test_stores  # noqa: E402

STATE_ROOT = Path(isolate_test_stores("closed-account-session"))
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402
import main  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  OK   " if condition else "  FAIL ") + name + (("  | " + str(detail)) if detail and not condition else ""))


CID = "MV-CLOSED-0001"
NAME = "Synthetic Closed Person"
PHONE = "9100022233"
EMAIL = "closed.person@example.invalid"
PASSWORD = "Synthetic-Close-Pass-7741"


def closed_member() -> dict:
    return {
        "tsap_id": CID, "full_name": NAME, "gender": "Bride", "age": 29,
        "phone": PHONE, "email": EMAIL, "email_verified": True,
        "status": "approved", "is_approved": True, "approved": True, "is_active": True,
        "is_banned": False, "credits": 2, "plan": "FREE", "wallet": 0,
        "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "B.Tech", "job": "Engineer", "salary": "6-8 LPA", "height": "5'6\"",
        "marital_status": "Never Married", "star": "Rohini", "rasi": "Taurus",
        "about_myself": "Synthetic member used by the closed-account session test.",
        "dob": "1997-01-01", "photo_url": "", "photo_urls": [],
        "password_hash": main._hash_password_blocking(PASSWORD),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


print("\nA CLOSED ACCOUNT SIGNS IN AND REACHES ONLY THE CLOSED SCREEN\n")

U = closed_member()
main.DB_USERS.append(U)

with TestClient(main.app, raise_server_exceptions=False) as client:
    # 1. The member closes the account, exactly as the screen does.
    live = sign_token(CID)
    r = client.post("/api/user/delete-account",
                    json={"tsap_id": CID, "intent": "delete", "reason": "synthetic test"},
                    headers=bearer(live))
    check("delete-account closes the account", r.status_code == 200, r.text[:200])
    due = str((r.json().get("erasure") or {}).get("due_at") or "")
    check("the member is told the erasure date", bool(due), r.text[:200])
    check("the account is closed, not yet erased",
          str(U.get("status") or "") == "deleted" and not main.ERASURE.is_erased(U), U.get("status"))

    # 2. Sign-in resolves, and the answer is the closed screen - not a session.
    r = client.post("/api/auth/login-password", json={"phone": PHONE, "password": PASSWORD})
    check("a closed account can sign in", r.status_code == 200, r.text[:300])
    data = r.json() if r.status_code == 200 else {}
    check("sign-in says the account is closed", bool(data.get("account_closed")), data.keys())
    check("sign-in says the credential is closed-only", data.get("closed_only") is True, data.get("closed_only"))
    check("sign-in returns no profile", data.get("profile") is None, data.get("profile"))
    check("sign-in returns the erasure date",
          str((data.get("account_closed") or {}).get("due_at") or "") == due,
          (data.get("account_closed") or {}).get("due_at"))
    # Cookie sessions are on, so the credential arrives as the session cookie and
    # the body token is empty by design. Read whichever the deployment used.
    closed_token = str(data.get("auth_token") or client.cookies.get("mv_member_session") or "")
    check("sign-in returns a credential for the closed screen", bool(closed_token), closed_token[:8])
    check("the closed credential is scoped closed",
          str((main.verify_token(closed_token) or {}).get("scope") or "") == "closed",
          main.verify_token(closed_token))

    # 3. That credential opens nothing else.
    r = client.get(f"/api/user/erasure-preview?tsap_id={CID}", headers=bearer(closed_token))
    check("the closed credential cannot read the erasure preview", r.status_code in (401, 403), r.status_code)
    r = client.get(f"/api/matches/smart-alerts?tsap_id={CID}", headers=bearer(closed_token))
    check("the closed credential cannot read the member's data", r.status_code in (401, 403), r.status_code)
    r = client.get(f"/api/user/restore-visibility?tsap_id={CID}", headers=bearer(closed_token))
    check("the closed credential cannot restore by GET", r.status_code in (401, 403, 404, 405), r.status_code)

    # 4. It opens the closed screen.
    r = client.get("/api/user/closed-state", headers=bearer(closed_token))
    check("the closed screen answers with the date", r.status_code == 200 and
          str(r.json().get("due_at") or "") == due, r.text[:200])
    body = r.json() if r.status_code == 200 else {}
    check("the closed screen states the phone rule in both languages",
          bool(body.get("message_en")) and bool(body.get("message_te")) and body.get("phone_held") is True,
          body.keys())
    r = client.get("/api/user/closed-state", headers=bearer(sign_token(CID)))
    check("a live session cannot use the closed screen", r.status_code == 401, r.status_code)

    # 5. Restore is the way back, and it finishes in one action.
    r = client.post("/api/user/restore-visibility", json={"tsap_id": CID}, headers=bearer(closed_token))
    check("the closed credential can restore its own account", r.status_code == 200, r.text[:300])
    restored = r.json() if r.status_code == 200 else {}
    check("restoring from the closed screen cancels the erasure",
          restored.get("erasure_cancelled") is True, restored.get("erasure_cancelled"))
    restored_token = str(restored.get("auth_token") or client.cookies.get("mv_member_session") or "")
    check("restoring hands back a live session", bool(restored_token) and
          restored.get("session_restored") is True, restored.keys())
    check("the restored credential is an ordinary member session",
          str((main.verify_token(restored_token) or {}).get("scope") or "") == "user",
          main.verify_token(restored_token))
    check("the account is no longer closed", main.ERASURE.is_pending(U) is False, U.get("erasure_state"))

    # 6. After the restore, sign-in is an ordinary sign-in again.
    r = client.post("/api/auth/login-password", json={"phone": PHONE, "password": PASSWORD})
    check("a restored account signs in normally", r.status_code == 200, r.text[:200])
    back = r.json() if r.status_code == 200 else {}
    check("a restored sign-in carries no closed marker", not back.get("account_closed"), back.get("account_closed"))
    check("a restored sign-in returns the profile",
          isinstance(back.get("profile"), dict) and back["profile"].get("tsap_id") == CID, back.get("profile"))
    r = client.get("/api/user/closed-state", headers=bearer(restored_token))
    check("a restored session cannot use the closed screen", r.status_code == 401, r.status_code)

print(f"\n{PASS and len(PASS) or 0} passed, {len(FAIL)} failed")
if FAIL:
    print("FAILED: " + ", ".join(FAIL))
sys.exit(1 if FAIL else 0)

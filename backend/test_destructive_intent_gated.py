"""The destructive delete branch is not reachable from the product yet.

`intent: "delete"` revokes every token and closes the account. No screen sends it,
no consent flow has been designed for it, and a caller who guesses the parameter
with a borrowed session should not be able to use it. It exists because the
erasure work is built on the real erasure, so it is kept - behind a flag that is
off unless the environment turns it on.

Two checks, and the first one is the red one: with the flag off, a token-holder
asking for deletion is refused and NOTHING changes - the row keeps its status and
the session still works. Before the gate existed that call returned 200, set
status deleted and revoked the token.

Run from the repository root with the backend dependencies installed:
    python backend/test_destructive_intent_gated.py

Synthetic members only, isolated stores only.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "0"      # the product default is ON; off is explicit
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("destructive-intent-gated")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token, verify_token  # noqa: E402
import main  # noqa: E402

TID = "GATE-001"
OTHER = "GATE-002"

PASS, FAIL = [], []


def check(name: str, ok: bool, detail: object = "") -> None:
    (PASS if ok else FAIL).append(name)
    print(("  ✅ " if ok else "  ❌ ") + name + (("  | " + str(detail)) if detail and not ok else ""))


def member(tsap_id: str, name: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": "Groom", "age": 30,
        "phone": phone, "email": f"{tsap_id.lower()}@test.invalid", "email_verified": True,
        "password_hash": "pbkdf2$gate$test-fake-0123456789abcdef", "status": "approved",
        "is_approved": True, "is_active": True, "is_banned": False, "credits": 3,
        "plan": "FREE", "wallet": 0, "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "B.Tech", "job": "Engineer", "height": "5'7\"", "marital_status": "Never Married",
        "photo_url": "", "photo_urls": [], "privacy_mode": "public",
        "created_at": "2026-12-01T00:00:00",
    }


def row(tid: str):
    return next((u for u in main.DB_USERS if u.get("tsap_id") == tid), None)


with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [member(TID, "Gate Test Member", "9100044441"),
                        member(OTHER, "Gate Other Member", "9100044442")]
    main.DB_INTERESTS[:] = [{"request_id": "REQ-GATE-1", "from_id": TID, "to_id": OTHER,
                             "from_name": "Gate Test Member", "to_name": "Gate Other Member",
                             "note": "gate test note", "observations": [], "status": "accepted",
                             "contact_shared": True, "credit_spent": 1, "credit_refunded": False,
                             "created_at": "2026-12-01T00:00:00"}]
    main._reindex_users()
    main._persist_core_state()
    token = sign_token(TID)
    auth = {"Authorization": "Bearer " + token}

    print("=== 1. Flag off (the product default): the destructive branch is refused ===")
    refused = client.post("/api/user/delete-account",
                          json={"tsap_id": TID, "reason": "privacy_other", "intent": "delete"},
                          headers=auth)
    check("refused with 403", refused.status_code == 403, refused.status_code)
    body = refused.json() if refused.headers.get("content-type", "").startswith("application/json") else {}
    detail = body.get("detail") if isinstance(body.get("detail"), dict) else {}
    check("the refusal names the reason and says nothing changed",
          detail.get("error") == "erasure_not_enabled"
          and "not changed" in str(detail.get("message_en", "")),
          detail)
    live = row(TID) or {}
    check("the row is untouched", live.get("status") == "approved" and live.get("is_active") is True
          and "deleted_at" not in live, {k: live.get(k) for k in ("status", "is_active", "deleted_at")})
    check("the session still works", bool(verify_token(token)), "token rejected after a refusal")
    check("the accepted contact was not revoked",
          main.DB_INTERESTS[0].get("status") == "accepted" and main.DB_INTERESTS[0].get("contact_shared") is True,
          main.DB_INTERESTS[0].get("status"))

    print("=== 2. A hide still works with the flag off (the shipped action) ===")
    hidden = client.post("/api/user/delete-account",
                         json={"tsap_id": TID, "reason": "privacy_other", "intent": "hide"},
                         headers=auth)
    check("hide accepted", hidden.status_code == 200, hidden.text[:160])
    check("the profile is hidden", (row(TID) or {}).get("status") == "deleted"
          and (row(TID) or {}).get("is_active") is False, (row(TID) or {}).get("status"))
    check("the hide session survives", bool(verify_token(token)), "hide ended the session")

    print("=== 3. Flag on: the erasure work can still reach the real branch ===")
    main.DB_USERS[:] = [member(TID, "Gate Test Member", "9100044441"),
                        member(OTHER, "Gate Other Member", "9100044442")]
    main._reindex_users()
    main._persist_core_state()
    token = sign_token(TID)
    os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
    try:
        erased = client.post("/api/user/delete-account",
                             json={"tsap_id": TID, "reason": "privacy_other", "intent": "delete"},
                             headers={"Authorization": "Bearer " + token})
        check("delete accepted with the flag on", erased.status_code == 200, erased.text[:160])
        check("the account is closed", (row(TID) or {}).get("status") == "deleted")
        check("the session was ended", not verify_token(token), "token still valid after delete")
    finally:
        os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "0"

print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILED: " + "; ".join(FAIL))
    sys.exit(1)

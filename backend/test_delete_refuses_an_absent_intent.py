"""A destructive route must not guess which action was asked for.

`POST /api/user/delete-account` carries two actions that look alike and mean
different things: `intent="hide"` closes the listing and keeps the record, and
`intent="delete"` closes it and schedules an erasure. The route used to default a
missing intent to "hide", so a caller that lost the field was quietly given the
gentler action - and because a hide writes status "deleted", the row then read as
deleted to every operator, every report and every staff screen while the person
was still entirely there. A store was found holding exactly that: one row with
status "deleted", a deleted_at and forty-eight populated fields, which is a hide
that looked like a failed erasure.

The route already refuses in the other direction - `intent="delete"` with
MANA_VIVAHA_ACCOUNT_ERASURE off raises 403 rather than quietly hiding, with the
comment that a caller who asked for deletion must not be told "hidden". This test
holds the same line for the case where the field is missing: refuse, name what
was expected, and change nothing.

Run from the repository root with the backend dependencies installed:
    python backend/test_delete_refuses_an_absent_intent.py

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
os.environ.pop("MANA_VIVAHA_ACCOUNT_ERASURE", None)   # the product default is ON
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("delete-refuses-an-absent-intent")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token, verify_token  # noqa: E402
import main  # noqa: E402

SILENT = "INTENT-001"      # asks for a close without saying which action it is
UNKNOWN = "INTENT-002"     # asks for an action that does not exist
HIDER = "INTENT-003"       # says "hide"
ERASER = "INTENT-004"      # says "delete"

PASS, FAIL = [], []


def check(name: str, ok: bool, detail: object = "") -> None:
    (PASS if ok else FAIL).append(name)
    print(("  ✅ " if ok else "  ❌ ") + name + (("  | " + str(detail)) if detail and not ok else ""))


def member(tsap_id: str, name: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": "Groom", "age": 30,
        "phone": phone, "email": f"{tsap_id.lower()}@test.invalid", "email_verified": True,
        "password_hash": "pbkdf2$intent$test-fake-0123456789abcdef", "status": "approved",
        "is_approved": True, "is_active": True, "is_banned": False, "credits": 2,
        "plan": "FREE", "wallet": 0, "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "B.Tech", "job": "Engineer", "height": "5'7\"", "marital_status": "Never Married",
        "photo_url": "", "photo_urls": [], "privacy_mode": "public",
        "created_at": "2026-12-01T00:00:00",
    }


def row(tid: str):
    return next((u for u in main.DB_USERS if u.get("tsap_id") == tid), None)


with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [member(SILENT, "Silent Caller", "9100055551"),
                        member(UNKNOWN, "Unknown Intent", "9100055552"),
                        member(HIDER, "Hiding Member", "9100055553"),
                        member(ERASER, "Erasing Member", "9100055554")]
    main.DB_INTERESTS[:] = []
    main._reindex_users()
    main._persist_core_state()

    def auth(tid: str) -> dict:
        return {"Authorization": "Bearer " + sign_token(tid)}

    print("=== 1. No intent: refused, and nothing changed ===")
    r = client.post("/api/user/delete-account",
                    json={"tsap_id": SILENT, "reason": "pausing_search"},
                    headers=auth(SILENT))
    check("a close with no intent is refused", r.status_code == 400, r.status_code)
    check("the refusal says what was expected",
          "intent" in str(r.text).lower() and "hide" in str(r.text).lower()
          and "delete" in str(r.text).lower(), r.text[:200])
    kept = row(SILENT) or {}
    check("the row keeps its status", kept.get("status") == "approved", kept.get("status"))
    check("no deleted_at was written", not kept.get("deleted_at"), kept.get("deleted_at"))
    check("no erasure was scheduled", not kept.get("erasure_state"), kept.get("erasure_state"))
    try:
        still = (verify_token(sign_token(SILENT)) or {}).get("tsap_id") == SILENT
    except Exception as exc:
        still = False
        print("    verify_token raised:", str(exc)[:120])
    check("the session still works", still)

    print("=== 2. An intent that is not one of the two: still refused, still unchanged ===")
    r = client.post("/api/user/delete-account",
                    json={"tsap_id": UNKNOWN, "reason": "pausing_search", "intent": "remove"},
                    headers=auth(UNKNOWN))
    check("an unknown intent is refused", r.status_code == 400, r.status_code)
    check("and the row is untouched", (row(UNKNOWN) or {}).get("status") == "approved",
          (row(UNKNOWN) or {}).get("status"))

    print("=== 3. An explicit hide still hides, and still schedules nothing ===")
    r = client.post("/api/user/delete-account",
                    json={"tsap_id": HIDER, "reason": "pausing_search", "intent": "hide"},
                    headers=auth(HIDER))
    check("hide succeeds", r.status_code == 200, r.text[:200])
    hidden = row(HIDER) or {}
    check("the row is closed", hidden.get("status") == "deleted", hidden.get("status"))
    check("deleted_at is written", bool(hidden.get("deleted_at")), hidden.get("deleted_at"))
    check("no erasure was scheduled by a hide", not hidden.get("erasure_state"),
          hidden.get("erasure_state"))

    print("=== 4. An explicit delete still schedules the erasure ===")
    r = client.post("/api/user/delete-account",
                    json={"tsap_id": ERASER, "reason": "privacy_other", "intent": "delete"},
                    headers=auth(ERASER))
    check("delete succeeds", r.status_code == 200, r.text[:200])
    erasing = row(ERASER) or {}
    check("the erasure is pending", erasing.get("erasure_state") == "pending",
          erasing.get("erasure_state"))
    check("the member is told the date", bool((r.json().get("erasure") or {}).get("due_at")),
          r.text[:200])

    print("=== 5. The row records which action closed it, on both branches ===")
    check("a hide records closed_action hide", (row(HIDER) or {}).get("closed_action") == "hide",
          (row(HIDER) or {}).get("closed_action"))
    check("a delete records closed_action delete", (row(ERASER) or {}).get("closed_action") == "delete",
          (row(ERASER) or {}).get("closed_action"))

    print("=== 6. The one reader reports it, and says unknown when the row has no field ===")
    # A row closed before the field existed: the shape the live store holds. It must read
    # "unknown", not "hide", because nothing can tell the two apart after the event.
    legacy = row(SILENT)
    legacy["status"] = "deleted"
    legacy["deleted_at"] = "2026-12-01T00:00:00"
    legacy.pop("closed_action", None)
    main._persist_core_state()
    real_is_admin = main.is_admin
    main.is_admin = lambda request: True
    try:
        hidden_audit = client.get("/api/control/member-audit/" + HIDER, headers=auth(HIDER)).json()
        legacy_audit = client.get("/api/control/member-audit/" + SILENT, headers=auth(SILENT)).json()
    finally:
        main.is_admin = real_is_admin
    check("the audit summary names a hide",
          (hidden_audit.get("summary") or {}).get("closed_action") == "hide",
          hidden_audit.get("summary"))
    check("a row with no field reads unknown, not hide",
          (legacy_audit.get("summary") or {}).get("closed_action") == "unknown",
          legacy_audit.get("summary"))

print()
print("%d passed, %d failed" % (len(PASS), len(FAIL)))
if FAIL:
    for name in FAIL:
        print("  failed:", name)
    sys.exit(1)

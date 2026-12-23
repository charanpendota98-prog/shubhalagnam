"""A phone held by a closed account refuses a fresh registration, until it is free.

The rule the member reads: during the fourteen days the number stays with the
closed account, the way back is restore, and only after the erasure runs does the
number become free for a new profile.

Before this, a closed row kept its phone while registration's duplicate-phone
refusal exempted closed rows, so the same number could start a second profile
while the first still held it - two rows on one number, login taking whichever
came first in the list, and a restore able to revive the closed row underneath a
member already using the new one.

Run from the repository root with the backend dependencies installed:
    python backend/test_pending_phone_held.py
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

STATE_ROOT = Path(isolate_test_stores("pending-phone-held"))
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402
import main  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  OK   " if condition else "  FAIL ") + name + (("  | " + str(detail)) if detail and not condition else ""))


HELD_PHONE = "9100033344"
RESTORED_PHONE = "9100055566"
PASSWORD = "Synthetic-Register-Pass-9921"


def closed_row(tsap_id: str, phone: str, name: str) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": "Bride", "age": 29,
        "phone": phone, "email": "", "email_verified": False,
        "status": "deleted", "is_approved": False, "approved": False, "is_active": False,
        "is_banned": False, "credits": 1, "plan": "FREE", "wallet": 0,
        "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "marital_status": "Never Married", "star": "Rohini", "rasi": "Taurus",
        "dob": "1997-01-01", "photo_url": "", "photo_urls": [],
        "deleted_at": now.isoformat(),
        "deletion_reason": "synthetic test",
        "erasure_state": "pending",
        "erasure_requested_at": now.replace(microsecond=0).isoformat(),
        "erasure_due_at": (now + timedelta(days=14)).replace(microsecond=0).isoformat(),
        "hidden_from_status": "approved", "hidden_from_is_approved": True,
        "hidden_from_approved": True,
        "password_hash": main._hash_password_blocking(PASSWORD),
        "created_at": (now - timedelta(days=40)).isoformat(),
    }


def registration_form(phone: str, name: str) -> dict:
    return {
        "gender": "Bride", "caste": "Reddy", "phone": phone, "password": PASSWORD,
        "full_name": name, "dob": "1997-01-01", "height": "5'6\"",
        "marital_status": "Never Married", "district": "Hyderabad", "state": "TS",
        "star": "Rohini", "rasi": "Taurus", "education": "B.Tech", "job": "Engineer",
        "salary": "6-8 LPA", "photo_private": "true", "voice_private": "true",
        "dob_correct": "true",
        "consent_confirmed": "true", "photo_consent_confirmed": "true",
    }


def held_error(response) -> str:
    try:
        body = response.json()
    except Exception:
        return ""
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict):
        return str(detail.get("error") or "")
    return str(body.get("error") or "")


print("\nA PHONE HELD BY A CLOSED ACCOUNT REFUSES A FRESH REGISTRATION\n")

HELD = closed_row("MV-HELD-0001", HELD_PHONE, "Synthetic Held Person")
RESTORED = closed_row("MV-HELD-0002", RESTORED_PHONE, "Synthetic Restored Person")
main.DB_USERS.extend([HELD, RESTORED])

with TestClient(main.app, raise_server_exceptions=False) as client:
    # 1. While the row is closed, the number cannot start a second profile.
    r = client.post("/api/register", data=registration_form(HELD_PHONE, "Synthetic Fresh Person"))
    check("a held number is refused", r.status_code == 409, (r.status_code, r.text[:200]))
    check("the refusal names the closed account, not a duplicate profile",
          held_error(r) == "phone_held_by_closed_account", r.text[:300])
    check("the refusal carries the erasure date",
          str((r.json().get("detail") or {}).get("due_at") or "") == HELD["erasure_due_at"],
          r.text[:300])
    check("the refusal says the way back in both languages",
          bool((r.json().get("detail") or {}).get("message_en"))
          and bool((r.json().get("detail") or {}).get("message_telugu")), r.text[:300])
    check("no second profile was created on that number",
          len([u for u in main.DB_USERS if str(u.get("phone") or "") == HELD_PHONE]) == 1,
          [u.get("tsap_id") for u in main.DB_USERS if str(u.get("phone") or "") == HELD_PHONE])

    # 2. After the erasure runs, the number is free.
    result = main._erase_account_now("MV-HELD-0001", source="test")
    check("the erasure ran", str(result.get("state") or "") in {"erased", "done", "ok"},
          result.get("state"))
    check("the erased row no longer holds the number", not str(HELD.get("phone") or ""),
          HELD.get("phone"))
    r = client.post("/api/register", data=registration_form(HELD_PHONE, "Synthetic Fresh Person"))
    check("the number is free after the erasure", held_error(r) != "phone_held_by_closed_account",
          (r.status_code, r.text[:200]))

    # 3. Restoring inside the window frees it too, without waiting.
    r = client.post("/api/user/restore-visibility", json={"tsap_id": "MV-HELD-0002"},
                    headers={"Authorization": f"Bearer {sign_token('MV-HELD-0002')}"})
    check("the closed account can be restored", r.status_code == 200, r.text[:200])
    r = client.post("/api/register", data=registration_form(RESTORED_PHONE, "Synthetic Restored Second"))
    check("a restored row still holds its own number",
          held_error(r) != "phone_held_by_closed_account", (r.status_code, r.text[:200]))

print(f"\n{PASS and len(PASS) or 0} passed, {len(FAIL)} failed")
if FAIL:
    print("FAILED: " + ", ".join(FAIL))
sys.exit(1 if FAIL else 0)

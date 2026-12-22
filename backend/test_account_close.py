"""A member can close their own account, and the close is not an erasure.

Run from the repository root with the backend dependencies installed:
    python backend/test_account_close.py

What is asserted, and why each one matters:
  1. the member's own control closes the account (intent delete): the profile comes
     off the site, every session ends, accepted contact access is revoked,
  2. the records are retained, and the receipt says so in both languages, because a
     close that promises erasure while the route keeps the data is a lie on the one
     screen where the member cannot check,
  3. the number stays bound to the closed account, so the same person cannot
     register again behind it, and the refusal says what to do instead of telling
     someone with a closed account to "please log in",
  4. closing is reversible: the member can sign in and restore, and the number is
     still theirs afterwards,
  5. the shipped screen sends the destructive intent, carries the retention sentence
     in both languages, and never says the data is erased.

Synthetic members only, isolated stores only, no external messaging.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("account-close")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token, verify_token  # noqa: E402
import main  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  ✅ " if condition else "  ❌ ") + name + (("  | " + str(detail)) if detail and not condition else ""))


MEMBER = "CLOSE-MEMBER-001"
OTHER = "CLOSE-MEMBER-002"
PHONE = "9100012345"
OTHER_PHONE = "9100012346"
PASSWORD = "Close@Account2026!"
NAME = "Close Test Member"


def member(tsap_id: str, name: str, phone: str, password_hash: str = "") -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": "Bride", "age": 29,
        "phone": phone, "email": f"{tsap_id.lower()}@test.invalid", "email_verified": True,
        "password_hash": password_hash, "status": "approved", "is_approved": True,
        "is_active": True, "is_banned": False, "credits": 3, "plan": "FREE", "wallet": 0,
        "caste": "Reddy", "district": "Hyderabad", "state": "TS", "education": "B.Tech",
        "job": "Engineer", "height": "5'6\"", "marital_status": "Never Married",
        "photo_url": "/photos/close-test.jpg", "photo_urls": ["/photos/close-test.jpg"],
        "photo_status": "approved", "photo_private": False, "privacy_mode": "public",
        "about_myself": "Synthetic member used by an isolated close-account test.",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }



def registration_payload() -> dict:
    """A registration that gets past the form gates to the phone decision."""
    return {
        "full_name": "Someone Else", "phone": PHONE, "password": "Another@Pass2026!",
        "gender": "Bride", "age": "29", "caste": "Reddy",
        "consent_confirmed": "true", "photo_consent_confirmed": "true",
    }


def registration_photo() -> tuple:
    """A real image, because registration refuses to reach the phone check without one."""
    from io import BytesIO
    from PIL import Image
    import random
    buffer = BytesIO()
    image = Image.new("RGB", (600, 800))
    pixels = image.load()
    random.seed(7)
    for y in range(800):
        for x in range(600):
            shade = random.randint(40, 220)
            pixels[x, y] = (shade, (shade * 3) % 256, (shade * 7) % 256)
    image.save(buffer, format="JPEG", quality=90)
    return ("photo.jpg", buffer.getvalue(), "image/jpeg")

def auth(tsap_id: str) -> dict:
    return {"Authorization": f"Bearer {sign_token(tsap_id)}"}


with TestClient(main.app, raise_server_exceptions=False) as client:
    pw_hash = main._hash_password_blocking(PASSWORD)
    me = member(MEMBER, NAME, PHONE, pw_hash)
    other = member(OTHER, "Close Test Other", OTHER_PHONE, pw_hash)
    main.DB_USERS[:] = [me, other]
    main.DB_INTERESTS[:] = [{
        "request_id": "CLOSE-REQ-1", "from_id": OTHER, "to_id": MEMBER,
        "from_name": "Close Test Other", "to_name": NAME, "note": "hello",
        "observations": [], "status": "accepted", "contact_shared": True,
        "credit_spent": 1, "credit_refunded": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status_at": datetime.now(timezone.utc).isoformat(),
    }]
    main.DB_SAVES[:] = []
    main.DB_BLOCKS[:] = []
    main.WA_QUEUE.clear()
    main._reindex_users()
    member_auth = auth(MEMBER)
    old_token = member_auth["Authorization"].split(" ", 1)[1]

    print("=== 1. The member closes their own account ===")
    closed = client.post("/api/user/delete-account",
                         json={"tsap_id": MEMBER, "intent": "delete", "reason": "close_account"},
                         headers=member_auth)
    body = closed.json() if closed.status_code == 200 else {}
    check("the close succeeds", closed.status_code == 200 and body.get("success") is True, closed.text[:200])
    check("the response says the account is closed, not merely hidden",
          body.get("account_status") == "closed" and body.get("intent") == "delete",
          {k: body.get(k) for k in ("account_status", "intent")})
    check("the session is ended", body.get("session_ended") is True, body.get("session_ended"))
    check("the accepted contact is revoked", body.get("contact_access_revoked") is True,
          body.get("contact_access_revoked"))
    check("the pre-close token no longer verifies", not verify_token(old_token))
    check("the accepted request row is closed for contact",
          all(i.get("contact_shared") is False for i in main.DB_INTERESTS), main.DB_INTERESTS)

    print("=== 2. The records are retained, and the receipt says so in both languages ===")
    check("the profile row still exists", any(u.get("tsap_id") == MEMBER for u in main.DB_USERS))
    check("the name is retained", me.get("full_name") == NAME, me.get("full_name"))
    check("the phone is retained", me.get("phone") == PHONE, me.get("phone"))
    check("the email is retained", bool(me.get("email")), me.get("email"))
    check("the photographs are retained", me.get("photo_url") == "/photos/close-test.jpg", me.get("photo_url"))
    check("the account is closed, not erased",
          me.get("status") == "deleted" and me.get("is_active") is False and not me.get("erasure_state"),
          {k: me.get(k) for k in ("status", "is_active", "erasure_state")})
    msg_en = str(body.get("message_en") or "")
    msg_te = str(body.get("message_telugu") or "")
    check("the English receipt states the retention",
          "We keep your name, phone, photographs and records" in msg_en, msg_en[:220])
    check("the Telugu receipt states the retention", "ఉంచుతాం" in msg_te, msg_te[:220])
    check("the receipt points at the privacy contact for erasure", "/privacy" in msg_en and "/privacy" in msg_te,
          msg_en[:220])
    check("the receipt does not claim the data was erased",
          not any(phrase in msg_en.lower() for phrase in
                  ("has been erased", "is erased", "data is erased", "records are erased")), msg_en[:220])
    check("the receipt does not claim the profile is merely hidden",
          "hidden from active public search" not in msg_en.lower(), msg_en[:160])

    print("=== 3. The number cannot be used to register again ===")
    # The registration endpoint cannot be driven to the phone decision in a test:
    # it refuses any photo without a detectable face, and faking a face to reach a
    # phone check would test the detector rather than the rule. So the refusal is
    # asserted directly, and the route is checked to use it.
    closed_refusal = main._closed_account_refusal(me)
    check("a closed account's number is refused", isinstance(closed_refusal, Exception)
          and getattr(closed_refusal, "status_code", 0) == 409, closed_refusal)
    detail = getattr(closed_refusal, "detail", {})
    detail = detail if isinstance(detail, dict) else {}
    check("the refusal is the closed-account one, not the generic duplicate",
          detail.get("reason") == "account_closed", detail)
    check("the refusal says how to get the account back, in both languages",
          "sign in" in str(detail.get("message_en", "")).lower() and bool(detail.get("message_te")), detail)
    check("a live account's number gets no such refusal", main._closed_account_refusal(other) is None)
    check("a profile that is merely inactive is refused too",
          main._closed_account_refusal({"status": "approved", "is_active": False}) is not None)
    check("no second profile exists on that number",
          len([u for u in main.DB_USERS if u.get("phone") == PHONE]) == 1)
    main_source = (BACKEND_DIR / "main.py").read_text(encoding="utf-8")
    check("the registration route consults the refusal before creating a profile",
          "_closed_account_refusal(_existing_phone_user)" in main_source
          and main_source.index("_closed_account_refusal(_existing_phone_user)")
          < main_source.index("abuse_log(\"duplicate_phone_register\""))

    print("=== 4. Closing is reversible, and the number stays theirs ===")
    login = client.post("/api/auth/login-password", json={"phone": PHONE, "password": PASSWORD})
    check("the member can sign in to a closed account", login.status_code == 200, login.text[:200])
    restored = client.post("/api/user/restore-visibility", json={"tsap_id": MEMBER}, headers=auth(MEMBER))
    check("the member can restore their own closed account", restored.status_code == 200, restored.text[:200])
    check("the profile is listed again", me.get("status") in {"approved", "active"}, me.get("status"))
    check("the number still belongs to that account after the restore",
          len([u for u in main.DB_USERS if u.get("phone") == PHONE]) == 1
          and main._closed_account_refusal(me) is None)

    print("=== 5. The shipped screen sends the intent and carries the retention sentence ===")
    page = (BACKEND_DIR.parent / "frontend" / "src" / "app" / "(telugu)" / "me" / "page-client.tsx")
    source = page.read_text(encoding="utf-8") if page.exists() else ""
    check("the account page exists in the tree", bool(source))
    check("the screen sends the destructive intent", 'intent: "delete"' in source, "intent not found")
    check("the screen carries the retention sentence in English",
          "We keep your name, phone, photographs and records" in source)
    check("the screen carries the retention sentence in Telugu", "ఉంచుతాం" in source)
    check("the screen asks the member to acknowledge that this is not an erasure request",
          "not a data-erasure request" in source and "డేటా తొలగింపు అభ్యర్థన కాదు" in source)
    check("the screen does not promise that the data is erased",
          "your data is erased" not in source.lower() and "డేటా తొలగించబడింది" not in source)
    # A refused close reports inside the dialog. An alert is a browser modal that
    # leaves the member standing on a confirmation with no next step, and the
    # session-ended refusals have to carry the way back in rather than telling
    # someone to sign in with no door to use.
    handler_start = source.index("const handleCloseAccount")
    handler_end = source.index("\n  };\n", handler_start)
    close_handler = source[handler_start:handler_end]
    check("the close handler reports a failure in the dialog, not in an alert",
          "alert(" not in close_handler, "alert( still in the close handler")
    check("the close handler marks a refusal that ended the session",
          "sessionEnded" in close_handler and "res.status === 401" in close_handler)
    check("the dialog offers the sign-in door, in both languages",
          'href="/login"' in source and "సైన్ ఇన్" in source)
    check("the refusal is written in both languages",
          "ఖాతాను మూసివేయలేకపోయాం" in close_handler and "The account could not be closed" in close_handler)

print()
print(f"{len(PASS)} passed, {len(FAIL)} failed")
if FAIL:
    for name in FAIL:
        print("  FAILED:", name)
    sys.exit(1)

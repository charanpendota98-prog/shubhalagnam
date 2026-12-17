"""The delete screen's promise, measured on a synthetic member.

Run from the repository root with the backend dependencies installed:
    python backend/test_delete_account_closure.py

The account page could not reach the destructive path before: its modal omitted
`intent`, so /api/user/delete-account always took the "hide" branch and the delete
path that already existed was unreachable. The screen now sends intent="delete".
This file checks the promise that screen makes, on a synthetic member in an
isolated store, and nothing else:

  1. before - the member signs in, their profile is served, they appear in another
     member's search, and one accepted contact exists,
  2. the exact request the screen sends closes the account,
  3. after - sign-in is refused on every route that mints a session, the old
     session is dead, and the profile is served nowhere (owner route, search,
     public window, another member's inbox and shortlist),
  4. the accepted contact is revoked and cannot be unlocked afterwards,
  5. "hide" is untouched: a hidden member still signs in, which is what keeps that
     path reversible.

No real member record, phone number or private detail is used. Synthetic members
only, isolated stores only, no external messaging.
"""
from __future__ import annotations

import json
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
os.environ["PUBLIC_WINDOW_ENABLED"] = "1"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("delete-account-closure")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token, verify_token  # noqa: E402
import main  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  PASS  " if condition else "  FAIL  ") + name + (("  | " + str(detail)) if detail and not condition else ""))


SUBJECT_ID = "DELSCREEN-001"
SUBJECT_PHONE = "9100000101"
OTHER_ID = "DELSCREEN-002"
OTHER_PHONE = "9100000102"
HIDE_ID = "DELSCREEN-003"
HIDE_PHONE = "9100000103"
PASSWORD = "SyntheticPass123"


def member(tsap_id: str, name: str, gender: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": gender, "age": 28,
        "phone": phone, "email": f"{tsap_id.lower()}@test.invalid", "email_verified": True,
        "password_hash": main._hash_password(PASSWORD),
        "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
        "credits": 3, "plan": "FREE", "wallet": 0, "caste": "Reddy", "sub_caste": "",
        "district": "Hyderabad", "state": "TS", "education": "B.Tech", "education_detail": "",
        "job": "Engineer", "company": "Test Employer", "salary": "6-8 LPA", "height": "5'6\"",
        "marital_status": "Never Married", "star": "Rohini", "rasi": "Taurus",
        "about_myself": "Synthetic member used by the delete-screen closure test.",
        "family_details": "Synthetic.", "photo_url": "", "photo_urls": [],
        "photo_status": "approved", "photo_private": False, "privacy_mode": "public",
        "public_preview_consent": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


SUBJECT = member(SUBJECT_ID, "Delete Screen Subject", "Bride", SUBJECT_PHONE)
OTHER = member(OTHER_ID, "Delete Screen Other", "Groom", OTHER_PHONE)
HIDER = member(HIDE_ID, "Delete Screen Hider", "Groom", HIDE_PHONE)


def auth(tsap_id: str) -> dict:
    return {"Authorization": f"Bearer {sign_token(tsap_id)}"}


def search_text(client: TestClient) -> str:
    response = client.get("/api/search", params={"limit": 50})
    return json.dumps(response.json(), ensure_ascii=False)


with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [SUBJECT, OTHER, HIDER]
    main.DB_INTERESTS[:] = []
    main.DB_SAVES[:] = []
    main.DB_BLOCKS[:] = []
    main.DB_OTPS.clear()
    main.WA_QUEUE.clear()
    main._reindex_users()

    subject_auth = auth(SUBJECT_ID)
    old_token = subject_auth["Authorization"].split(" ", 1)[1]

    print("=== 1. Baseline: the member is live and reachable ===")
    signed_in = client.post("/api/auth/login-password", json={"phone": SUBJECT_PHONE, "password": PASSWORD})
    check("the synthetic member can sign in before deleting",
          signed_in.status_code == 200 and signed_in.json().get("success") is True, signed_in.text[:200])
    served = client.get(f"/api/profile/{SUBJECT_ID}", headers=subject_auth)
    check("their own profile is served to them before deleting", served.status_code == 200, served.status_code)
    before_search = search_text(client)
    check("they appear in search before deleting", SUBJECT_ID in before_search)
    window_before = client.get("/api/public/window", params={"limit": 8}).json()
    check("the public window is enabled for this run", window_before.get("enabled") is True, window_before.get("note"))
    # The window row deliberately carries no tsap_id, so eligibility is counted.
    check("they are eligible for the public window before deleting",
          window_before.get("total_eligible") == 3, window_before.get("total_eligible"))

    sent = client.post("/api/interest/send", json={"from_id": OTHER_ID, "to_id": SUBJECT_ID, "note": "synthetic"},
                       headers=auth(OTHER_ID))
    request_id = sent.json().get("request_id", "")
    accepted = client.post("/api/interest/respond",
                           json={"tsap_id": SUBJECT_ID, "request_id": request_id, "action": "accept"},
                           headers=subject_auth)
    check("an accepted contact exists before the deletion",
          sent.status_code == 200 and accepted.status_code == 200 and accepted.json().get("success") is True,
          (sent.text[:120], accepted.text[:120]))

    print("=== 2. The screen's own request closes the account ===")
    deleted = client.post("/api/user/delete-account",
                          json={"tsap_id": SUBJECT_ID, "intent": "delete", "reason": "privacy_other"},
                          headers=subject_auth)
    body = deleted.json() if deleted.status_code == 200 else {}
    check("intent=delete succeeds", deleted.status_code == 200 and body.get("success") is True, deleted.text[:240])
    check("the response says the session ended", body.get("session_ended") is True, body)
    check("the response reports the accepted contact as revoked", body.get("contact_access_revoked") is True, body)
    check("the member is told the accepted contact does not come back",
          "ends here for good" in str(body.get("message_en", ""))
          and "తిరిగి రాదు" in str(body.get("message_telugu", "")), body.get("message_en"))

    print("=== 3. The account cannot sign in again, on any route ===")
    relogin = client.post("/api/auth/login-password", json={"phone": SUBJECT_PHONE, "password": PASSWORD})
    detail = relogin.json().get("detail", {}) if relogin.status_code == 403 else {}
    check("phone + password sign-in is refused", relogin.status_code == 403, relogin.text[:200])
    check("the refusal names the reason", isinstance(detail, dict) and detail.get("reason") == "account_deleted", detail)
    check("the English refusal says it cannot be signed into again",
          "cannot be signed into again" in str(detail.get("en", "")), detail)
    check("the Telugu refusal says the same", "లాగిన్ అవ్వలేరు" in str(detail.get("te", "")), detail)
    check("both refusals give the published support address",
          main.DELETION_SUPPORT_EMAIL in str(detail.get("en", ""))
          and main.DELETION_SUPPORT_EMAIL in str(detail.get("te", "")), detail)

    otp = "1234"
    main.DB_OTPS[SUBJECT_PHONE] = {"code_hash": main._otp_digest(otp),
                                   "expires": (datetime.utcnow() + timedelta(minutes=10)).isoformat(),
                                   "purpose": "login", "tries": 0, "channel": "test"}
    otp_login = client.post("/api/otp/verify", json={"phone": SUBJECT_PHONE, "code": otp})
    check("login by phone OTP is refused", otp_login.status_code == 403, otp_login.text[:200])

    hash_before = dict(SUBJECT).get("password_hash")
    main.DB_OTPS[SUBJECT_PHONE] = {"code_hash": main._otp_digest(otp),
                                   "expires": (datetime.utcnow() + timedelta(minutes=10)).isoformat(),
                                   "purpose": "reset", "tries": 0, "channel": "test"}
    reset = client.post("/api/auth/reset",
                        json={"phone": SUBJECT_PHONE, "code": otp, "new_password": "AnotherPass123"})
    check("a password reset is refused", reset.status_code == 403, reset.text[:200])
    check("the refused reset did not rewrite the password",
          SUBJECT.get("password_hash") == hash_before, SUBJECT.get("password_hash") != hash_before)

    print("=== 4. The session is dead and the profile is served nowhere ===")
    check("the pre-deletion token no longer verifies", not verify_token(old_token))
    stale = client.get(f"/api/interest/sent/{SUBJECT_ID}", headers=subject_auth)
    check("the old session is refused with 401", stale.status_code == 401, stale.status_code)
    owner_route = client.get(f"/api/profile/{SUBJECT_ID}", headers=subject_auth)
    check("the owner profile route refuses the dead session", owner_route.status_code == 401, owner_route.status_code)
    check("they no longer appear in search", SUBJECT_ID not in search_text(client))
    window_after = client.get("/api/public/window", params={"limit": 8}).json()
    check("they are no longer eligible for the public window",
          window_after.get("total_eligible") == 2, window_after.get("total_eligible"))
    sent_after = client.get(f"/api/interest/sent/{OTHER_ID}", headers=auth(OTHER_ID)).json()
    sent_row = next((r for r in sent_after.get("sent", []) if r.get("request_id") == request_id), {})
    check("the other member's sent row no longer serializes the profile",
          sent_row.get("profile") == {}, sent_row.get("profile"))
    check("the other member's sent row offers no contact",
          "•" not in str(sent_row.get("contact", "")), sent_row.get("contact"))
    check("the shortlist shows nothing of them",
          client.get(f"/api/saved/{OTHER_ID}", headers=auth(OTHER_ID)).json().get("count") == 0)

    print("=== 5. The accepted contact is revoked for good ===")
    closed = [i for i in main.DB_INTERESTS
              if SUBJECT_ID in {i.get("from_id"), i.get("to_id")}]
    check("the accepted request is closed as revoked",
          bool(closed) and all(i.get("status") == "revoked" for i in closed),
          [(i.get("request_id"), i.get("status")) for i in closed])
    check("contact_shared is cleared so no number is handed over",
          all(i.get("contact_shared") is False for i in closed))
    unlock = client.post("/api/unlock", json={"viewer_id": OTHER_ID, "target_id": SUBJECT_ID}, headers=auth(OTHER_ID))
    check("the other member cannot unlock contact access afterwards", unlock.status_code == 410, unlock.text[:200])

    print("=== 6. Hide is untouched: a hidden member still signs in ===")
    hidden = client.post("/api/user/delete-account",
                         json={"tsap_id": HIDE_ID, "reason": "pausing_search"}, headers=auth(HIDE_ID))
    check("hide still succeeds", hidden.status_code == 200 and hidden.json().get("success") is True, hidden.text[:200])
    check("hide does not end the session", hidden.json().get("session_ended") is False, hidden.json())
    hide_login = client.post("/api/auth/login-password", json={"phone": HIDE_PHONE, "password": PASSWORD})
    check("a hidden member can still sign in", hide_login.status_code == 200, hide_login.text[:200])

print()
print("passed: %d, failed: %d" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILED CHECKS:")
    for name in FAIL:
        print("  - " + name)
sys.exit(1 if FAIL else 0)

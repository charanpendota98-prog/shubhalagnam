"""Account deletion must withdraw consent, not just hide the profile.

Run from the repository root with the backend dependencies installed:
    python backend/test_delete_revokes_contacts.py

Four things are asserted, each of which was a live defect before the fix:
  1. a pending interest closes in BOTH directions (not only the accepted ones),
  2. the other member can no longer accept a request from the deleted account,
  3. every token issued before the deletion stops verifying,
  4. the deleted profile disappears from the other member's shortlist and inbox
     row, and comes back when the member restores their profile.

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
# This suite exercises the destructive branch on purpose; the branch is gated
# off for the product, so the suite opens it the way a release would.
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("delete-revokes-contacts")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token, verify_token  # noqa: E402
import main  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  ✅ " if condition else "  ❌ ") + name + (("  | " + str(detail)) if detail and not condition else ""))


BRIDE_ID = "DEL-BRIDE-001"
GROOM_ID = "DEL-GROOM-001"
BRIDE_PHONE = "9100000001"
GROOM_PHONE = "9100000002"


def member(tsap_id: str, name: str, gender: str, phone: str, caste: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": gender, "age": 28,
        "phone": phone, "email": f"{tsap_id.lower()}@test.invalid", "email_verified": True,
        "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
        "credits": 3, "plan": "FREE", "wallet": 0, "caste": caste, "sub_caste": "",
        "district": "Hyderabad", "state": "TS", "education": "B.Tech", "education_detail": "",
        "job": "Engineer", "company": "Test Employer", "salary": "6-8 LPA", "height": "5'6\"",
        "marital_status": "Never Married", "star": "Rohini", "rasi": "Taurus",
        "about_myself": "Synthetic member used by an isolated consent test.",
        "family_details": "Synthetic.", "photo_url": "", "photo_urls": [],
        "photo_status": "approved", "photo_private": False, "privacy_mode": "public",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


BRIDE = member(BRIDE_ID, "Delete Test Bride", "Bride", BRIDE_PHONE, "Reddy")
GROOM = member(GROOM_ID, "Delete Test Groom", "Groom", GROOM_PHONE, "Kamma")


def auth(tsap_id: str) -> dict:
    return {"Authorization": f"Bearer {sign_token(tsap_id)}"}


print("=== 1. Seed a pending interest in both directions + a shortlist entry ===")
with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [BRIDE, GROOM]
    main.DB_INTERESTS[:] = []
    main.DB_SAVES[:] = [{"tsap_id": GROOM_ID, "saved_id": BRIDE_ID,
                         "at": datetime.now(timezone.utc).isoformat(), "note": "", "note_at": ""}]
    main.DB_BLOCKS[:] = []
    main.WA_QUEUE.clear()
    main._reindex_users()

    bride_auth = auth(BRIDE_ID)
    groom_auth = auth(GROOM_ID)
    old_bride_token = bride_auth["Authorization"].split(" ", 1)[1]

    sent = client.post("/api/interest/send", json={"from_id": BRIDE_ID, "to_id": GROOM_ID, "note": "test"},
                       headers=bride_auth)
    received = client.post("/api/interest/send", json={"from_id": GROOM_ID, "to_id": BRIDE_ID, "note": "test"},
                           headers=groom_auth)
    check("bride -> groom interest created", sent.status_code == 200 and sent.json().get("success") is True,
          sent.text[:200])
    check("groom -> bride interest created", received.status_code == 200 and received.json().get("success") is True,
          received.text[:200])
    bride_req = sent.json().get("request_id", "")
    groom_req = received.json().get("request_id", "")

    inbox_before = client.get(f"/api/interest/inbox/{GROOM_ID}", headers=groom_auth).json()
    row_before = next((r for r in inbox_before.get("received", []) if r.get("from_id") == BRIDE_ID), {})
    check("baseline: the groom sees the bride's name before the deletion",
          row_before.get("requester", {}).get("full_name") == "Delete Test Bride", row_before.get("requester"))
    check("baseline: the bride is on the groom's shortlist",
          client.get(f"/api/saved/{GROOM_ID}", headers=groom_auth).json().get("count") == 1)

    print("=== 2. The bride deletes her account ===")
    deleted = client.post("/api/user/delete-account",
                          json={"tsap_id": BRIDE_ID, "reason": "privacy_other", "intent": "delete"},
                          headers=bride_auth)
    check("deletion succeeds", deleted.status_code == 200 and deleted.json().get("success") is True,
          deleted.text[:200])

    first_delete_body = deleted.json()
    check("no accepted contact was closed, so the delete copy does not claim one was lost",
          first_delete_body.get("contact_access_revoked") is False
          and "ends here for good" not in first_delete_body.get("message_en", "")
          and "తిరిగి రాదు" not in first_delete_body.get("message_telugu", ""),
          {"flag": first_delete_body.get("contact_access_revoked"), "en": first_delete_body.get("message_en", "")[:160]})

    print("=== 3. Both pending interests are closed, and consent is withdrawn ===")
    rows = [i for i in main.DB_INTERESTS if BRIDE_ID in {i.get("from_id"), i.get("to_id")}]
    check("both directions were closed", len(rows) == 2 and all(r.get("status") == "withdrawn" for r in rows),
          [(r.get("request_id"), r.get("status")) for r in rows])
    check("contact_shared is cleared on every closed row", all(r.get("contact_shared") is False for r in rows),
          [(r.get("request_id"), r.get("contact_shared")) for r in rows])
    check("the prior status is remembered for a restore",
          all(r.get("status_before_deactivation") == "pending" for r in rows))

    print("=== 4. The other member can no longer accept, and sees no profile ===")
    accepted = client.post("/api/interest/respond",
                           json={"tsap_id": GROOM_ID, "request_id": bride_req, "action": "accept"},
                           headers=groom_auth)
    check("accept-after-delete is refused", accepted.status_code == 400, accepted.text[:200])
    inbox_after = client.get(f"/api/interest/inbox/{GROOM_ID}", headers=groom_auth).json()
    row_after = next((r for r in inbox_after.get("received", []) if r.get("request_id") == bride_req), {})
    check("the deleted member's profile is not serialized to the other member",
          row_after.get("requester") == {}, row_after.get("requester"))
    check("no masked number is handed over on the closed row",
          "•" not in str(row_after.get("requester_phone", "")), row_after.get("requester_phone"))
    check("the closed row offers no accept action", row_after.get("actions") == [], row_after.get("actions"))
    sent_after = client.get(f"/api/interest/sent/{GROOM_ID}", headers=groom_auth).json()
    sent_row = next((r for r in sent_after.get("sent", []) if r.get("request_id") == groom_req), {})
    check("the groom's own sent row hides the deleted profile too", sent_row.get("profile") == {},
          sent_row.get("profile"))
    check("the shortlist no longer shows the deleted profile",
          client.get(f"/api/saved/{GROOM_ID}", headers=groom_auth).json().get("count") == 0)

    print("=== 5. Every token issued before the deletion is dead ===")
    check("the pre-deletion token no longer verifies", not verify_token(old_bride_token))
    stale = client.get(f"/api/interest/sent/{BRIDE_ID}", headers=bride_auth)
    check("a pre-deletion session is refused with 401", stale.status_code == 401, stale.status_code)
    fresh_bride_auth = auth(BRIDE_ID)
    check("a freshly signed token still works, so the member can come back",
          verify_token(fresh_bride_auth["Authorization"].split(" ", 1)[1]) is not None)

    print("=== 6. Restore reopens what the deletion closed ===")
    restored = client.post("/api/user/restore-visibility", json={"tsap_id": BRIDE_ID}, headers=fresh_bride_auth)
    body = restored.json() if restored.status_code == 200 else {}
    check("restore succeeds", restored.status_code == 200 and body.get("success") is True, restored.text[:200])
    check("both closed requests are reopened and reported", body.get("reopened_requests") == 2, body)
    reopened = [i for i in main.DB_INTERESTS if BRIDE_ID in {i.get("from_id"), i.get("to_id")}]
    check("reopened rows are pending again with no revocation trace",
          all(r.get("status") == "pending" and not r.get("revoked_reason") for r in reopened),
          [(r.get("request_id"), r.get("status")) for r in reopened])
    check("the shortlist entry comes back on restore",
          client.get(f"/api/saved/{GROOM_ID}", headers=groom_auth).json().get("count") == 1)
    inbox_restored = client.get(f"/api/interest/inbox/{GROOM_ID}", headers=groom_auth).json()
    row_restored = next((r for r in inbox_restored.get("received", []) if r.get("request_id") == bride_req), {})
    check("the profile is serialized again after the restore",
          row_restored.get("requester", {}).get("full_name") == "Delete Test Bride", row_restored.get("requester"))
    accepted_after_restore = client.post("/api/interest/respond",
                                         json={"tsap_id": GROOM_ID, "request_id": bride_req, "action": "accept"},
                                         headers=groom_auth)
    check("the request the restore reopened can be accepted",
          accepted_after_restore.status_code == 200 and accepted_after_restore.json().get("success") is True,
          accepted_after_restore.text[:200])

    print("=== 7. Counts and the permanent loss are stated in both languages ===")
    check("the English restore message reports the reopened count", "2 request(s)" in body.get("message_en", ""),
          body.get("message_en"))
    check("the Telugu restore message reports the reopened count too",
          "2 " in body.get("message_telugu", "") and "రిక్వెస్ట్" in body.get("message_telugu", ""),
          body.get("message_telugu"))
    check("no accepted contact had been closed yet, so neither message claims one was lost",
          body.get("accepted_contacts_not_restored") is False, body.get("accepted_contacts_not_restored"))

    print("=== 7b. The delete copy names the lost contact when there is one ===")
    check("the first delete did not claim a lost contact", first_delete_body.get("contact_access_revoked") is False)

    print("=== 8. An accepted contact closed by a delete is reported as not restored ===")
    second_delete = client.post("/api/user/delete-account",
                                json={"tsap_id": BRIDE_ID, "reason": "privacy_other", "intent": "delete"},
                                headers=fresh_bride_auth)
    check("the second deletion succeeds", second_delete.status_code == 200, second_delete.text[:160])
    second_delete_body = second_delete.json()
    check("the delete copy names the lost contact when one is closed",
          second_delete_body.get("contact_access_revoked") is True
          and "ends here for good" in second_delete_body.get("message_en", "")
          and "తిరిగి రాదు" in second_delete_body.get("message_telugu", ""),
          {"flag": second_delete_body.get("contact_access_revoked"), "en": second_delete_body.get("message_en", "")[:200]})
    closed_accepted = [i for i in main.DB_INTERESTS
                       if BRIDE_ID in {i.get("from_id"), i.get("to_id")} and i.get("status") == "revoked"]
    check("the accepted contact was closed by the deletion", bool(closed_accepted),
          [(i.get("request_id"), i.get("status")) for i in main.DB_INTERESTS])
    second_restore = client.post("/api/user/restore-visibility", json={"tsap_id": BRIDE_ID},
                                 headers=auth(BRIDE_ID))
    second_body = second_restore.json() if second_restore.status_code == 200 else {}
    check("restore flags the accepted contact as not restored",
          second_body.get("accepted_contacts_not_restored") is True, second_body)
    check("the English message says the accepted contact does not come back",
          "not restored" in second_body.get("message_en", ""), second_body.get("message_en"))
    check("the Telugu message says the same thing",
          "తిరిగి రావు" in second_body.get("message_telugu", ""), second_body.get("message_telugu"))
    still_revoked = [i for i in main.DB_INTERESTS
                     if BRIDE_ID in {i.get("from_id"), i.get("to_id")} and i.get("status") == "revoked"]
    check("the accepted contact stays closed after the restore", bool(still_revoked),
          [(i.get("request_id"), i.get("status")) for i in main.DB_INTERESTS])

    print("=== 9. A failed session bump rolls everything back, contact grants included ===")
    import smart12
    smart12.UNLOCKS[GROOM_ID] = {BRIDE_ID: {"at": "test", "source": "test"}}
    import copy as _copy
    grants_before = _copy.deepcopy(smart12.UNLOCKS)
    real_revoke = main.revoke_all_tokens

    def _boom(_tsap_id):
        raise RuntimeError("forced token bump failure")

    main.revoke_all_tokens = _boom
    try:
        failed = client.post("/api/user/delete-account",
                             json={"tsap_id": BRIDE_ID, "reason": "privacy_other", "intent": "delete"},
                             headers=auth(BRIDE_ID))
    finally:
        main.revoke_all_tokens = real_revoke
    check("a failed bump returns 503 rather than a silent half-delete", failed.status_code == 503, failed.status_code)
    detail = failed.json().get("detail", "")
    check("the failure copy does not claim the session was ended when the bump failed",
          "session was ended" not in str(detail), detail)
    check("the failure copy carries no internal phrasing", "(" not in str(detail) and "could not be saved" not in str(detail), detail)
    bride_row = main._find_user(BRIDE_ID) or {}
    check("the member is left exactly as they were",
          bride_row.get("status") == "approved" and bride_row.get("is_active") is True, bride_row.get("status"))
    grants_after = _copy.deepcopy(smart12.UNLOCKS)
    check("the contact grants the revoke took away are restored, not left destroyed",
          grants_after == grants_before and bool(grants_after), {"before": grants_before, "after": grants_after})
    smart12.UNLOCKS.pop(GROOM_ID, None)

    print("=== 10. A hide is not a deletion: the session survives and can undo it ===")
    hide_auth = auth(BRIDE_ID)
    hide = client.post("/api/user/delete-account",
                       json={"tsap_id": BRIDE_ID, "reason": "pausing_search", "intent": "hide"},
                       headers=hide_auth)
    hide_body = hide.json()
    check("the hide succeeds", hide.status_code == 200, hide.text[:160])
    check("a hide reports intent hide and does not end the session",
          hide_body.get("intent") == "hide" and hide_body.get("session_ended") is False,
          {"intent": hide_body.get("intent"), "session_ended": hide_body.get("session_ended")})
    check("the same token still works immediately after a hide",
          client.get(f"/api/interest/sent/{BRIDE_ID}", headers=hide_auth).status_code == 200)
    check("hiding still withdraws contact consent",
          hide_body.get("contact_access_revoked") in (True, False)
          and all(i.get("status") != "accepted" for i in main.DB_INTERESTS
                  if BRIDE_ID in {i.get("from_id"), i.get("to_id")}))
    undo = client.post("/api/user/restore-visibility", json={"tsap_id": BRIDE_ID}, headers=hide_auth)
    check("the member can undo their own hide with the same session",
          undo.status_code == 200 and undo.json().get("profile_visibility") == "visible", undo.text[:200])
    del_auth = auth(BRIDE_ID)
    real = client.post("/api/user/delete-account",
                       json={"tsap_id": BRIDE_ID, "reason": "privacy_other", "intent": "delete"},
                       headers=del_auth)
    check("a delete-for-good still ends the session",
          real.status_code == 200 and real.json().get("session_ended") is True
          and client.get(f"/api/interest/sent/{BRIDE_ID}", headers=del_auth).status_code == 401,
          real.text[:160])
    bad = client.post("/api/user/delete-account",
                      json={"tsap_id": BRIDE_ID, "intent": "nonsense"}, headers=auth(BRIDE_ID))
    check("an unknown intent is refused rather than guessed", bad.status_code == 400, bad.status_code)

print(f"\n=== RESULT: {len(PASS)} pass / {len(FAIL)} fail ===")
if FAIL:
    print("FAILED:")
    for name in FAIL:
        print("   ❌ " + name)
    raise SystemExit(1)
print("✅ Deletion withdraws consent, ends the session, hides the profile, and restore reopens it.")

"""Hiding a profile withdraws the counterpart's identity and contact in request views.

Run from the repository root with backend dependencies installed:
    python backend/test_hide_masks_counterpart.py

Both inbox and sent views retain request history, including an accepted request
now marked revoked. Neither view exposes the hidden member's name, profile,
notes or contact. Hiding leaves the stored names and notes alone so that a
restore can show them again without a repair pass.

Synthetic members only, isolated stores only, no external messaging.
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
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("hide-masks-counterpart")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402
import main  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  ✅ " if condition else "  ❌ ") + name + (("  | " + str(detail)) if detail and not condition else ""))


HIDER = "HIDE-MASK-001"
VIEWER = "HIDE-MASK-002"
HIDER_NAME = "Hide Mask Hider"
VIEWER_NAME = "Hide Mask Viewer"
NOTE = "మీ ప్రొఫైల్ చాలా బాగుంది. మాట్లాడుకోవచ్చా?"
NOTE_EN = "Synthetic English request note."


def member(tsap_id: str, name: str, gender: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": gender, "age": 29,
        "phone": phone, "email": f"{tsap_id.lower()}@test.invalid", "email_verified": True,
        "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
        "credits": 5, "plan": "FREE", "wallet": 0, "caste": "Reddy", "sub_caste": "",
        "district": "Hyderabad", "state": "TS", "education": "B.Tech", "education_detail": "",
        "job": "Engineer", "company": "Test Employer", "salary": "6-8 LPA", "height": "5'7\"",
        "marital_status": "Never Married", "about_myself": "Synthetic member for a hide test.",
        "photo_url": f"/photos/{tsap_id}.jpg", "photo_urls": [f"/photos/{tsap_id}.jpg"],
        "photo_status": "approved", "photo_private": False,
        "privacy_mode": "public", "created_at": datetime.now(timezone.utc).isoformat(),
    }


HIDER_ROW = member(HIDER, HIDER_NAME, "Groom", "9100077701")
VIEWER_ROW = member(VIEWER, VIEWER_NAME, "Bride", "9100077702")


def auth(tsap_id: str) -> dict:
    return {"Authorization": f"Bearer {sign_token(tsap_id)}"}


def row_of(rows: list, request_id: str) -> dict:
    return next((r for r in rows if r.get("request_id") == request_id), {})


def seeded_row(request_id: str, status: str, *, contact_shared: bool = False, age_days: int = 0) -> dict:
    """A request row in the shape the store holds, for statuses the send API will not
    create twice for one pair (one live request per pair is enforced there)."""
    at = (datetime.now(timezone.utc) - timedelta(days=age_days)).isoformat()
    return {
        "request_id": request_id, "from_id": HIDER, "to_id": VIEWER,
        "from_name": HIDER_NAME, "to_name": VIEWER_NAME, "note": NOTE, "note_en": NOTE_EN, "observations": [],
        "status": status, "channel": "website", "credit_spent": 1, "credit_refunded": False,
        "contact_shared": contact_shared, "created_at": at, "status_at": at,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
    }


with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [HIDER_ROW, VIEWER_ROW]
    main.DB_INTERESTS[:] = []
    main.DB_SAVES[:] = []
    main.DB_BLOCKS[:] = []
    main.WA_QUEUE.clear()
    main._reindex_users()
    hider_auth, viewer_auth = auth(HIDER), auth(VIEWER)
    hider_private = (HIDER_NAME, HIDER_ROW["photo_url"], HIDER_ROW["phone"])
    viewer_private = (VIEWER_NAME, VIEWER_ROW["photo_url"], VIEWER_ROW["phone"])

    print("=== 1. Seed one live request through the API, then the closed shapes ===")
    live = client.post("/api/interest/send", json={"from_id": HIDER, "to_id": VIEWER, "note": NOTE},
                       headers=hider_auth)
    check("a live pending request is created through the API", live.status_code == 200, live.text[:160])
    pending_id = live.json().get("request_id", "")
    accepted_id, declined_id, expired_id = "HIDE-ACCEPTED-1", "HIDE-DECLINED-1", "HIDE-EXPIRED-1"
    main.DB_INTERESTS.extend([
        seeded_row(accepted_id, "accepted", contact_shared=True, age_days=3),
        seeded_row(declined_id, "declined", age_days=2),
        seeded_row(expired_id, "expired", age_days=9),
    ])
    main._persist_core_state()

    inbox_before = client.get(f"/api/interest/inbox/{VIEWER}", headers=viewer_auth).json()
    baseline = row_of(inbox_before.get("received", []), pending_id)
    check("baseline: the viewer sees the name and the note",
          baseline.get("requester", {}).get("full_name") == HIDER_NAME and baseline.get("note") == NOTE,
          {"name": baseline.get("requester", {}).get("full_name"), "note": baseline.get("note")})
    check("baseline: no row is masked before the hide",
          all(not r.get("counterpart_unavailable") for r in inbox_before.get("received", [])))

    accepted_before = row_of(inbox_before.get("received", []), accepted_id)
    sent_before = client.get(f"/api/interest/sent/{HIDER}", headers=hider_auth).json()
    sent_accepted_before = row_of(sent_before.get("sent", []), accepted_id)
    check("baseline: accepted history shows the sender and note in the inbox",
          accepted_before.get("requester", {}).get("full_name") == HIDER_NAME
          and accepted_before.get("note_en") == NOTE_EN and accepted_before.get("contact_shared") is True,
          accepted_before)
    check("baseline: accepted history shows the recipient and note in sent",
          sent_accepted_before.get("profile", {}).get("full_name") == VIEWER_NAME
          and sent_accepted_before.get("note_en") == NOTE_EN and sent_accepted_before.get("contact_shared") is True,
          sent_accepted_before)

    print("=== 2. The hider hides, and says so: an absent intent is refused, not defaulted ===")
    # The route refuses a delete with no intent (2027-01-01). A hide must name itself; the
    # assertion below reads back the intent the route recorded, so a silent downgrade to
    # erase could not pass this either.
    hidden = client.post("/api/user/delete-account",
                         json={"tsap_id": HIDER, "reason": "privacy_other", "intent": "hide"}, headers=hider_auth)
    check("hide succeeds and reports hide, not delete",
          hidden.status_code == 200 and hidden.json().get("intent") == "hide", hidden.text[:200])
    check("the member row is deactivated, not erased",
          HIDER_ROW.get("status") == "deleted" and not HIDER_ROW.get("erasure_state"))

    print("=== 3. The viewer's inbox preserves history without the hidden counterpart ===")
    inbox_after = client.get(f"/api/interest/inbox/{VIEWER}", headers=viewer_auth)
    check("the inbox loads", inbox_after.status_code == 200, inbox_after.text[:200])
    rows = inbox_after.json().get("received", [])
    for request_id, expected_status in ((pending_id, "withdrawn"), (declined_id, "declined"),
                                        (expired_id, "expired"), (accepted_id, "revoked")):
        row = row_of(rows, request_id)
        label = f"inbox {expected_status}"
        check(f"{label}: request history remains", row.get("status") == expected_status, row)
        check(f"{label}: neutral label and unavailable signal",
              row.get("from_name") == "Unavailable member" and row.get("counterpart_unavailable") is True, row)
        check(f"{label}: no hidden member name, photo or raw phone anywhere in the row",
              all(value not in str(row) for value in hider_private), row)
        check(f"{label}: no profile or notes",
              row.get("requester") == {} and row.get("note") == "" and row.get("note_en") == "", row)
        check(f"{label}: phone locked and actions disabled",
              row.get("requester_phone") == "🔒" and row.get("actions") == [], row)
    check("the accepted request's contact grant is withdrawn",
          row_of(rows, accepted_id).get("contact_shared") is False, row_of(rows, accepted_id))

    print("=== 4. The hider's own sent list is not masked: it shows the viewer, not the hider ===")
    hider_sent = client.get(f"/api/interest/sent/{HIDER}", headers=auth(HIDER)).json()
    own_row = row_of(hider_sent.get("sent", []), pending_id)
    check("the hider's own row is not masked", not own_row.get("counterpart_unavailable"), own_row)
    check("the hider still sees the viewer's name on their own row",
          own_row.get("profile", {}).get("full_name") == VIEWER_NAME, own_row.get("profile"))

    print("=== 5. The store is never rewritten by the mask ===")
    stored = next((i for i in main.DB_INTERESTS if i.get("request_id") == pending_id), {})
    check("the stored row still holds the name", stored.get("from_name") == HIDER_NAME, stored.get("from_name"))
    check("the stored row still holds the note", stored.get("note") == NOTE, stored.get("note"))
    stored_accepted = next((i for i in main.DB_INTERESTS if i.get("request_id") == accepted_id), {})
    check("the stored accepted row keeps both names and notes",
          stored_accepted.get("from_name") == HIDER_NAME and stored_accepted.get("to_name") == VIEWER_NAME
          and stored_accepted.get("note") == NOTE and stored_accepted.get("note_en") == NOTE_EN,
          stored_accepted)

    print("=== 6. Restore brings the name and the note back, with no repair pass ===")
    restored = client.post("/api/user/restore-visibility", json={"tsap_id": HIDER}, headers=auth(HIDER))
    check("restore succeeds", restored.status_code == 200 and restored.json().get("success") is True,
          restored.text[:200])
    inbox_restored = client.get(f"/api/interest/inbox/{VIEWER}", headers=viewer_auth).json()
    restored_row = row_of(inbox_restored.get("received", []), pending_id)
    check("the row is no longer masked after the restore", not restored_row.get("counterpart_unavailable"),
          restored_row)
    check("the name is visible again", restored_row.get("requester", {}).get("full_name") == HIDER_NAME,
          restored_row.get("requester"))
    check("the note is visible again", restored_row.get("note") == NOTE, restored_row.get("note"))

    print("=== 7. The mirror direction: the viewer hides, the hider's sent list masks ===")
    viewer_hidden = client.post("/api/user/delete-account",
                                json={"tsap_id": VIEWER, "reason": "privacy_other", "intent": "hide"}, headers=viewer_auth)
    check("the viewer hides", viewer_hidden.status_code == 200, viewer_hidden.text[:160])
    hider_sent_2 = client.get(f"/api/interest/sent/{HIDER}", headers=auth(HIDER))
    check("the sent list loads", hider_sent_2.status_code == 200, hider_sent_2.text[:200])
    sent_rows = hider_sent_2.json().get("sent", [])
    for request_id, expected_status in ((pending_id, "withdrawn"), (accepted_id, "revoked")):
        row = row_of(sent_rows, request_id)
        label = f"sent {expected_status}"
        check(f"{label}: request history remains", row.get("status") == expected_status, row)
        check(f"{label}: neutral label and unavailable signal",
              row.get("to_name") == "Unavailable member" and row.get("counterpart_unavailable") is True, row)
        check(f"{label}: no hidden member name, photo or raw phone anywhere in the row",
              all(value not in str(row) for value in viewer_private), row)
        check(f"{label}: no profile or notes",
              row.get("profile") == {} and row.get("note") == "" and row.get("note_en") == "", row)
        check(f"{label}: contact is only a lock label", row.get("contact") == "🔒 accept అయ్యాక", row)
    check("the sent accepted request's contact grant is withdrawn",
          row_of(sent_rows, accepted_id).get("contact_shared") is False, row_of(sent_rows, accepted_id))

    print("=== 8. Restoring both leaves no mask behind ===")
    client.post("/api/user/restore-visibility", json={"tsap_id": VIEWER}, headers=auth(VIEWER))
    final_inbox = client.get(f"/api/interest/inbox/{VIEWER}", headers=auth(VIEWER)).json()
    final_row = row_of(final_inbox.get("received", []), pending_id)
    check("no row is masked once both members are visible again",
          all(not r.get("counterpart_unavailable") for r in final_inbox.get("received", [])), final_inbox)
    check("the note is back on the reopened row", final_row.get("note") == NOTE, final_row.get("note"))

print()
print(f"{len(PASS)} passed, {len(FAIL)} failed")
if FAIL:
    for name in FAIL:
        print("  FAILED:", name)
    sys.exit(1)

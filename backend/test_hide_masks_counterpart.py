"""Hiding a profile must take the name and the private note out of the other
member's inbox where nobody answered, and must leave an accepted connection alone.

Run from the repository root with the backend dependencies installed:
    python backend/test_hide_masks_counterpart.py

What is asserted, and why each one matters:
  1. a request nobody answered shows the neutral-label signal and no note, in BOTH
     directions (the recipient's inbox and the sender's sent list),
  2. the payload still carries the name on that row: this closes a rendering
     surface, not the API,
  3. an accepted request is untouched in both directions: the other member
     already holds the number, so the name and the note stay,
  4. the stored row is never rewritten: the name and the note are still in the
     store while the response masks them,
  5. the mask is read-time only, so a restore brings the name and the note back
     with no repair pass.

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


def member(tsap_id: str, name: str, gender: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": gender, "age": 29,
        "phone": phone, "email": f"{tsap_id.lower()}@test.invalid", "email_verified": True,
        "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
        "credits": 5, "plan": "FREE", "wallet": 0, "caste": "Reddy", "sub_caste": "",
        "district": "Hyderabad", "state": "TS", "education": "B.Tech", "education_detail": "",
        "job": "Engineer", "company": "Test Employer", "salary": "6-8 LPA", "height": "5'7\"",
        "marital_status": "Never Married", "about_myself": "Synthetic member for a hide test.",
        "photo_url": "", "photo_urls": [], "photo_status": "approved", "photo_private": False,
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
        "from_name": HIDER_NAME, "to_name": VIEWER_NAME, "note": NOTE, "observations": [],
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

    print("=== 2. The hider hides (no intent = hide, not erase) ===")
    hidden = client.post("/api/user/delete-account",
                         json={"tsap_id": HIDER, "reason": "privacy_other"}, headers=hider_auth)
    check("hide succeeds and reports hide, not delete",
          hidden.status_code == 200 and hidden.json().get("intent") == "hide", hidden.text[:200])
    check("the member row is deactivated, not erased",
          HIDER_ROW.get("status") == "deleted" and not HIDER_ROW.get("erasure_state"))

    print("=== 3. The viewer's inbox: unanswered rows masked, the accepted row untouched ===")
    inbox_after = client.get(f"/api/interest/inbox/{VIEWER}", headers=viewer_auth).json()
    rows = inbox_after.get("received", [])
    pending_row, declined_row = row_of(rows, pending_id), row_of(rows, declined_id)
    expired_row, accepted_row = row_of(rows, expired_id), row_of(rows, accepted_id)
    check("the live pending request (closed as withdrawn) is masked",
          pending_row.get("status") == "withdrawn" and pending_row.get("counterpart_unavailable") is True,
          {k: pending_row.get(k) for k in ("status", "counterpart_unavailable")})
    check("the masked row carries no note", pending_row.get("note") == "", pending_row.get("note"))
    check("the masked row carries no English note", pending_row.get("note_en") in ("", None), pending_row.get("note_en"))
    check("the declined request is masked too", declined_row.get("counterpart_unavailable") is True, declined_row)
    check("the declined row carries no note", declined_row.get("note") == "", declined_row.get("note"))
    check("the expired request is masked too", expired_row.get("counterpart_unavailable") is True, expired_row)
    check("the masked row still carries the name in the payload, so the API surface is not closed",
          pending_row.get("from_name") == HIDER_NAME, pending_row.get("from_name"))
    check("the masked row serializes no profile", pending_row.get("requester") == {}, pending_row.get("requester"))
    check("the accepted request is NOT masked", not accepted_row.get("counterpart_unavailable"), accepted_row)
    # On an accepted row the profile object is still blanked, as it was before this
    # change: the contact is withdrawn, so no profile is serialized. What the change
    # must not do is take the name and the note away on top of that.
    check("the accepted request keeps the name in the payload",
          accepted_row.get("from_name") == HIDER_NAME, accepted_row.get("from_name"))
    check("the accepted request keeps the note", accepted_row.get("note") == NOTE, accepted_row.get("note"))
    check("the accepted request is closed for contact, as before",
          accepted_row.get("status") == "revoked" and "•" not in str(accepted_row.get("requester_phone", "")),
          {k: accepted_row.get(k) for k in ("status", "requester_phone")})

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
    check("the stored accepted row keeps its own note", stored_accepted.get("note") == NOTE,
          stored_accepted.get("note"))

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
                                json={"tsap_id": VIEWER, "reason": "privacy_other"}, headers=viewer_auth)
    check("the viewer hides", viewer_hidden.status_code == 200, viewer_hidden.text[:160])
    hider_sent_2 = client.get(f"/api/interest/sent/{HIDER}", headers=auth(HIDER)).json()
    sent_rows = hider_sent_2.get("sent", [])
    mirror_pending, mirror_accepted = row_of(sent_rows, pending_id), row_of(sent_rows, accepted_id)
    check("the sender's row for an unanswered request is masked",
          mirror_pending.get("counterpart_unavailable") is True, mirror_pending)
    check("that row carries no note", mirror_pending.get("note") == "", mirror_pending.get("note"))
    check("that row still carries to_name in the payload", mirror_pending.get("to_name") == VIEWER_NAME,
          mirror_pending.get("to_name"))
    check("the accepted row on the sent side is not masked", not mirror_accepted.get("counterpart_unavailable"),
          mirror_accepted)
    check("the accepted row keeps its note on the sent side", mirror_accepted.get("note") == NOTE,
          mirror_accepted.get("note"))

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

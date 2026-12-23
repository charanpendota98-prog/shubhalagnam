"""A member who asked to be forgotten is not in the photo review queue, and cannot be served.

The queue at /api/admin/photos/pending selected on photo_status/selfie_status alone, and the
content endpoint checked staff auth, existence, revision and pending status - never the account.
So during the 14-day window between "Delete my account" and the erasure running, a member's
pending photographs stayed in front of reviewers and were still retrievable through the staff
content route. The account is reversible in that window; the photographs should not be on show.

Both halves are asserted here: the row is gone from the queue, and the content route refuses the
departed member while still serving the member next to them - a refusal that proves nothing if
the route refuses everybody.

Run from the repository root with the backend dependencies installed:
    python backend/test_photo_queue_excludes_departed.py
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

STATE_ROOT = Path(isolate_test_stores("photo-queue-departed"))
from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  OK   " if condition else "  FAIL ") + name + (("  | " + str(detail)) if detail and not condition else ""))


DEPARTED = "MV-PQ-0001"
STAYING = "MV-PQ-0002"
ADMIN = {"X-Admin-Key": main.TSAP_ADMIN_KEY}


def member(tsap_id: str, name: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": "Bride", "age": 29,
        "phone": phone, "email": "", "email_verified": False,
        "status": "approved", "is_approved": True, "approved": True, "is_active": True,
        "is_banned": False, "credits": 1, "plan": "FREE", "wallet": 0,
        "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "marital_status": "Never Married", "star": "Rohini", "rasi": "Taurus",
        "dob": "1997-01-01",
        "photo_status": "pending", "photo_url": f"/photos/{tsap_id}_photo.jpg",
        "photo_urls": [], "photo_checks": {}, "photo_uploaded_at": "",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def photo_file(tsap_id: str) -> None:
    os.makedirs(main.PHOTO_MEDIA_DIR, exist_ok=True)
    path = os.path.join(main.PHOTO_MEDIA_DIR, f"{tsap_id}_photo.jpg")
    with open(path, "wb") as handle:
        # A byte sequence that is a file, not an image: the route serves the stored bytes,
        # and this test is about who may fetch them, not about decoding them.
        handle.write(b"\xff\xd8\xff\xe0" + tsap_id.encode() + b"\xff\xd9")


print("\nA MEMBER IN THE ERASURE WINDOW IS NOT IN THE PHOTO QUEUE\n")

main.DB_USERS.extend([member(DEPARTED, "Synthetic Departed Person", "9100077788"),
                      member(STAYING, "Synthetic Staying Person", "9100077799")])
photo_file(DEPARTED)
photo_file(STAYING)

with TestClient(main.app, raise_server_exceptions=False) as client:
    # 1. While the account is live, both are in the queue and both can be fetched. This is
    #    the control: without it, a route that refused everybody would look like a pass.
    r = client.get("/api/admin/photos/pending", headers=ADMIN)
    queued = {row.get("tsap_id") for row in (r.json().get("queue") or [])} if r.status_code == 200 else set()
    check("the queue answers", r.status_code == 200, r.text[:200])
    check("a live member's pending photo is in the queue", STAYING in queued, queued)
    check("a live member's pending photo is served to staff", client.get(
        f"/api/admin/photos/{STAYING}/content?kind=photo&revision="
        f"{main._photo_review_revision(next(u for u in main.DB_USERS if u['tsap_id'] == STAYING), 'photo')}",
        headers=ADMIN).status_code == 200)

    # 2. The member asks to be forgotten. The account closes and the erasure is scheduled.
    r = client.post("/api/user/delete-account",
                    json={"tsap_id": DEPARTED, "intent": "delete", "reason": "synthetic test"},
                    headers={"Authorization": f"Bearer {main.sign_token(DEPARTED)}"})
    check("the deletion is accepted", r.status_code == 200, r.text[:200])
    departed_row = next(u for u in main.DB_USERS if u["tsap_id"] == DEPARTED)
    check("the erasure is pending, not run", main.ERASURE.is_pending(departed_row) is True,
          departed_row.get("erasure_state"))

    # 3. The queue must not show them any more.
    r = client.get("/api/admin/photos/pending", headers=ADMIN)
    queued = {row.get("tsap_id") for row in (r.json().get("queue") or [])} if r.status_code == 200 else set()
    check("a member in the erasure window is not in the queue", DEPARTED not in queued, queued)
    check("the member next to them is still in the queue", STAYING in queued, queued)

    # 4. And the content route must refuse them, even with a correct revision.
    revision = main._photo_review_revision(departed_row, "photo")
    r = client.get(f"/api/admin/photos/{DEPARTED}/content?kind=photo&revision={revision}", headers=ADMIN)
    check("a member in the erasure window cannot be served", r.status_code in (403, 404, 409, 410), r.status_code)
    check("the refusal does not hand over an image", not r.content.startswith(b"\xff\xd8"), r.content[:8])

    # 5. After the erasure has run, the answer is the same.
    main._erase_account_now(DEPARTED, source="test")
    r = client.get("/api/admin/photos/pending", headers=ADMIN)
    queued = {row.get("tsap_id") for row in (r.json().get("queue") or [])} if r.status_code == 200 else set()
    check("an erased member is not in the queue", DEPARTED not in queued, queued)
    r = client.get(f"/api/admin/photos/{DEPARTED}/content?kind=photo&revision={revision}", headers=ADMIN)
    check("an erased member cannot be served", r.status_code in (403, 404, 409, 410), r.status_code)

print(f"\n{PASS and len(PASS) or 0} passed, {len(FAIL)} failed")
if FAIL:
    print("FAILED: " + ", ".join(FAIL))
sys.exit(1 if FAIL else 0)

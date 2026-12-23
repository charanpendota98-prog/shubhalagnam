#!/usr/bin/env python3
"""A closed account cannot be reviewed, and a refusal writes nothing.

Hiding the row from the queue does not stop the POST: anyone holding a tsap_id from
yesterday's queue can still send it. And the rejection path is not inert - it clears
has_photo, writes a reason and un-approves the profile, which on a closed record sets
status back to pending and puts a member who has left back into the queue.

So the endpoint refuses before it copies or touches any field, with the same 404 the
content route gives for media that is not pending, so a stale bookmark cannot tell a
closed account from a reviewed one.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("photo-review-closed"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-photo-review-secret-" + "x" * 32,
    "ADMIN_KEY": "pytest-photo-review-admin-" + "x" * 32,
})

from fastapi.testclient import TestClient  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402

C = TestClient(M.app)
H_ADMIN = {"x-admin-key": H.ADMIN_KEY}
PASS = 0
FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  ok: {name}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} {detail}")


def make(status, photo_status="pending", approved=False):
    u = {
        "tsap_id": "MV9001", "full_name": "Closed Member", "gender": "male",
        "status": status, "photo_status": photo_status, "photo_url": "x.jpg",
        "photo_urls": ["x.jpg"], "has_photo": True, "is_approved": approved,
        "created_at": "2026-01-01T00:00:00",
    }
    M.DB_USERS[:] = [u]
    return u


def review(decision="rejected"):
    u = M.DB_USERS[0]
    rev = M._photo_review_revision(u, "photo")
    return C.post("/api/admin/photos/review", headers=H_ADMIN,
                  json={"tsap_id": "MV9001", "kind": "photo", "decision": decision, "revision": rev})


print("== a deleted account is refused, and nothing is written ==")
for closed in ("deleted", "married_fixed"):
    u = make(closed, approved=True)
    before = dict(u)
    r = review()
    check(f"{closed}: the POST is refused", r.status_code == 404, f"status {r.status_code}")
    check(f"{closed}: status was not rewritten", M.DB_USERS[0].get("status") == before["status"],
          f"status became {M.DB_USERS[0].get('status')!r}")
    check(f"{closed}: photo_status was not rewritten", M.DB_USERS[0].get("photo_status") == before["photo_status"],
          f"photo_status became {M.DB_USERS[0].get('photo_status')!r}")
    check(f"{closed}: has_photo was not cleared", M.DB_USERS[0].get("has_photo") == before["has_photo"])
    check(f"{closed}: is_approved was not cleared", M.DB_USERS[0].get("is_approved") == before["is_approved"])

print("== a banned member is refused the same way ==")
u = make("approved", approved=True)
u["is_banned"] = True
before = dict(u)
r = review()
check("banned: the POST is refused", r.status_code == 404, f"status {r.status_code}")
check("banned: photo_status unchanged", M.DB_USERS[0].get("photo_status") == before["photo_status"])

print("== a live record still reviews, so the guard is not a blanket refusal ==")
u = make("approved", approved=True)
r = review("rejected")
check("live member: the rejection is accepted", r.status_code == 200, f"status {r.status_code} {r.text[:120]}")
check("live member: the decision was written", M.DB_USERS[0].get("photo_status") == "rejected",
      f"photo_status {M.DB_USERS[0].get('photo_status')!r}")

print("== a HELD member stays in scope: a hold is visibility, not a closed account ==")
u = make("hold", approved=False)
r = review("rejected")
check("held member: the review is accepted", r.status_code == 200, f"status {r.status_code} {r.text[:120]}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)

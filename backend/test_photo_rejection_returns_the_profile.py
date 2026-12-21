"""A rejected photo on an approved profile sends that profile back to the review queue.

The reviewer decided the profile is not ready to be seen. Before this, the route set
photo_status to rejected and left is_approved alone, so the member stayed live with no
photograph: a state nobody chose, no screen explained, and - the route's own note says
so - the member was not told.

Ids only in this file; the member is seeded here, not read from the store.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='photo-reject-isolated-secret', WA_MODE='off',
                  STAFF_KEY='photo-reject-staff-key')
from test_storage import isolate_test_stores
isolate_test_stores('photo-reject')
real_connect = socket.socket.connect
socket.socket.connect = lambda self, address: None
from fastapi.testclient import TestClient
import main
from main import app

client = TestClient(app)
admin = {"X-Admin-Key": os.environ["STAFF_KEY"]}


def _approved_member_with_pending_photo(tsap_id="T-APPROVED-PHOTO"):
    u = {
        "tsap_id": tsap_id, "full_name": "Fictional Member", "gender": "Bride",
        "phone": "9000000001", "password_hash": "x", "is_approved": True,
        "status": "approved", "is_banned": False, "photo_status": "pending",
        "photo_url": "/api/photos/x.jpg", "created_at": "2026-12-01T00:00:00",
        "photo_uploaded_at": "2026-12-01T00:00:00",
    }
    main.DB_USERS.append(u)
    return u


u = _approved_member_with_pending_photo()
revision = main._photo_review_revision(u, "photo")

r = client.post("/api/admin/photos/review",
                json={"tsap_id": u["tsap_id"], "kind": "photo", "decision": "rejected",
                      "revision": revision, "reason": "Not a clear photo of one person"},
                headers=admin)
assert r.status_code == 200, f"the review call failed: {r.status_code} {r.text[:200]}"

assert u["photo_status"] == "rejected", u["photo_status"]
assert u.get("photo_reason"), "the reviewer's reason was not attached to the record"
assert u["is_approved"] is False, "a rejected photo left the profile approved and live"
assert str(u.get("status")) == "pending", f"the profile did not return to the queue: {u.get('status')!r}"

# And it is genuinely back in the queue the staff work from, not only marked pending.
q = client.get("/api/admin/profiles?status=pending&limit=200", headers=admin)
assert q.status_code == 200, q.text[:200]
ids = [p["tsap_id"] for p in q.json().get("profiles", [])]
assert u["tsap_id"] in ids, f"the returned profile is not in the pending queue: {ids}"

print("rejected photo un-approves the profile, keeps the reason, and returns it to the queue: OK")

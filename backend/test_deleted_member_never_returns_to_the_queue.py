"""A member who asked to be deleted must never appear in the staff review queue.

Found on MV1011 on the live store: the record's status is "deleted" and the admin
queue still listed it as pending, with its photo. The queue filtered on is_approved
and is_banned only, and never looked at status - so approving from that queue would
have published somebody who had asked to be removed. Ids only here; no member data.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='deleted-queue-isolated-secret', WA_MODE='off',
                  STAFF_KEY='deleted-queue-staff-key')
from test_storage import isolate_test_stores
isolate_test_stores('deleted-queue')
real_connect = socket.socket.connect
socket.socket.connect = lambda self, address: None
from fastapi.testclient import TestClient
import main
from main import app

client = TestClient(app)
admin = {"X-Admin-Key": os.environ["STAFF_KEY"]}


def _seed(tsap_id, status, approved=False):
    main.DB_USERS.append({
        "tsap_id": tsap_id, "full_name": f"Fictional {tsap_id}", "gender": "Bride",
        "phone": "9000000001", "password_hash": "x", "is_approved": approved,
        "is_banned": False, "status": status, "photo_status": "pending",
        "photo_url": "/api/photos/x.jpg", "created_at": "2026-12-01T00:00:00",
    })


_seed("T-DELETED", "deleted")
_seed("T-PENDING", "pending")
_seed("T-APPROVED", "approved", approved=True)

r = client.get("/api/admin/profiles?status=pending&limit=200", headers=admin)
assert r.status_code == 200, r.text
ids = [p["tsap_id"] for p in r.json().get("profiles", [])]
assert "T-DELETED" not in ids, f"a deleted record is still offered for review: {ids}"
assert "T-PENDING" in ids, f"a pending record went missing from the queue: {ids}"
assert "T-APPROVED" not in ids, "an approved record is offered as pending"

r_all = client.get("/api/admin/profiles?status=all&limit=200", headers=admin)
assert r_all.status_code == 200
print("deleted record absent from pending queue, pending record present: OK")

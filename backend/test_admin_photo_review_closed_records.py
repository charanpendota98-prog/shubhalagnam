"""Closed profiles are omitted from photo review and cannot be acted on."""
import copy
import os

os.environ["TSAP_AUTH_MODE"] = "enforce"
from test_storage import isolate_test_stores
isolate_test_stores("admin-photo-review-closed-records")
from unittest.mock import patch

from fastapi.testclient import TestClient
import hardening as H
import main as M

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": H.ADMIN_KEY}


def record(tsap_id, status):
    return {
        "tsap_id": tsap_id,
        "full_name": "Synthetic Person",
        "status": status,
        "is_approved": status == "approved",
        "has_photo": True,
        "photo_url": f"/photos/{tsap_id}-photo.jpg",
        "photo_urls": [f"/photos/{tsap_id}-photo.jpg"],
        "photo_status": "pending",
        "photo_reason": "existing photo reason",
        "photo_reason_te": "existing photo reason te",
        "selfie_url": f"/photos/{tsap_id}-selfie.jpg",
        "selfie_status": "pending",
        "selfie_reason": "existing selfie reason",
        "selfie_reason_te": "existing selfie reason te",
    }


def set_users(*users):
    M.DB_USERS[:] = list(users)
    M._reindex_users()


def review(u, kind="photo", decision="rejected"):
    return client.post("/api/admin/photos/review", headers=ADMIN, json={
        "tsap_id": u["tsap_id"],
        "kind": kind,
        "revision": M._photo_review_revision(u, kind),
        "decision": decision,
        "reason": "test reason",
    })


def test_closed_and_banned_records_are_excluded_for_photo_and_selfie():
    deleted = record("DELETED-1", "deleted")
    banned = record("BANNED-1", "banned")
    pending = record("PENDING-1", "pending")
    set_users(deleted, banned, pending)

    response = client.get("/api/admin/photos/pending", headers=ADMIN)
    assert response.status_code == 200, response.text
    queue = response.json()["queue"]
    assert {(item["tsap_id"], item["kind"]) for item in queue} == {
        ("PENDING-1", "photo"), ("PENDING-1", "selfie")
    }, queue


def test_reviewing_deleted_record_is_refused_without_any_write():
    deleted = record("DELETED-2", "deleted")
    deleted.update(is_approved=True, has_photo=True)
    set_users(deleted)
    before = copy.deepcopy(deleted)

    with patch.object(M, "_persist_core_state", return_value=True) as persist, \
         patch.object(M, "_regenerate_profile_card", return_value=True) as regenerate, \
         patch.object(M.CONTROL_AUTH, "audit") as audit:
        response = review(deleted, decision="rejected")

    assert response.status_code == 409, response.text
    detail = response.json().get("detail")
    assert isinstance(detail, dict), response.text
    assert detail.get("reason") == "PROFILE_CLOSED", detail
    assert detail.get("message_en"), detail
    assert deleted == before, (deleted, before)
    persist.assert_not_called()
    regenerate.assert_not_called()
    audit.assert_not_called()


def test_reviewing_banned_record_is_refused_without_any_write():
    banned = record("BANNED-2", "banned")
    set_users(banned)
    before = copy.deepcopy(banned)

    with patch.object(M, "_persist_core_state", return_value=True) as persist, \
         patch.object(M, "_regenerate_profile_card", return_value=True) as regenerate, \
         patch.object(M.CONTROL_AUTH, "audit") as audit:
        response = review(banned, decision="rejected")

    assert response.status_code == 403, response.text
    detail = response.json().get("detail")
    assert isinstance(detail, dict), response.text
    assert detail.get("reason") == "PROFILE_BANNED", detail
    assert detail.get("message_en"), detail
    assert banned == before, (banned, before)
    persist.assert_not_called()
    regenerate.assert_not_called()
    audit.assert_not_called()


def test_normal_pending_photo_still_reviews_successfully():
    pending = record("PENDING-2", "pending")
    pending["is_approved"] = False
    set_users(pending)

    with patch.object(M, "_persist_core_state", return_value=True), \
         patch.object(M, "_regenerate_profile_card", return_value=True):
        response = review(pending, decision="approved")

    assert response.status_code == 200, response.text
    assert pending["photo_status"] == "approved"
    assert pending["has_photo"] is True


if __name__ == "__main__":
    tests = [value for name, value in list(globals().items()) if name.startswith("test_") and callable(value)]
    for test in tests:
        test()
        print("PASS", test.__name__)
    print(f"RESULT: {len(tests)} passed / 0 failed")

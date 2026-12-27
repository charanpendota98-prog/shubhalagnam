"""The photo review queue and its review endpoint agree about a member who has left.

The queue stopped listing a deleted member, but the predicate it used was narrower than
the one every other staff surface uses: erasure states plus the status word "deleted". A
record deactivated by its owner (status "inactive"), one at status "departed", or one
closed through account_closed while its status said something else still reached reviewers,
and /api/admin/photos/review accepted any profile id at all - so a staff key plus an id
from yesterday's queue could approve or reject the face of somebody who had left. On an
approved record a rejection also rewrote the status to "pending".

Both now read is_departed_member, which is the same predicate the directory, the queues and
the exports use. Isolated stores, synthetic records only.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("photo-review-closed")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="dev-admin-key-photo-closed",
                  TSAP_AUTH_SECRET="isolated-photo-closed-secret-" + "x" * 32,
                  PHOTO_CHECK_LOCK="/tmp/manavivaha-photo-review-closed.lock")
from fastapi.testclient import TestClient  # noqa: E402

import hardening  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}

DELETED = "MV-PHOTO-DELETED"
INACTIVE = "MV-PHOTO-INACTIVE"
DEPARTED = "MV-PHOTO-DEPARTED"
CLOSED_FLAG = "MV-PHOTO-CLOSEDFLAG"
LIVE = "MV-PHOTO-LIVE"


def _member(tsap_id: str, **fields) -> dict:
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id,
              "phone": "90000006" + tsap_id[-2:], "gender": "Bride", "age": 27,
              "district": "Nalgonda", "state": "TS", "caste": "Reddy", "religion": "Hindu",
              "job": "Teacher", "education": "BEd", "credits": 3, "plan": "FREE",
              "created_at": "2026-12-20T10:00:00", "is_approved": False, "status": "pending",
              "photo_status": "pending", "photo_url": "https://example.invalid/p.jpg"}
    record.update(fields)
    return record


@pytest.fixture
def store(monkeypatch):
    # Approving a photo rebuilds the profile card, which needs image assets this suite does
    # not carry. It runs after every check under test, so standing it in cannot hide a
    # refusal or an approval.
    monkeypatch.setattr(M, "_regenerate_profile_card", lambda user: True)
    users = [
        _member(DELETED, status="deleted", account_closed=True, erasure_state="pending"),
        _member(INACTIVE, status="inactive"),
        _member(DEPARTED, status="departed"),
        _member(CLOSED_FLAG, status="pending", account_closed=True, account_status="erasure_pending"),
        _member(LIVE, status="approved", is_approved=True),
    ]
    before = list(M.DB_USERS)
    M.DB_USERS[:] = users
    M._reindex_users()
    yield {u["tsap_id"]: u for u in users}
    M.DB_USERS[:] = before
    M._reindex_users()


def _queue_ids():
    r = CLIENT.get("/api/admin/photos/pending", headers=ADMIN)
    assert r.status_code == 200, r.text
    return [row["tsap_id"] for row in r.json()["queue"]]


@pytest.mark.parametrize("ident", [DELETED, INACTIVE, DEPARTED, CLOSED_FLAG])
def test_a_departed_member_is_not_in_the_photo_queue(store, ident):
    ids = _queue_ids()
    print("queue:", ids)
    assert ident not in ids, "a member who has left is offered to a photo reviewer"


def test_a_live_member_is_still_in_the_photo_queue(store):
    """The queue excludes members who left, not the work."""
    assert LIVE in _queue_ids()


@pytest.mark.parametrize("ident", [DELETED, INACTIVE, DEPARTED, CLOSED_FLAG])
def test_the_review_endpoint_refuses_a_departed_member(store, ident):
    record = store[ident]
    revision = M._photo_review_revision(record, "photo")
    r = CLIENT.post("/api/admin/photos/review",
                    json={"tsap_id": ident, "kind": "photo", "decision": "rejected",
                          "revision": revision, "reason": "synthetic probe"},
                    headers=ADMIN)
    print("review", ident, "->", r.status_code, r.text[:160])
    assert r.status_code == 409, "a departed member's photo was reviewed"
    assert r.json()["detail"]["reason"] == "PHOTO_REVIEW_CLOSED"
    assert record["photo_status"] == "pending", "the record was written despite the refusal"


def test_the_review_endpoint_still_reviews_a_live_member(store):
    record = store[LIVE]
    record["photo_status"] = "pending"
    revision = M._photo_review_revision(record, "photo")
    r = CLIENT.post("/api/admin/photos/review",
                    json={"tsap_id": LIVE, "kind": "photo", "decision": "approved",
                          "revision": revision},
                    headers=ADMIN)
    print("review live ->", r.status_code, r.text[:160])
    assert r.status_code == 200, r.text
    assert record["photo_status"] == "approved"

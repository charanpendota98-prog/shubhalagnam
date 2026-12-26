"""The owner cannot approve, reject or reset a record its member closed.

The admin approve route refused a closed record from the day it was written. The control
route refused one too - but only for moderation staff: the status gate sat inside
`if item["role"] != "owner"`, so the owner path had no gate at all. On a synthetic record
at status "deleted" + account_closed + erasure_pending, POST
/api/control/profile/{id}/action with action=approve as the owner answered 200 and the
record became status "approved", is_approved true and queued for publication. The same
request as a worker answered 409. The gate existed; it did not apply to the person whose
clicks are trusted most.

A second shape is the one that made the string gate unsafe on its own: a record closed
through `account_closed` or an erasure state while its `status` still says "pending".
`member_state` calls it departed and the status string says pending, so any check that
reads only the string passes it.

The refusal is on the record, not the role: every action on this route writes a record
for a member who is not there. Isolated stores, synthetic records only.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("closed-member-cannot-be-acted-on")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="dev-admin-key-closed-action",
                  TSAP_AUTH_SECRET="isolated-closed-action-secret-" + "x" * 32)
from fastapi.testclient import TestClient  # noqa: E402

import control_auth as CA  # noqa: E402
import hardening  # noqa: E402

OWNER_PASSWORD = "SyntheticOwnerClosedAction2026!"
os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps({
    "owner": {"username": "owner", "password_hash": CA.password_hash(OWNER_PASSWORD)},
    "worker": {"username": "worker", "password_hash": CA.password_hash(OWNER_PASSWORD), "role": "worker"},
})

import main as M  # noqa: E402

CLIENT = TestClient(M.app, raise_server_exceptions=False)

DELETED = "MV-CLOSED-ACTION-DELETED"
PENDING_BUT_CLOSED = "MV-CLOSED-ACTION-PENDINGCLOSED"
MARRIED = "MV-CLOSED-ACTION-MARRIED"
LIVE = "MV-CLOSED-ACTION-LIVE"


def _member(tsap_id: str, **fields) -> dict:
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id,
              "phone": "90000002" + tsap_id[-2:], "gender": "Bride", "age": 27,
              "district": "Nalgonda", "state": "TS", "caste": "Reddy", "religion": "Hindu",
              "job": "Teacher", "education": "BEd", "credits": 3, "plan": "FREE",
              "created_at": "2026-12-20T10:00:00", "is_approved": False, "status": "pending",
              "photo_status": "approved", "photo_url": "https://example.invalid/p.jpg",
              "has_photo": True}
    record.update(fields)
    return record


@pytest.fixture
def store(monkeypatch):
    users = [
        # The state from the finding: left, inside the erasure window, status says deleted.
        _member(DELETED, status="deleted", account_closed=True, account_status="erasure_pending",
                erasure_state="pending", erasure_requested_at="2026-12-21T09:00:00",
                erasure_due_at="2027-01-04T09:00:00"),
        # Closed through the erasure state while the status string still says pending. A check
        # that reads only the string passes this record.
        _member(PENDING_BUT_CLOSED, status="pending", account_closed=True,
                account_status="erasure_pending", erasure_state="pending"),
        # Live member, real state: staff may still not approve or reset it, and that is the
        # existing rule, not this fix.
        _member(MARRIED, status="married_fixed", is_approved=True),
        # The positive control: a genuinely pending live record still approves.
        _member(LIVE, status="pending"),
    ]
    before = list(M.DB_USERS)
    M.DB_USERS[:] = users
    M._reindex_users()
    # The card rebuild needs image assets this suite does not carry. It runs AFTER the guard,
    # so standing it in cannot hide the behaviour under test.
    monkeypatch.setattr(M, "_regenerate_profile_card", lambda user: True)
    yield {u["tsap_id"]: u for u in users}
    M.DB_USERS[:] = before
    M._reindex_users()


_SESSION = {"csrf": ""}


def _login(username: str = "owner") -> str:
    if username == "owner" and _SESSION["csrf"]:
        return _SESSION["csrf"]
    # The login throttle is process-wide: a directory run shares it with the module before
    # this one, and several logins in one module can trip it. The gate runs one file per
    # process; this keeps a directory run honest too.
    try:
        hardening._RL_BUCKETS.clear()
    except Exception:
        pass
    os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps({
        "owner": {"username": "owner", "password_hash": CA.password_hash(OWNER_PASSWORD)},
        "worker": {"username": "worker", "password_hash": CA.password_hash(OWNER_PASSWORD), "role": "worker"},
    })
    r = CLIENT.post("/api/control/login", json={"username": username, "password": OWNER_PASSWORD})
    assert r.status_code == 200, r.text
    csrf = (r.json() or {}).get("csrf")
    assert csrf, r.text
    _SESSION["csrf"] = str(csrf)
    return _SESSION["csrf"]


def _act(tsap_id: str, action: str, csrf: str):
    return CLIENT.post(f"/api/control/profile/{tsap_id}/action",
                       json={"action": action, "note": "synthetic refusal probe"},
                       headers={"X-Control-CSRF": csrf})


@pytest.mark.parametrize("action", ["approve", "reject", "pending"])
def test_the_owner_cannot_touch_a_departed_record(store, action):
    csrf = _login("owner")
    record = store[DELETED]
    r = _act(DELETED, action, csrf)
    print("owner", action, "->", r.status_code, r.text[:160])
    assert r.status_code == 409, "the owner was allowed to %s a departed record" % action
    body = r.json()["detail"]
    assert body["reason"] == "PROFILE_CLOSED"
    assert body["member_state"] == "departed"
    # Refused before any write: the record is exactly as it was.
    assert record["status"] == "deleted"
    assert record["is_approved"] is False
    assert record.get("publish_queued") in (None, False)


@pytest.mark.parametrize("action", ["approve", "pending"])
def test_a_record_closed_by_its_erasure_state_is_refused_even_while_status_says_pending(store, action):
    csrf = _login("owner")
    record = store[PENDING_BUT_CLOSED]
    r = _act(PENDING_BUT_CLOSED, action, csrf)
    print("owner", action, "on pending-but-closed ->", r.status_code, r.text[:160])
    assert r.status_code == 409, "a status-string-only gate would have passed this record"
    assert r.json()["detail"]["reason"] == "PROFILE_CLOSED"
    assert record["status"] == "pending"
    assert record["is_approved"] is False


def test_a_married_member_is_not_reset_by_the_owner(store):
    csrf = _login("owner")
    record = store[MARRIED]
    r = _act(MARRIED, "pending", csrf)
    print("owner pending on married_fixed ->", r.status_code, r.text[:160])
    assert r.status_code == 409
    assert record["status"] == "married_fixed", "a married member's status was overwritten"


def test_a_live_pending_member_still_approves(store):
    """The guard refuses closed records, not the route: live work still works."""
    csrf = _login("owner")
    record = store[LIVE]
    r = _act(LIVE, "approve", csrf)
    print("owner approve on live pending ->", r.status_code, r.text[:160])
    assert r.status_code == 200, r.text
    assert record["status"] == "approved"
    assert record["is_approved"] is True


def test_the_worker_was_already_refused_and_still_is(store):
    """The finding, held as a test: the gate existed for staff and not for the owner."""
    CLIENT.post("/api/control/logout")
    _SESSION["csrf"] = ""
    csrf = _login("worker")
    record = store[PENDING_BUT_CLOSED]
    r = _act(PENDING_BUT_CLOSED, "approve", csrf)
    print("worker approve on pending-but-closed ->", r.status_code, r.text[:160])
    assert r.status_code == 409
    assert record["status"] == "pending"
    assert record["is_approved"] is False

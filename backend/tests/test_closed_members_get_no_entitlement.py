"""A closed member is not given a plan, credits or a verification badge.

Three entitlement routes accepted any profile id and wrote to it: the console's own plan
modal (/api/control/profile/{id}/upgrade), the admin grant (/api/admin/grant-plan and its
three aliases) and the legacy credit gift (/api/admin/make_premium/{id}). A departed
record answered 200 and gained a plan and credits - measured: credits 3 -> 8, plan FREE ->
S_99 on a record at status "deleted" with erasure pending.

These are the (a) routes: the action creates a new entitlement for somebody who has left.
The (b) routes - a payment already taken, a payout already owed - are deliberately NOT
refused here; refusing them would strand money, and they are settled with the member's
state in the response instead.

Isolated stores, synthetic records only.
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

isolate_test_stores("closed-member-entitlement")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="dev-admin-key-entitlement",
                  TSAP_AUTH_SECRET="isolated-entitlement-secret-" + "x" * 32)
from fastapi.testclient import TestClient  # noqa: E402

import control_auth as CA  # noqa: E402
import hardening  # noqa: E402

OWNER_PASSWORD = "SyntheticOwnerEntitlement2026!"
os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps({
    "owner": {"username": "owner", "password_hash": CA.password_hash(OWNER_PASSWORD)},
})

import main as M  # noqa: E402

CLIENT = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}

DEPARTED = "MV-CLOSED-GRANT-DEPARTED"
PENDING_CLOSED = "MV-CLOSED-GRANT-PENDINGCLOSED"
LIVE = "MV-CLOSED-GRANT-LIVE"


def _member(tsap_id: str, **fields) -> dict:
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id,
              "phone": "90000003" + tsap_id[-2:], "gender": "Bride", "age": 27,
              "district": "Nalgonda", "state": "TS", "caste": "Reddy", "religion": "Hindu",
              "job": "Teacher", "education": "BEd", "credits": 3, "plan": "FREE",
              "created_at": "2026-12-20T10:00:00", "is_approved": False, "status": "pending",
              "photo_status": "approved", "photo_url": "https://example.invalid/p.jpg",
              "has_photo": True}
    record.update(fields)
    return record


@pytest.fixture
def store():
    users = [
        _member(DEPARTED, status="deleted", account_closed=True, account_status="erasure_pending",
                erasure_state="pending", erasure_requested_at="2026-12-21T09:00:00",
                erasure_due_at="2027-01-04T09:00:00"),
        _member(PENDING_CLOSED, status="pending", account_closed=True,
                account_status="erasure_pending", erasure_state="pending"),
        _member(LIVE, status="approved", is_approved=True),
    ]
    before = list(M.DB_USERS)
    M.DB_USERS[:] = users
    M._reindex_users()
    yield {u["tsap_id"]: u for u in users}
    M.DB_USERS[:] = before
    M._reindex_users()


_SESSION = {"csrf": ""}


def _login() -> str:
    if _SESSION["csrf"]:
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
    })
    r = CLIENT.post("/api/control/login", json={"username": "owner", "password": OWNER_PASSWORD})
    assert r.status_code == 200, r.text
    _SESSION["csrf"] = str((r.json() or {}).get("csrf"))
    return _SESSION["csrf"]


def _upgrade(tsap_id: str, csrf: str):
    return CLIENT.post(f"/api/control/profile/{tsap_id}/upgrade",
                       json={"plan": "S_99", "payment_mode": "UPI_QR", "utr": "SYNTH0001",
                             "notes": "synthetic complimentary grant", "amount": 99},
                       headers={"X-Control-CSRF": csrf})


def _grant(tsap_id: str):
    return CLIENT.post("/api/admin/grant-plan",
                       json={"tsap_id": tsap_id, "plan": "S_99", "payment_mode": "complimentary",
                             "reason": "synthetic probe reason"},
                       headers=ADMIN)


@pytest.mark.parametrize("ident", [DEPARTED, PENDING_CLOSED])
def test_the_console_plan_modal_refuses_a_closed_member(store, ident):
    csrf = _login()
    record = store[ident]
    r = _upgrade(ident, csrf)
    print("upgrade", ident, "->", r.status_code, r.text[:160])
    assert r.status_code == 409, "a closed member was given a plan from the console"
    assert r.json()["detail"]["reason"] == "PROFILE_CLOSED"
    assert record["plan"] == "FREE" and record["credits"] == 3


@pytest.mark.parametrize("ident", [DEPARTED, PENDING_CLOSED])
def test_the_admin_grant_refuses_a_closed_member(store, ident):
    record = store[ident]
    r = _grant(ident)
    print("grant-plan", ident, "->", r.status_code, r.text[:160])
    assert r.status_code == 409
    assert r.json()["detail"]["reason"] == "PROFILE_CLOSED"
    assert record["plan"] == "FREE" and record["credits"] == 3


def test_the_legacy_credit_gift_refuses_a_closed_member(store):
    record = store[DEPARTED]
    r = CLIENT.post(f"/api/admin/make_premium/{DEPARTED}?gift_credits=10", headers=ADMIN)
    print("make_premium ->", r.status_code, r.text[:160])
    assert r.status_code == 409
    assert record["credits"] == 3


def test_a_live_member_is_still_granted(store):
    """The refusal is about the record's state, not about the route."""
    record = store[LIVE]
    r = CLIENT.post(f"/api/admin/make_premium/{LIVE}?gift_credits=10", headers=ADMIN)
    print("make_premium on live ->", r.status_code, r.text[:160])
    assert r.status_code == 200, r.text
    assert record["credits"] == 13

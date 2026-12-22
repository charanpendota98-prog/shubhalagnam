"""The identity shadow must follow the JSON store when a member is added or removed.

Two paths left the two stores disagreeing, and reconcile reports a disagreement as
"reconciling" on the public status page:

1. The three-year retention sweep removes members from the JSON list and saves it, but
   nothing ever deleted from identity_members - sync_from_users only inserts and updates.
   So every swept member left a row behind, permanently, and the page read "reconciling"
   from the first sweep onward. There is no other delete path in the store.
2. An owner-added profile went into the JSON store through DBSTORE.save alone, skipping
   the sync, so the shadow was missing a member until some unrelated write ran the full
   path - self-healing, but hours on a quiet site.

Each test below asserts the state after the path runs, and each fails if its fix is
removed: with the delete call gone the swept member's row is still there and parity is
false; with the persist call gone the new member has no row and parity is false.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("identity-shadow-follows")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"
os.environ["STATUS_REFRESH_SECONDS"] = "0"

from starlette.requests import Request  # noqa: E402

import main  # noqa: E402
import enterprise_sql as ESQL  # noqa: E402
import identity_repo as IDENTITY_REPO  # noqa: E402
import matchpro as MP  # noqa: E402


def _reset() -> None:
    IDENTITY_REPO.ensure_schema()
    conn = IDENTITY_REPO._connect()
    try:
        conn.execute("DELETE FROM identity_members")
    finally:
        conn.close()
    main.DB_USERS[:] = []
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))


def _member(tsap_id: str, phone: str, *, created_at: str, credits: int = 0) -> dict:
    return {
        "tsap_id": tsap_id,
        "full_name": f"Member {tsap_id}",
        "phone": phone,
        "gender": "Female",
        "age": 27,
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "status": "approved",
        "is_approved": True,
        "account_status": "active",
        "photo_status": "approved",
        "photo_url": f"/photos/{tsap_id}.jpg",
        "credits": credits,
        "wallet": 0,
        "plan": "FREE",
        "created_at": created_at,
    }


def _identity_ids() -> set:
    conn = IDENTITY_REPO._connect()
    try:
        return {str(r["tsap_id"]) for r in conn.execute("SELECT tsap_id FROM identity_members").fetchall()}
    finally:
        conn.close()


def _parity() -> bool:
    return bool(IDENTITY_REPO.reconcile(main.DB_USERS, token_version_fn=main.token_version)["parity_ok"])


def _request() -> Request:
    return Request({
        "type": "http", "method": "POST", "path": "/api/control/profiles/add",
        "headers": [], "query_string": b"", "client": ("127.0.0.1", 12345),
    })


def test_a_retention_sweep_removes_the_identity_row_and_parity_holds():
    _reset()
    main.DB_USERS[:] = [
        _member("SWEEP1", "9300000001", created_at="2020-01-01T00:00:00"),
        _member("KEEP1", "9300000002", created_at="2026-12-01T00:00:00"),
    ]
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))
    assert _identity_ids() == {"SWEEP1", "KEEP1"}
    assert _parity() is True
    assert ESQL.count_search_projection() == 2

    result = main._retention_cycle(years=3)

    assert result["deleted"] == 1, result
    assert "SWEEP1" not in {u.get("tsap_id") for u in main.DB_USERS}
    assert _identity_ids() == {"KEEP1"}, (
        "the swept member's identity row must be gone: nothing else deletes one, so leaving "
        "it makes parity false for good"
    )
    assert _parity() is True, "the two stores must agree again after a sweep"
    assert ESQL.count_search_projection() == 1, "and the sweep must not stay findable in search"


def test_an_owner_added_profile_reaches_the_identity_shadow(monkeypatch):
    _reset()
    monkeypatch.setattr(main, "_control_write_guard", lambda request=None, roles=None: {"username": "owner"})

    religion = MP.RELIGIONS[0]
    payload = {
        "full_name": "Owner Added Member",
        "gender": "Bride",
        "age": "27",
        "religion": religion,
        "caste": MP.castes_for(religion)["castes"][0],
        "state": "TS",
        "district": main.TS_DISTRICTS_LIST[0],
        "phone": "9300000003",
        "consent_confirmed": True,
    }

    out = main.control_add_profile(payload, _request())

    tsap_id = out["tsap_id"]
    assert tsap_id in _identity_ids(), (
        "an owner-added profile must be in the identity shadow on the same request, not on "
        "whichever unrelated write happens next"
    )
    assert _parity() is True

"""
The search index must follow every mutation that changes what search can return.

This exists because removing the per-search rebuild took away something that had been
masking staleness. GET /api/v2/search used to rebuild the projection on every request, so
no matter which path changed a member, the next search corrected the index. With the
rebuild gone the index is only as fresh as the paths that persist, and the invariant that
replaces the masking is this: every mutation shape that changes the approved set, or a
field search filters on, leaves the projection matching the store.

What is covered here is the funnel those paths share - main._persist_core_state - walked
across each mutation shape: approve, reject, hide, deactivate, and a filtered-field edit
(caste, district, salary). Every mutating route in this app persists through that funnel
(60 call sites), so a shape that passes here passes for every route that produces it.

What is NOT covered, stated so nobody assumes otherwise: route-level authentication. The
control routes need an owner session cookie plus CSRF, which is a fixture this file does
not have. A route that mutates state and never reaches the funnel is also outside what a
test like this can see - and the last test below is the honest statement of that: a change
that is not persisted does not reach the index, by design.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("search-projection-freshness")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"

import main  # noqa: E402
import enterprise_sql as ESQL  # noqa: E402
import identity_repo as IDENTITY_REPO  # noqa: E402


def _member(tsap_id: str, phone: str, **overrides) -> dict:
    user = {
        "tsap_id": tsap_id,
        "full_name": f"Member {tsap_id}",
        "phone": phone,
        "gender": "Female",
        "age": 27,
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "mother_tongue": "Telugu",
        "salary": "₹12 LPA",
        "status": "pending",
        "is_approved": False,
        "account_status": "active",
        "created_at": "2026-12-21T09:00:00+00:00",
    }
    user.update(overrides)
    main.DB_USERS[:] = [u for u in main.DB_USERS if u.get("tsap_id") != tsap_id]
    main.DB_USERS.append(user)
    return user


def _approved_set() -> set:
    """The store's own answer to 'who should be searchable', by the same rule the
    projection uses. Written out here rather than imported so the test states the rule
    it is checking instead of inheriting it."""
    ids = set()
    for u in main.DB_USERS:
        if not isinstance(u, dict):
            continue
        if u.get("status") != "approved":
            continue
        if str(u.get("account_status") or "active").lower() in {"deleted", "deactivated", "married", "hidden"}:
            continue
        if u.get("hidden") or u.get("privacy_mode") == "hidden":
            continue
        tid = str(u.get("tsap_id") or "").strip().upper()
        if tid:
            ids.add(tid)
    return ids


def _projected_set() -> set:
    with ESQL._LOCK:
        conn = IDENTITY_REPO._connect()
        try:
            rows = conn.execute("SELECT tsap_id FROM search_projection").fetchall()
            return {str(r["tsap_id"]) for r in rows}
        finally:
            conn.close()


def _projected_row(tsap_id: str) -> dict:
    with ESQL._LOCK:
        conn = IDENTITY_REPO._connect()
        try:
            row = conn.execute("SELECT * FROM search_projection WHERE tsap_id = ?", (tsap_id,)).fetchone()
            return dict(row) if row else {}
        finally:
            conn.close()


def _fresh(label: str) -> None:
    assert _projected_set() == _approved_set(), (
        f"{label}: the search projection and the approved set disagree - "
        f"missing from the index: {sorted(_approved_set() - _projected_set())}, "
        f"stale in the index: {sorted(_projected_set() - _approved_set())}"
    )


def test_approval_reaches_the_index():
    user = _member("PFRESH1", "9000000301")
    main._persist_core_state()
    assert "PFRESH1" not in _projected_set(), "a pending profile must not be searchable"

    user["status"] = "approved"
    user["is_approved"] = True
    main._persist_core_state()
    _fresh("approval")


def test_rejection_removes_it_again():
    user = _member("PFRESH2", "9000000302", status="approved", is_approved=True)
    main._persist_core_state()
    assert "PFRESH2" in _projected_set()

    user["status"] = "rejected"
    user["is_approved"] = False
    main._persist_core_state()
    _fresh("rejection")


def test_hiding_removes_it_and_unhiding_restores_it():
    user = _member("PFRESH3", "9000000303", status="approved", is_approved=True)
    main._persist_core_state()

    user["hidden"] = True
    main._persist_core_state()
    _fresh("hide")
    assert "PFRESH3" not in _projected_set()

    user["hidden"] = False
    main._persist_core_state()
    _fresh("unhide")


def test_deactivation_removes_it():
    user = _member("PFRESH4", "9000000304", status="approved", is_approved=True)
    main._persist_core_state()

    user["account_status"] = "deactivated"
    main._persist_core_state()
    _fresh("deactivate")


def test_a_filtered_field_edit_reaches_the_index():
    user = _member("PFRESH5", "9000000305", status="approved", is_approved=True)
    main._persist_core_state()

    user["caste"] = "Kamma"
    user["district"] = "Guntur"
    user["salary"] = "₹30 LPA"
    main._persist_core_state()

    row = _projected_row("PFRESH5")
    assert row, "an approved profile must be in the index"
    assert row["caste"] == "Kamma", "a caste edit must reach the index - search filters on it"
    assert row["district"] == "Guntur", "a district edit must reach the index"
    assert row["salary_min_inr"] > 0, "a salary edit must reach the indexed bounds"


def test_a_change_that_is_not_persisted_does_not_reach_the_index():
    """The honest statement of the new invariant, and of what this file cannot catch.

    The index follows persistence, not memory. A path that mutates DB_USERS and never
    reaches _persist_core_state leaves search stale until the next path that does - which
    is exactly the bug class the old per-search rebuild used to mask. This test pins the
    behaviour so the failure is understood rather than discovered.
    """
    user = _member("PFRESH6", "9000000306", status="approved", is_approved=True)
    main._persist_core_state()

    user["hidden"] = True          # mutated, not persisted
    assert "PFRESH6" in _projected_set(), (
        "if this ever starts passing, the index has gained a source of truth other than "
        "persistence and this whole file needs rethinking"
    )

    main._persist_core_state()     # the next persist corrects it
    _fresh("after the next persist")

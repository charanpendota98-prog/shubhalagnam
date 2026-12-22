"""
The public status page must be a read.

GET /api/status used to answer a question whose answer changes only when a member is
approved, hidden or deleted by doing, on every anonymous view: an upsert per member
(sync_from_users), a full parity SELECT (reconcile), and a DELETE plus re-INSERT of every
approved profile inside BEGIN IMMEDIATE under the global lock (rebuild_search_projection).
The cheapest public page on the site therefore took the write lock, serialised against
real search and approval traffic on a single-CPU box.

Three things this file holds, in the order they can bite:

1. A status view performs no write. Asserted by making the two write sources raise: if a
   future change puts sync_from_users or rebuild_search_projection back on this path, this
   is the test that notices.
2. The report is not stale-but-confident. The payload carries checked_at, which is when
   the figures were read, and the page shows it - so a figure a few seconds old is never
   presented as a fresh one.
3. The write paths still refresh it. An approval that rebuilds the projection refreshes
   the snapshot immediately, without waiting for the timer.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("public-status-readonly")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"
# The timer is off in tests: the refresh paths are called explicitly, so a background
# thread would only make the assertions race.
os.environ["STATUS_REFRESH_SECONDS"] = "0"

from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402
import enterprise_ops as EOPS  # noqa: E402
import enterprise_sql as ESQL  # noqa: E402
import identity_repo as IDENTITY_REPO  # noqa: E402


def _approved(tsap_id: str, phone: str) -> dict:
    user = {
        "tsap_id": tsap_id,
        "full_name": f"Member {tsap_id}",
        "phone": phone,
        "gender": "Female",
        "age": 26,
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "salary": "₹12 LPA",
        "status": "approved",
        "is_approved": True,
        "account_status": "active",
        "photo_status": "approved",
        "photo_url": f"/photos/{tsap_id}.jpg",
        "created_at": "2026-12-21T09:00:00+00:00",
    }
    main.DB_USERS[:] = [u for u in main.DB_USERS if u.get("tsap_id") != tsap_id]
    main.DB_USERS.append(user)
    return user


def test_a_status_view_performs_no_write(monkeypatch):
    """The two write sources on the old path must not be reached by a public GET."""
    client = TestClient(main.app)
    _approved("PSTATUS1", "9000000101")
    main._persist_core_state()          # a write path: it may rebuild and refresh
    EOPS.refresh_public_status(indexed_profiles=ESQL.count_search_projection())

    def _no_write(*args, **kwargs):
        raise AssertionError("a public status view must not write: it reached a write path")

    monkeypatch.setattr(IDENTITY_REPO, "sync_from_users", _no_write)
    monkeypatch.setattr(ESQL, "rebuild_search_projection", _no_write)

    for _ in range(3):
        response = client.get("/api/status")
        assert response.status_code == 200
        assert response.json()["success"] is True


def test_the_snapshot_says_when_it_was_checked():
    """A figure that is a few seconds old must be able to say so."""
    client = TestClient(main.app)
    _approved("PSTATUS2", "9000000102")
    first = EOPS.refresh_public_status(indexed_profiles=ESQL.count_search_projection())
    assert first["checked_at"], "the report must carry the time its figures were read"

    served = client.get("/api/status").json()
    assert served["checked_at"] == first["checked_at"], (
        "a status view must serve the stored snapshot, not build a new one with a fresh "
        "timestamp - a fresh stamp on an old figure is the stale-but-confident failure"
    )
    assert served["components"] == first["components"], (
        "the served report must be the snapshot, entry for entry"
    )


def test_the_write_paths_refresh_the_snapshot():
    """An approval that rebuilds the projection refreshes the page's figures at once."""
    client = TestClient(main.app)
    _approved("PSTATUS3", "9000000103")
    main._persist_core_state()
    before_report = client.get("/api/status").json()
    before_version = EOPS.status_snapshot_version()

    _approved("PSTATUS4", "9000000104")
    main._persist_core_state()          # rebuilds the projection and refreshes the snapshot

    after_report = client.get("/api/status").json()
    # The version, not checked_at: checked_at is a wall-clock string with second
    # granularity, so two refreshes inside the same second are indistinguishable in it
    # and an assertion on it passes or fails with how fast the machine is. The version
    # is the fact that a refresh happened.
    assert EOPS.status_snapshot_version() > before_version, (
        "the snapshot was not refreshed by the write path: an approval that rebuilds the "
        "projection must refresh the published figures at once, without waiting for the timer"
    )
    assert after_report["components"]["search_v2_projection"] != before_report["components"]["search_v2_projection"], (
        "a member approved through the write path must change the published count without "
        "waiting for the timer"
    )


def test_the_count_is_a_read_not_a_rebuild(monkeypatch):
    """The projection count comes from one SELECT, never from a rebuild."""
    def _no_rebuild(*args, **kwargs):
        raise AssertionError("counting the projection must not rebuild it")

    monkeypatch.setattr(ESQL, "rebuild_search_projection", _no_rebuild)
    assert isinstance(ESQL.count_search_projection(), int)

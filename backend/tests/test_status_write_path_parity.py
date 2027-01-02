"""
A write-path refresh must not publish a parity verdict it did not compute.

refresh_public_status used to take sql_parity_ok: bool = True. The three write paths that
refresh the snapshot - _persist_core_state (main.py:3932), registration (main.py:5183) and
the admin search rebuild (enterprise_router.py:258) - all call it with indexed_profiles
only, because none of them runs the parity reconcile. So every registration, approval and
rebuild republished "transactional_sql_plane: operational" for a check nobody had run, and
restamped checked_at to the moment it had not run it. The page shows checked_at as
"Checked: <time>", so a visitor was told the parity check was taken seconds ago when the
last real check could have been minutes or hours earlier.

The fix: sql_parity_ok is Optional[bool] = None. None means "this refresh measured the
counts and nothing else", and the report then carries the last measured verdict AND its
checked_at. The timer and the first view pass the real bool and restamp as before.

Asserted on the snapshot's monotonic version, never on a timestamp string: checked_at has
second granularity, so two refreshes inside the same second produce the same string and an
assertion on it passes or fails with how fast the machine is.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("status-write-path-parity")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"
os.environ["STATUS_REFRESH_SECONDS"] = "0"

import enterprise_ops as EOPS  # noqa: E402


def _empty_snapshot(monkeypatch):
    """Start each test from a process that has published nothing yet."""
    monkeypatch.setitem(EOPS._STATUS_SNAPSHOT, "report", None)
    monkeypatch.setitem(EOPS._STATUS_SNAPSHOT, "refreshed_at", None)
    monkeypatch.setitem(EOPS._STATUS_SNAPSHOT, "version", 0)


def test_a_write_path_refresh_keeps_the_measured_verdict_its_time_and_updates_the_counts(monkeypatch):
    """Two separable facts: the verdict does not move, its timestamp does not move, the counts do."""
    _empty_snapshot(monkeypatch)

    # A real measurement, the way the timer and the first view take one.
    measured = EOPS.refresh_public_status(sql_parity_ok=False, indexed_profiles=1)
    version_before = EOPS.status_snapshot_version()
    assert measured["components"]["transactional_sql_plane"] == "reconciling"
    assert measured["overall_status"] == "degraded"

    # A write path refreshes the figures exactly as main.py:3932 and :5183 call it:
    # indexed_profiles only, no parity argument, because it did not run a parity check.
    EOPS.refresh_public_status(indexed_profiles=2)

    after = EOPS.read_public_status()
    assert EOPS.status_snapshot_version() > version_before, (
        "the write path must still refresh the snapshot: the counts changed, so the "
        "figures the page serves changed with them"
    )
    assert after["components"]["transactional_sql_plane"] == "reconciling", (
        "a write-path refresh republished a parity verdict it did not compute: the last "
        "real measurement said reconciling and the page now says operational"
    )
    assert after["overall_status"] == "degraded", (
        "overall_status is derived from the parity verdict, so it must not recover on a "
        "refresh that did not measure parity"
    )
    assert after["checked_at"] == measured["checked_at"], (
        "a write-path refresh restamped checked_at, so the page tells the visitor the "
        "parity check was taken at a moment when no parity check ran"
    )
    assert "2 indexed public profiles" in after["components"]["search_v2_projection"], (
        "the counts are the thing a write-path refresh does measure, and they must land"
    )


def test_a_real_measurement_still_writes_the_verdict(monkeypatch):
    """The timer's path is untouched: passing the bool publishes it and restamps."""
    _empty_snapshot(monkeypatch)

    EOPS.refresh_public_status(sql_parity_ok=False, indexed_profiles=1)
    version_before = EOPS.status_snapshot_version()

    EOPS.refresh_public_status(sql_parity_ok=True, indexed_profiles=1)

    after = EOPS.read_public_status()
    assert EOPS.status_snapshot_version() > version_before
    assert after["components"]["transactional_sql_plane"] == "operational", (
        "a real measurement must still be able to publish its verdict"
    )
    assert after["overall_status"] == "operational"


def test_a_write_path_with_nothing_measured_yet_publishes_no_claim(monkeypatch):
    """No verdict to carry means no verdict to publish, not a default of operational."""
    _empty_snapshot(monkeypatch)

    EOPS.refresh_public_status(indexed_profiles=7)

    assert EOPS.read_public_status() is None, (
        "a write path published a report before any parity check had run, so the first "
        "thing the page serves is a claim nothing measured"
    )
    assert EOPS.status_snapshot_version() == 0

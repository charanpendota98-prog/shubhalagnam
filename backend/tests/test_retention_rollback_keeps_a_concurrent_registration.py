"""Retention's failed save must neither delete a new member nor leave memory and disk split.

_retention_cycle archives the profiles retention selected, lets the retention module delete
them from the live lists, then saves. When that save fails it restores the lists from a
snapshot taken before the run, and three things can go wrong there:

  * a registration that committed while retention was running is not in the snapshot, so
    replacing the list with the snapshot deletes the new member instead of the old one;
  * an interest, view or shortlist save written while the run was in flight is dropped the
    same way;
  * the store keeps whatever the last successful save wrote, so restoring only memory can
    leave disk holding the deletion - and this path has nobody watching it, because it is a
    scheduled job and the failure it reacts to is the store being unwell.

So the rollback merges, re-persists, and if the re-persist also fails it says so with the
profiles that are now divergent. A silent failed rollback is the defect, not the failure.

SEAMS. ``RETENTION.run`` is replaced by a stub that deletes one profile the way retention
does and commits, inside that window, one registration (real append under the real
``_REGISTER_LOCK`` with the real force-save) plus one interest, view and save from other
requests. The real archive, preview and logging are not the subject. ``_retention_save`` is
replaced by the failing save the route reacts to. Every stub counts its calls and the tests
assert the counts, so the instrument proves itself rather than manufacturing the answer.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from test_storage import isolate_test_stores

isolate_test_stores("retention-rollback-merge")
os.environ.update(APP_ENV="test", TSAP_AUTH_MODE="enforce")

import db_store as DBSTORE  # noqa: E402
import main  # noqa: E402


def _snapshot():
    return DBSTORE.snapshot(main.DB_USERS, main.DB_INTERESTS, main.DB_PAYMENTS, main.DB_OTPS,
                            main.VERIFIED_PHONES, main.DB_VIEWS, main.DB_SAVES, main.DB_DIGEST,
                            main.DB_REPORTS, main.DB_BLOCKS)


def _ids():
    return [u.get("tsap_id") for u in main.DB_USERS]


def _seed():
    main.DB_USERS.clear()
    main.DB_INTERESTS.clear()
    main.DB_VIEWS.clear()
    main.DB_SAVES.clear()
    main.DB_USERS.extend([
        {"tsap_id": "OLD-1", "phone": "9000000031", "full_name": "Old One", "status": "approved"},
        {"tsap_id": "KEEP-1", "phone": "9000000032", "full_name": "Keep One", "status": "approved"},
    ])
    main.DB_INTERESTS.append({"from_id": "KEEP-1", "to_id": "OLD-1", "status": "pending",
                              "at": "2026-01-01T00:00:00"})
    main.DB_VIEWS.append({"tsap_id": "OLD-1", "viewer_id": "KEEP-1", "at": "2026-01-01T00:00:00"})
    main.DB_SAVES.append({"tsap_id": "OLD-1", "saved_id": "KEEP-1", "at": "2026-01-01T00:00:00"})
    main._reindex_users()
    assert DBSTORE.save(_snapshot(), force=True), "the seeded records could not be saved"


class _RetentionRunThatDeletesOneAndLetsOtherRequestsIn:
    """Deletes OLD-1 the way retention does, then commits writes from other requests."""

    def __init__(self, calls):
        self.calls = calls

    def run(self, users, interests, views, saves, years=None):
        self.calls["runs"] += 1
        users[:] = [u for u in users if u.get("tsap_id") != "OLD-1"]
        interests[:] = [i for i in interests if i.get("to_id") != "OLD-1"]
        views[:] = [v for v in views if v.get("tsap_id") != "OLD-1"]
        saves[:] = [s for s in saves if s.get("saved_id") != "OLD-1"]

        with main._REGISTER_LOCK:
            main.DB_USERS.append({"tsap_id": "MEMBER-1", "phone": "9000000033",
                                  "full_name": "Member One", "status": "pending",
                                  "is_approved": False, "credits": 3})
            self.calls["registrations"] += 1
            assert DBSTORE.save(_snapshot(), force=True), "the registration could not be saved"

        main.DB_INTERESTS.append({"from_id": "KEEP-1", "to_id": "MEMBER-1", "status": "pending",
                                  "at": "2026-01-01T00:00:01"})
        main.DB_VIEWS.append({"tsap_id": "MEMBER-1", "viewer_id": "KEEP-1", "at": "2026-01-01T00:00:01"})
        main.DB_SAVES.append({"tsap_id": "MEMBER-1", "saved_id": "KEEP-1", "at": "2026-01-01T00:00:01"})
        return {"success": True, "deleted": 1}


def _wire(monkeypatch, fail_times):
    """Point the cycle at the stub run and a save that fails ``fail_times`` then runs for real."""
    calls = {"save": 0, "runs": 0, "registrations": 0}
    real_save = main._retention_save

    def save_that_fails_then_runs_for_real():
        calls["save"] += 1
        if calls["save"] <= fail_times:
            return False
        return real_save()

    monkeypatch.setattr(main, "RETENTION", _RetentionRunThatDeletesOneAndLetsOtherRequestsIn(calls))
    monkeypatch.setattr(main, "_retention_save", save_that_fails_then_runs_for_real)
    return calls


def test_the_rollback_restores_memory_and_re_persists_the_restore(monkeypatch):
    _seed()
    calls = _wire(monkeypatch, fail_times=1)

    with pytest.raises(RuntimeError) as raised:
        main._retention_cycle()

    assert "retention archive was created" in str(raised.value)
    assert calls == {"save": 2, "runs": 1, "registrations": 1}, (
        "the save was expected to fail once and be re-attempted once; re-check what this proves")

    ids = _ids()
    assert "OLD-1" in ids, "the rollback did not undo retention's deletion: " + repr(ids)
    assert "KEEP-1" in ids
    assert "MEMBER-1" in ids, (
        "the rollback replaced the member list with its pre-state and deleted the member who "
        "registered while retention was running: " + repr(ids))
    assert ids.count("MEMBER-1") == 1
    assert main._find_user("MEMBER-1") is not None, "the concurrent member was not reindexed"

    # The re-persist is the half that used to be missing: the store must agree with memory.
    on_disk = [u.get("tsap_id") for u in (DBSTORE.load() or {}).get("users", [])]
    assert "OLD-1" in on_disk, "the store still holds retention's deletion: " + repr(on_disk)
    assert "MEMBER-1" in on_disk, "the member is missing from the store: " + repr(on_disk)
    assert "KEEP-1" in on_disk


def test_a_rollback_that_cannot_be_re_persisted_says_so_with_the_divergent_profiles(monkeypatch):
    _seed()
    calls = _wire(monkeypatch, fail_times=2)

    with pytest.raises(RuntimeError) as raised:
        main._retention_cycle()

    message = str(raised.value)
    assert "could not be re-persisted" in message, (
        "a rollback that could not be persisted was reported as an ordinary save failure: "
        + repr(message))
    assert "OLD-1" in message, "the divergent profiles were not named: " + repr(message)
    assert "MEMBER-1" in message, "the divergent profiles were not named: " + repr(message)
    assert calls == {"save": 2, "runs": 1, "registrations": 1}

    # Memory is still the correct side of the disagreement.
    ids = _ids()
    assert "OLD-1" in ids and "MEMBER-1" in ids and ids.count("MEMBER-1") == 1


def test_an_interest_view_or_save_written_during_the_run_survives_the_rollback(monkeypatch):
    _seed()
    calls = _wire(monkeypatch, fail_times=1)

    with pytest.raises(RuntimeError):
        main._retention_cycle()

    assert calls["runs"] == 1

    interests = [(i.get("from_id"), i.get("to_id")) for i in main.DB_INTERESTS]
    assert ("KEEP-1", "OLD-1") in interests, (
        "the rollback dropped the interest retention had removed: " + repr(interests))
    assert ("KEEP-1", "MEMBER-1") in interests, (
        "the rollback replaced DB_INTERESTS with its pre-state and dropped an interest sent "
        "while retention was running: " + repr(interests))

    views = [(v.get("tsap_id"), v.get("viewer_id")) for v in main.DB_VIEWS]
    assert ("OLD-1", "KEEP-1") in views
    assert ("MEMBER-1", "KEEP-1") in views, (
        "the rollback replaced DB_VIEWS with its pre-state and dropped a view recorded while "
        "retention was running: " + repr(views))

    saves = [(s.get("tsap_id"), s.get("saved_id")) for s in main.DB_SAVES]
    assert ("OLD-1", "KEEP-1") in saves
    assert ("MEMBER-1", "KEEP-1") in saves, (
        "the rollback replaced DB_SAVES with its pre-state and dropped a shortlist save made "
        "while retention was running: " + repr(saves))

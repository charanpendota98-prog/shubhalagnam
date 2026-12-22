"""A member who registers while retention is deleting old profiles must not be deleted with them.

_retention_cycle archives the profiles retention selected, lets the retention module delete
them from the live lists, then saves. When the save fails it restores the lists from a
snapshot taken before the run, with ``DB_USERS[:] = before[0]``. A registration that commits
while retention is running is not in that snapshot, so the rollback deletes the new member
instead of the old one - and this path has nobody watching it: it is a scheduled job, and the
failure it reacts to is the store being unwell.

The rollback still has to restore the profiles retention deleted. Both have to be true at
once, which is what the merge does.

SEAMS. ``RETENTION.run`` is replaced by a stub that deletes one profile from the live list
and commits a registration inside that window; the real archive, preview and logging are not
the subject. ``_retention_save`` is replaced by the failing save the route reacts to. Both
stubs count their calls and the test asserts the counts, so the instrument proves itself.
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


def test_a_registration_committed_during_retention_survives_the_failed_save(monkeypatch):
    main.DB_USERS.clear()
    main.DB_INTERESTS.clear()
    main.DB_VIEWS.clear()
    main.DB_SAVES.clear()
    main.DB_USERS.extend([
        {"tsap_id": "OLD-1", "phone": "9000000031", "full_name": "Old One", "status": "approved"},
        {"tsap_id": "KEEP-1", "phone": "9000000032", "full_name": "Keep One", "status": "approved"},
    ])
    main._reindex_users()
    assert DBSTORE.save(_snapshot(), force=True), "the seeded members could not be saved"

    calls = {"save": 0, "runs": 0, "registrations": 0}

    class RetentionRunThatDeletesOneAndLetsAMemberRegister:
        def run(self, users, interests, views, saves, years=None):
            calls["runs"] += 1
            users[:] = [u for u in users if u.get("tsap_id") != "OLD-1"]
            with main._REGISTER_LOCK:
                main.DB_USERS.append({"tsap_id": "MEMBER-1", "phone": "9000000033",
                                      "full_name": "Member One", "status": "pending",
                                      "is_approved": False, "credits": 3})
                calls["registrations"] += 1
                assert DBSTORE.save(_snapshot(), force=True), "the registration could not be saved"
            return {"success": True, "deleted": 1}

    def failing_retention_save():
        calls["save"] += 1
        return False

    monkeypatch.setattr(main, "RETENTION", RetentionRunThatDeletesOneAndLetsAMemberRegister())
    monkeypatch.setattr(main, "_retention_save", failing_retention_save)

    with pytest.raises(RuntimeError) as raised:
        main._retention_cycle()

    assert "retention archive was created" in str(raised.value)
    assert calls == {"save": 1, "runs": 1, "registrations": 1}, (
        "a stub ran a different number of times; re-check what it proves")

    ids = [u.get("tsap_id") for u in main.DB_USERS]
    assert "OLD-1" in ids, "the rollback did not undo retention's deletion: " + repr(ids)
    assert "KEEP-1" in ids
    assert "MEMBER-1" in ids, (
        "the rollback replaced the member list with its pre-state and deleted the member who "
        "registered while retention was running: " + repr(ids))
    assert ids.count("MEMBER-1") == 1
    assert main._find_user("MEMBER-1") is not None, "the concurrent member was not reindexed"

    on_disk = [u.get("tsap_id") for u in (DBSTORE.load() or {}).get("users", [])]
    assert "MEMBER-1" in on_disk, "the member is missing from the store: " + repr(on_disk)
    # OLD-1's durability is deliberately not asserted. Retention's rollback restores memory;
    # it does not re-persist, and the registration's own save inside the window committed
    # whatever memory held at that moment. That is a property of _retention_cycle as it
    # stands, older than this fix, and not the defect this test is about.

"""A plan grant that cannot persist must not discard a member who registered during it.

Both staff grant routes snapshot the member list, mutate one member, persist, and on a
failed persist call ``_restore_user_snapshot``. That helper restored the list by slice
assignment (``DB_USERS[:] = refs``), which is atomic under the GIL but still replaces the
whole list with the pre-state. A registration that committed in the window between the
snapshot and the rollback is not in the pre-state, so the rollback deleted it from memory
and the route's own best-effort persist then wrote the member-less list over the store.
Neither route takes ``_REGISTER_LOCK`` (its four sites are the registration paths), so the
window is real: a registration commits inside it whenever the store write is slow enough.

The store write failing is exactly when this lands - the system is already unwell and
nobody is watching - and the member's next sign-in is a 404 on their own profile.

SEAMS, so this proof is not mistaken for more than it is. The registration side is the real
append under the real ``_REGISTER_LOCK`` with the real force-save, but it is not the full
HTTP ``/api/register`` flow: the subject is the rollback, not registration. Only
``_persist_core_state`` is replaced, and it is replaced to make the window deterministic -
it commits a registration and then reports the failure the route reacts to. The second call
is the route's own best-effort restore, and it runs the real persist, so the store on disk
is also checked rather than only the in-memory list.

COUNT THE CALLS. An earlier version of this harness appended on every call to the stub, so
the route's best-effort persist re-added the member the rollback had just deleted and the
defect looked like no defect. The stub here appends on its first call only, and the test
asserts that count so a future edit cannot quietly reintroduce the same blindness.
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from test_storage import isolate_test_stores

isolate_test_stores("grant-rollback-merge")
os.environ.update(APP_ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="grant-rollback-admin-" + "z" * 40)

from fastapi import HTTPException  # noqa: E402
from starlette.requests import Request  # noqa: E402

import db_store as DBSTORE  # noqa: E402
import main  # noqa: E402


def _snapshot():
    return DBSTORE.snapshot(main.DB_USERS, main.DB_INTERESTS, main.DB_PAYMENTS, main.DB_OTPS,
                            main.VERIFIED_PHONES, main.DB_VIEWS, main.DB_SAVES, main.DB_DIGEST,
                            main.DB_REPORTS, main.DB_BLOCKS)


def _admin_request():
    scope = {"type": "http", "method": "POST", "path": "/api/admin/grant-plan",
             "headers": [(b"x-admin-key", os.environ["ADMIN_KEY"].encode())], "query_string": b""}

    async def receive():
        return {"type": "http.request", "body": b"{}", "more_body": False}

    return Request(scope, receive)


def _ids():
    return [u.get("tsap_id") for u in main.DB_USERS]


def test_a_failed_grant_persist_keeps_the_member_registered_during_it(monkeypatch):
    main.DB_USERS.clear()
    main.DB_USERS.append({"tsap_id": "TARGET-1", "phone": "9000000011", "full_name": "Target One",
                          "status": "approved", "is_approved": True, "credits": 3})
    main._reindex_users()
    assert DBSTORE.save(_snapshot(), force=True), "the seeded member could not be saved"

    calls = {"persist": 0, "registrations": 0}
    real_persist = main._persist_core_state

    def persist_with_a_registration_inside_it():
        calls["persist"] += 1
        if calls["persist"] == 1:
            # The registration commits inside the route's snapshot -> rollback window.
            with main._REGISTER_LOCK:
                main.DB_USERS.append({"tsap_id": "MEMBER-1", "phone": "9000000022",
                                      "full_name": "Member One", "status": "pending",
                                      "is_approved": False, "credits": 3})
                calls["registrations"] += 1
                assert DBSTORE.save(_snapshot(), force=True), "the registration could not be saved"
            return False          # the store write the route reacts to failed
        return real_persist()     # the route's best-effort restore, for real

    monkeypatch.setattr(main, "_persist_core_state", persist_with_a_registration_inside_it)

    with pytest.raises(HTTPException) as raised:
        main.api_admin_grant_plan(
            {"tsap_id": "TARGET-1", "plan": "S_99", "method": "ADMIN_COMPLIMENTARY",
             "notes": "harness grant: rollback proof"},
            _admin_request())

    assert raised.value.status_code == 503
    assert raised.value.detail == "Plan grant could not be saved safely. Please try again."
    assert calls["persist"] == 2, "the route's persist call count changed; re-check the stub"
    assert calls["registrations"] == 1, "the stub appended a registration on more than one call"

    survivors = _ids()
    assert "MEMBER-1" in survivors, (
        "the rollback replaced the member list with its pre-state and deleted a member who "
        "registered during the grant: " + repr(survivors))
    assert survivors.count("MEMBER-1") == 1, "the rollback duplicated the concurrent member"
    assert survivors.count("TARGET-1") == 1

    # The rollback still does its own job: the grant is gone from the target.
    target = main._find_user("TARGET-1")
    assert target is not None
    assert target.get("credits") == 3, "the failed grant was not rolled back off the target"
    assert "plan" not in target
    # And the member is reachable through the lookup maps the rest of the app uses.
    assert main._find_user("MEMBER-1") is not None, "the concurrent member was not reindexed"

    on_disk = [u.get("tsap_id") for u in (DBSTORE.load() or {}).get("users", [])]
    assert "MEMBER-1" in on_disk, (
        "the member is missing from the store after the route's best-effort restore: " + repr(on_disk))
    assert "TARGET-1" in on_disk


def test_the_helper_keeps_an_entry_appended_after_the_snapshot():
    main.DB_USERS.clear()
    main.DB_USERS.extend([{"tsap_id": "A", "credits": 3}, {"tsap_id": "B", "credits": 3}])
    before_refs = list(main.DB_USERS)
    before_values = copy.deepcopy(main.DB_USERS)

    main.DB_USERS[0]["credits"] = 99        # the mutation that could not be saved
    main.DB_USERS.append({"tsap_id": "C", "credits": 3})   # a registration in the window

    main._restore_user_snapshot(before_values, before_refs)

    assert _ids() == ["A", "B", "C"]
    assert main.DB_USERS[0]["credits"] == 3, "the pre-state was not restored in place"
    assert main.DB_USERS[0] is before_refs[0], "the in-place reference was replaced"


def test_the_helper_does_not_duplicate_a_member_it_already_holds():
    main.DB_USERS.clear()
    main.DB_USERS.extend([{"tsap_id": "A", "credits": 3}])
    before_refs = list(main.DB_USERS)
    before_values = copy.deepcopy(main.DB_USERS)

    # A rebind (store restore, another route) replaced the live objects with equal records.
    main.DB_USERS[:] = [{"tsap_id": "A", "credits": 3}]

    main._restore_user_snapshot(before_values, before_refs)

    assert _ids() == ["A"], "the helper kept a second copy of a member it had already restored"


def test_the_helper_merges_when_the_caller_passed_no_references():
    main.DB_USERS.clear()
    main.DB_USERS.extend([{"tsap_id": "A", "credits": 3}])
    before_values = copy.deepcopy(main.DB_USERS)

    main.DB_USERS[0]["credits"] = 99
    main.DB_USERS.append({"tsap_id": "C", "credits": 3})

    main._restore_user_snapshot(before_values)

    assert _ids() == ["A", "C"]
    assert main.DB_USERS[0]["credits"] == 3

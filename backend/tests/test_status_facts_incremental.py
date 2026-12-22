"""The status report's store facts must not be re-derived when nothing changed.

The report needs two facts from the store: whether the JSON members and the SQL shadow
agree (the parity check, which reads every member) and how many profiles the projection
holds (one COUNT). Deriving both on every refresh made a refresh cost grow with the
member list although the answer changes only when a member is written.

What this file holds, in the order it can go wrong:

1. A warm pair is not re-derived. Asserted by making reconcile raise: if a future change
   puts the full derivation back on every refresh, this is the test that notices.
2. A write invalidates the pair. note_store_mutation() is what every member-write path
   calls; after it, the next refresh derives again.
3. A write that never bumped the counter is still caught, by the backstop, within one
   interval - the report is correct after the change, not merely fast.
4. A cold process derives on its first call rather than serving an aggregate it never
   built.
5. The report built from a cached pair is entry-for-entry the report a full derivation
   produces. Speed that changes the answer is the failure this whole change risks.
"""
from __future__ import annotations

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("status-facts-incremental")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"
os.environ["STATUS_REFRESH_SECONDS"] = "0"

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
        "salary": "\u20b912 LPA",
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


def _facts():
    return EOPS.status_facts(
        users=main.DB_USERS,
        token_version_fn=main.token_version,
        count_fn=ESQL.count_search_projection,
    )


def _reset_store(monkeypatch, *, backstop_seconds: int = 60) -> None:
    monkeypatch.setenv("STATUS_FULL_RECONCILE_SECONDS", str(backstop_seconds))
    EOPS.reset_status_facts()
    main.DB_USERS[:] = []
    # Empty the shadow store too: sync_from_users writes and updates but never deletes, so
    # a row left by an earlier test would make parity false before the test starts.
    IDENTITY_REPO.ensure_schema()
    conn = IDENTITY_REPO._connect()
    try:
        conn.execute("DELETE FROM identity_members")
    finally:
        conn.close()
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))


def test_a_warm_pair_is_not_derived_again(monkeypatch):
    _reset_store(monkeypatch)
    _approved("FACTS1", "9100000101")
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))

    first = _facts()
    assert first["derived"] == "full", "a cold process must derive on its first call"

    def _no_read(*_args, **_kwargs):
        raise AssertionError("a warm pair must not read the store: reconcile was reached")

    monkeypatch.setattr(IDENTITY_REPO, "reconcile", _no_read)
    monkeypatch.setattr(ESQL, "count_search_projection", _no_read)

    second = _facts()
    assert second["derived"] == "cached", "a warm pair inside the backstop window must be served"
    assert second["sql_parity_ok"] == first["sql_parity_ok"]
    assert second["indexed_profiles"] == first["indexed_profiles"]


def test_a_write_invalidates_the_pair(monkeypatch):
    _reset_store(monkeypatch)
    _approved("FACTS2", "9100000102")
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))
    assert _facts()["derived"] == "full"

    EOPS.note_store_mutation()

    assert _facts()["derived"] == "full", "a bumped generation must force a derivation"


def test_the_backstop_catches_a_write_that_never_bumped(monkeypatch):
    """The one failure an incremental pair cannot see: a write from a path that forgot.

    Simulated by writing the store directly - a new member in SQL and in the projection -
    and never calling note_store_mutation(). The cached pair is stale for one backstop
    window and then the report is right again, without a restart.
    """
    _reset_store(monkeypatch, backstop_seconds=1)
    _approved("FACTS3", "9100000103")
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))
    before = _facts()
    assert before["indexed_profiles"] == 1

    # A write from a path that does not know about the facts cache.
    _approved("FACTS4", "9100000104")
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))

    stale = _facts()
    assert stale["derived"] == "cached", "nothing bumped, so the pair is still the cached one"
    assert stale["indexed_profiles"] == 1, "the cached pair is stale until the backstop runs"

    # One backstop window later, with no bump and no restart.
    with EOPS._STATUS_FACTS_LOCK:
        EOPS._STATUS_FACTS["derived_at"] = time.monotonic() - 5
    caught = _facts()
    assert caught["derived"] == "full", "the backstop must re-derive after its interval"
    assert caught["indexed_profiles"] == 2, "the report must be correct after the backstop"


def test_a_cold_process_derives(monkeypatch):
    _reset_store(monkeypatch)
    _approved("FACTS5", "9100000105")
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))

    EOPS.reset_status_facts()
    assert _facts()["derived"] == "full", "a reset cache must derive, never serve nothing"


def test_the_report_from_a_cached_pair_equals_a_full_derivation(monkeypatch):
    _reset_store(monkeypatch)
    for i in range(3):
        _approved(f"FACTS6{i}", f"910000020{i}")
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))

    cached = _facts()
    assert cached["derived"] == "full"

    from_cache = EOPS.build_public_status_report(
        sql_parity_ok=cached["sql_parity_ok"], indexed_profiles=cached["indexed_profiles"]
    )
    assert _facts()["derived"] == "cached"

    parity = IDENTITY_REPO.reconcile(main.DB_USERS, token_version_fn=main.token_version)
    full = EOPS.build_public_status_report(
        sql_parity_ok=bool(parity.get("parity_ok")),
        indexed_profiles=ESQL.count_search_projection(),
    )

    from_cache.pop("checked_at")
    full.pop("checked_at")
    assert from_cache == full, "a cached pair must produce the same report as a full derivation"


def _report() -> dict:
    """What the refresher stores: the facts, then the report built from them."""
    facts = _facts()
    return EOPS.build_public_status_report(
        sql_parity_ok=facts["sql_parity_ok"], indexed_profiles=facts["indexed_profiles"]
    )


def _add_member(tsap_id: str, phone: str) -> None:
    _approved(tsap_id, phone)
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ESQL.rebuild_search_projection(main.DB_USERS, lambda _v: (None, None))


def test_a_changed_store_fact_reaches_the_report(monkeypatch):
    """The assertion the cache has to survive: the fact moves, the report shows it."""
    _reset_store(monkeypatch)
    _add_member("FACT7", "9100000301")
    assert "(1 indexed public profiles)" in _report()["components"]["search_v2_projection"]

    # A member write: bump first, the way every write path does, then write.
    EOPS.note_store_mutation()
    _add_member("FACT8", "9100000302")

    assert "(2 indexed public profiles)" in _report()["components"]["search_v2_projection"], (
        "a write must reach the report on the next refresh"
    )


def test_a_frozen_cache_makes_the_same_assertion_go_stale(monkeypatch):
    """The inverse, so the test above can be seen to watch the cache rather than agree.

    Same store change, same assertion, but the generation is never bumped and the backstop
    is long: the report must still show the old figure. If this passes as fresh, the test
    above proves nothing - it would pass with or without a cache.
    """
    _reset_store(monkeypatch, backstop_seconds=3600)
    _add_member("FACT9", "9100000401")
    assert "(1 indexed public profiles)" in _report()["components"]["search_v2_projection"]

    # The write happens; nothing tells the facts cache about it.
    _add_member("FACT10", "9100000402")

    assert "(1 indexed public profiles)" in _report()["components"]["search_v2_projection"], (
        "with no bump and no backstop the cached pair must still be served - this is what "
        "the cache does, and the test above is only meaningful if this is true"
    )


def test_a_token_revocation_reaches_the_report_without_the_backstop(monkeypatch):
    """A revocation moves the checksum reconcile compares, so it must invalidate the pair.

    The backstop is an hour here: if the callback is what does it, the page says reconciling
    on the very next build. The test below is the inverse, so this one is known to be
    watching the callback rather than the clock.
    """
    import hardening

    _reset_store(monkeypatch, backstop_seconds=3600)
    _add_member("FACT12", "9100000601")
    assert _report()["components"]["transactional_sql_plane"] == "operational"
    assert _facts()["derived"] == "cached"

    hardening.revoke_all_tokens("FACT12")

    facts = _facts()
    assert facts["derived"] == "full", "the revocation must have invalidated the pair"
    report = EOPS.build_public_status_report(
        sql_parity_ok=facts["sql_parity_ok"], indexed_profiles=facts["indexed_profiles"]
    )
    assert report["components"]["transactional_sql_plane"] == "reconciling", (
        "the parity check now disagrees with the stored row, and the report must say so "
        "on the next build rather than an hour later"
    )

    # And it heals: the sync writes the new version, the next build is operational again.
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    EOPS.note_store_mutation()
    assert _report()["components"]["transactional_sql_plane"] == "operational"


def test_without_the_callback_a_revocation_waits_for_the_backstop(monkeypatch):
    """The inverse: remove the observer and the same revocation is invisible until the clock.

    Without this, the test above would pass on the backstop alone and prove nothing about
    the callback being wired.
    """
    import hardening

    _reset_store(monkeypatch, backstop_seconds=3600)
    _add_member("FACT13", "9100000701")
    assert _report()["components"]["transactional_sql_plane"] == "operational"

    monkeypatch.setattr(hardening, "_TOKEN_VERSION_OBSERVER", None)
    hardening.revoke_all_tokens("FACT13")

    assert _report()["components"]["transactional_sql_plane"] == "operational", (
        "with no observer and no backstop the cached pair is served - which is what makes "
        "the test above a test of the callback"
    )
    assert _facts()["derived"] == "cached"


def test_a_fact_with_no_cache_reaches_the_report_at_once(monkeypatch):
    """Not every fact is cached. The kill switch has an invalidation (its own writer), so it
    is re-read on every build and must appear on the very next refresh with no bump."""
    _reset_store(monkeypatch, backstop_seconds=3600)
    _add_member("FACT11", "9100000501")
    assert _report()["components"]["ai_assist_triage"] == "advisory_human_only"
    assert _facts()["derived"] == "cached", "the store pair is warm and must stay warm"

    EOPS.set_ai_kill_switch(False, actor="test", reason="prove the fact is not cached")

    report = _report()
    assert report["components"]["ai_assist_triage"] == "disabled_by_kill_switch", (
        "a fact with no cache must reach the report without waiting for a bump"
    )
    assert _facts()["derived"] == "cached", (
        "and the store pair must not have been re-derived to produce it"
    )

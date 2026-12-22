"""
The schema scripts must run once per process, not once per request.

ensure_enterprise_schema() executes the whole migration v2 script
(`conn.executescript(open(_MIGRATION_V2_FILE).read())`) and identity_repo.ensure_schema()
executes its own; ensure_enterprise_schema calls both. Measured by the capacity lane: 10ms
combined per call, at one profile or at a thousand, because it is DDL parsing rather than
member work. A search paid it on every request, and after the rebuild was removed from the
search route it was the floor the endpoint could not go below.

Both now memoize per database path. The failure directions are not symmetric: a skipped
migration that was needed shows up as a missing table, which is loud and immediate; a
migration re-run when it was not needed is 10ms of quiet work per request. So the flag is
only set after the script AND the version row both succeed, and anything uncertain - a
different database path, a reset, a failure - runs the migration again.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("schema-once-per-process")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"

import enterprise_sql as ESQL  # noqa: E402
import identity_repo as IDENTITY_REPO  # noqa: E402


class _ScriptCounter:
    """A connection proxy that counts executescript calls without hiding the connection."""

    def __init__(self, conn, counter):
        self._conn = conn
        self._counter = counter

    def executescript(self, sql):
        self._counter.append(sql[:40])
        return self._conn.executescript(sql)

    def __getattr__(self, name):
        return getattr(self._conn, name)


def _count_scripts(monkeypatch, module):
    seen = []
    real = module._connect

    def _connect():
        return _ScriptCounter(real(), seen)

    monkeypatch.setattr(module, "_connect", _connect)
    return seen


def test_identity_schema_runs_once(monkeypatch):
    IDENTITY_REPO.reset_schema_cache()
    seen = _count_scripts(monkeypatch, IDENTITY_REPO)

    IDENTITY_REPO.ensure_schema()
    after_first = len(seen)
    assert after_first >= 1, "the first call must run the migration"

    for _ in range(5):
        IDENTITY_REPO.ensure_schema()
    assert len(seen) == after_first, "a second call re-ran the DDL; it must be memoized"


def test_identity_schema_runs_again_after_a_reset(monkeypatch):
    IDENTITY_REPO.reset_schema_cache()
    seen = _count_scripts(monkeypatch, IDENTITY_REPO)
    IDENTITY_REPO.ensure_schema()
    after_first = len(seen)

    IDENTITY_REPO.reset_schema_cache()
    IDENTITY_REPO.ensure_schema()
    assert len(seen) > after_first, "a reset must make the next call run the migration again"


def test_enterprise_schema_runs_once(monkeypatch):
    ESQL.reset_schema_cache()
    IDENTITY_REPO.reset_schema_cache()
    seen = _count_scripts(monkeypatch, IDENTITY_REPO)

    ESQL.ensure_enterprise_schema()
    after_first = len(seen)
    assert after_first >= 2, "the first call runs both the identity and the enterprise scripts"

    for _ in range(5):
        ESQL.ensure_enterprise_schema()
    assert len(seen) == after_first, "a repeat call re-ran the DDL; it must be memoized"


def test_a_failed_first_run_is_not_remembered(monkeypatch):
    """Uncertainty runs the migration: a failure must leave the cache unset."""
    ESQL.reset_schema_cache()
    real = ESQL.IDENTITY_REPO._connect

    class _Boom:
        def __init__(self, conn):
            self._conn = conn

        def executescript(self, sql):
            raise RuntimeError("synthetic DDL failure")

        def __getattr__(self, name):
            return getattr(self._conn, name)

    monkeypatch.setattr(ESQL.IDENTITY_REPO, "_connect", lambda: _Boom(real()))
    try:
        ESQL.ensure_enterprise_schema()
    except Exception:
        pass
    else:
        raise AssertionError("the synthetic failure did not propagate")

    monkeypatch.setattr(ESQL.IDENTITY_REPO, "_connect", real)
    assert ESQL._SCHEMA_READY_PATH is None, (
        "a failed run must not be remembered - the next call has to run the migration again"
    )
    ESQL.ensure_enterprise_schema()
    assert ESQL._SCHEMA_READY_PATH, "after a successful run the path must be remembered"

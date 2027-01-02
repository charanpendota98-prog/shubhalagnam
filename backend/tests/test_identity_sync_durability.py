"""A batched identity sync is all-or-nothing across a process death.

The batching puts every member of one pass inside a single BEGIN IMMEDIATE transaction,
with a SAVEPOINT per member. That is what makes a one-member edit cost one transaction
instead of a thousand, and it is also the shape that can lose a member edit if the
process dies mid-write. The risk is not a slow commit; it is a half-applied batch.

So the writer here is killed with SIGKILL in the middle of the batch, after some member
rows are written and before COMMIT. A separate process then opens the store and counts.
The store must be wholly before or wholly after - a partial batch fails.

SIGKILL, not an exception: an exception unwinds and the code rolls itself back, which
proves nothing about a process that stops existing. The kill is hooked on the write
itself (the INSERT into identity_members), not on a function name, so the same kill
lands mid-batch in both the per-member and the batched implementation.
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import pytest  # noqa: E402

import identity_repo  # noqa: E402

CHILD = textwrap.dedent(
    """
    import json, os, signal, sys
    sys.path.insert(0, os.environ["IDENTITY_BACKEND"])

    import identity_repo

    kill_after = int(os.environ["KILL_AFTER_INSERTS"])
    counter = {"n": 0}
    real_connect = identity_repo._connect

    class KillingConnection:
        \"\"\"Kill the process on the Nth member insert, before the batch can commit.\"\"\"

        def __init__(self, conn):
            self._conn = conn

        def execute(self, sql, *args, **kwargs):
            cursor = self._conn.execute(sql, *args, **kwargs)
            if "INSERT INTO identity_members" in sql:
                counter["n"] += 1
                if kill_after and counter["n"] >= kill_after:
                    os.kill(os.getpid(), signal.SIGKILL)
            return cursor

        def __getattr__(self, name):
            return getattr(self._conn, name)

    identity_repo._connect = lambda: KillingConnection(real_connect())
    members = json.load(open(os.environ["MEMBERS_FILE"], encoding="utf-8"))
    result = identity_repo.sync_from_users(members)
    print(json.dumps({"synced": result.get("synced"), "inserts": counter["n"]}))
    """
)


def _member(i: int) -> dict:
    return {
        "tsap_id": f"MV{i:06d}",
        "phone": f"9{i:09d}"[:10],
        "email": f"member{i}@example.test",
        "full_name": f"Member Number {i}",
        "gender": "Female",
        "status": "approved",
        "account_status": "active",
        "password_hash": "x" * 32,
        "created_at": "2025-01-01T00:00:00",
    }


def _run_child(db_path: str, members: list, kill_after: int) -> subprocess.CompletedProcess:
    import json
    import tempfile

    handle, members_file = tempfile.mkstemp(suffix=".json")
    with os.fdopen(handle, "w", encoding="utf-8") as fh:
        json.dump(members, fh)
    env = dict(os.environ)
    env.update(
        MANA_VIVAHA_IDENTITY_DB=db_path,
        IDENTITY_BACKEND=BACKEND,
        MEMBERS_FILE=members_file,
        KILL_AFTER_INSERTS=str(kill_after),
    )
    try:
        return subprocess.run(
            [sys.executable, "-c", CHILD],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
    finally:
        os.remove(members_file)


def _seed(db_path: str, members: list) -> None:
    os.environ["MANA_VIVAHA_IDENTITY_DB"] = db_path
    identity_repo.reset_schema_cache()
    identity_repo.ensure_schema()
    identity_repo.sync_from_users(members)


def _count(db_path: str, table: str) -> int:
    conn = sqlite3.connect(db_path)
    try:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    finally:
        conn.close()


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = str(tmp_path / "identity.sqlite3")
    monkeypatch.setenv("MANA_VIVAHA_IDENTITY_DB", path)
    identity_repo.reset_schema_cache()
    return path


def test_a_kill_mid_batch_leaves_the_store_wholly_before(db_path):
    """The batch dies after 20 of 50 member writes: none of those 20 may survive."""
    _seed(db_path, [_member(i) for i in range(5)])
    assert _count(db_path, "identity_members") == 5

    result = _run_child(db_path, [_member(i) for i in range(5, 55)], kill_after=20)

    assert result.returncode == -9, (result.returncode, result.stdout, result.stderr)

    # Wholly before: the five that were already there, and not one row of the batch.
    assert _count(db_path, "identity_members") == 5
    assert _count(db_path, "identity_credentials") == 5


def test_a_completed_batch_leaves_every_member(db_path):
    """The same batch, allowed to finish: wholly after."""
    _seed(db_path, [_member(i) for i in range(5)])

    result = _run_child(db_path, [_member(i) for i in range(5, 55)], kill_after=0)

    assert result.returncode == 0, (result.stdout, result.stderr)
    assert _count(db_path, "identity_members") == 55
    assert _count(db_path, "identity_credentials") == 55


def test_the_store_is_intact_and_completes_after_a_kill(db_path):
    """A kill must not leave a store that cannot be reopened or finished."""
    _seed(db_path, [_member(i) for i in range(5)])
    killed = _run_child(db_path, [_member(i) for i in range(5, 55)], kill_after=20)
    assert killed.returncode == -9

    conn = sqlite3.connect(db_path)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()

    identity_repo.reset_schema_cache()
    identity_repo.sync_from_users([_member(i) for i in range(55)])
    assert _count(db_path, "identity_members") == 55
    assert _count(db_path, "identity_credentials") == 55

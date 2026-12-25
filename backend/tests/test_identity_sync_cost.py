"""A member mutation must not cost more as the store grows.

sync_from_users is called with the whole member list on the registration path and on
every money mutation (_persist_core_state). It used to open a connection, a transaction
and two writes PER MEMBER: at 1,000 members a single member's edit issued 5,000
statements and took about a second, and a payment - which changes no member at all -
paid the same price.

Two things this file holds:

1. The statement count does not scale with the store. Measured at 21 members and at
   1,000, a sync in which one member changed must issue the same number of statements.
   The count is the load-bearing number, not the wall clock: a wall clock on a test disk
   measures the disk.
2. One bad member does not take the batch down. A malformed row is skipped, counted and
   reported, and every other member in the same sync is still written. On the
   registration path the alternative is a member who cannot register because somebody
   else's row is bad.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import pytest  # noqa: E402

import identity_repo  # noqa: E402


def _member(i: int, *, phone: str | None = None) -> dict:
    return {
        "tsap_id": f"MV{i:06d}",
        "phone": phone if phone is not None else f"9{i:09d}"[:10],
        "email": f"member{i}@example.test",
        "full_name": f"Member Number {i}",
        "gender": "female" if i % 2 else "male",
        "status": "active",
        "account_status": "active",
        "created_at": "2026-01-01T00:00:00Z",
        "password_hash": f"$2b$12$hash{i}",
    }


@pytest.fixture()
def counting(monkeypatch):
    """Count every statement the module issues, on every connection it opens."""
    counter = {"n": 0}
    original = identity_repo._connect

    def connect():
        conn = original()
        conn.set_trace_callback(lambda _sql: counter.__setitem__("n", counter["n"] + 1))
        return conn

    monkeypatch.setattr(identity_repo, "_connect", connect)
    return counter


def _seed(n: int) -> list:
    users = [_member(i) for i in range(1, n + 1)]
    identity_repo.sync_from_users(users)
    return users


def _statements_for_one_edit(users: list, counter: dict) -> int:
    users[0]["full_name"] = users[0]["full_name"] + " Edited"
    counter["n"] = 0
    identity_repo.sync_from_users(users)
    return counter["n"]


def test_one_edit_costs_the_same_at_1000_members_as_at_21(tmp_path, monkeypatch, counting):
    small_dir = tmp_path / "small"
    large_dir = tmp_path / "large"
    small_dir.mkdir()
    large_dir.mkdir()

    monkeypatch.setenv("MANA_VIVAHA_IDENTITY_DB", str(small_dir / "identity.sqlite3"))
    monkeypatch.setattr(identity_repo, "_SCHEMA_READY_PATH", None)
    small_users = _seed(21)
    small_count = _statements_for_one_edit(small_users, counting)

    monkeypatch.setenv("MANA_VIVAHA_IDENTITY_DB", str(large_dir / "identity.sqlite3"))
    monkeypatch.setattr(identity_repo, "_SCHEMA_READY_PATH", None)
    large_users = _seed(1000)
    large_count = _statements_for_one_edit(large_users, counting)

    # One member changed in both stores, so the write work is identical and the
    # statement count must be identical too. It used to be 105 against 5,000.
    assert small_count == large_count, (
        f"a sync of {len(large_users)} members issued {large_count} statements where "
        f"a sync of {len(small_users)} issued {small_count}; the cost scales with the store"
    )
    assert large_count < 20, f"{large_count} statements for one member's edit is not batched"


def test_a_payment_that_changes_no_member_is_a_read(tmp_path, monkeypatch, counting):
    monkeypatch.setenv("MANA_VIVAHA_IDENTITY_DB", str(tmp_path / "identity.sqlite3"))
    monkeypatch.setattr(identity_repo, "_SCHEMA_READY_PATH", None)
    users = _seed(200)

    counting["n"] = 0
    result = identity_repo.sync_from_users(users)

    assert result["synced"] == 0
    assert result["unchanged"] == 200
    assert counting["n"] <= 2, f"an unchanged sync issued {counting['n']} statements"


def test_one_bad_member_is_skipped_and_the_rest_still_land(tmp_path, monkeypatch, counting):
    monkeypatch.setenv("MANA_VIVAHA_IDENTITY_DB", str(tmp_path / "identity.sqlite3"))
    monkeypatch.setattr(identity_repo, "_SCHEMA_READY_PATH", None)
    users = _seed(5)

    # A sixth member who collides with an existing phone number: normalized_phone is
    # UNIQUE, so this row cannot be written. It must not stop the others.
    good = _member(99, phone="9876500099")
    users.append(good)
    users.append(_member(100, phone=users[0]["phone"]))
    users.append(_member(101, phone="9876500101"))

    result = identity_repo.sync_from_users(users)

    assert result["conflict_count"] == 1, result
    assert result["conflicts"][0]["tsap_id"] == "MV000100"
    assert "duplicate_phone_conflict" in result["conflicts"][0]["reason"]
    assert result["synced"] == 2, result

    written = {
        row["tsap_id"]
        for row in identity_repo._connect().execute(
            "SELECT tsap_id FROM identity_members WHERE tsap_id IN ('MV000099','MV000100','MV000101')"
        ).fetchall()
    }
    assert written == {"MV000099", "MV000101"}, "the good members either side of the bad one must be written"

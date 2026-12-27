"""One place answers "is this row closed" and "what state is it", and both answers agree.

The serialiser exists because the same question was answered per route and the photo queue
grew a narrower copy. These tests pin the contract the routes rely on: the row always
carries the raw status and the derived state, and the list filter drops exactly the members
who have left while keeping the ones a queue still has to work.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("staff-member-serialiser")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  TSAP_AUTH_SECRET="isolated-serialiser-secret-" + "x" * 32)

import main as M  # noqa: E402


def _member(tsap_id: str, **fields) -> dict:
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id, "status": "pending"}
    record.update(fields)
    return record


def test_the_row_carries_the_word_and_the_state():
    deleted = _member("S1", status="deleted", account_closed=True, erasure_state="pending")
    assert M.staff_member_row(deleted) == {"status": "deleted", "member_state": "departed"}
    banned = _member("S2", status="banned")
    assert M.staff_member_row(banned) == {"status": "banned", "member_state": "banned"}
    pending = _member("S3", status="pending")
    assert M.staff_member_row(pending) == {"status": "pending", "member_state": "pending"}
    active = _member("S4", status="approved", is_approved=True)
    assert M.staff_member_row(active) == {"status": "approved", "member_state": "active"}
    married = _member("S5", status="married_fixed", is_approved=True)
    assert M.staff_member_row(married)["member_state"] == "active"


def test_a_record_with_no_status_still_answers():
    assert M.staff_member_row({"tsap_id": "S6"})["status"] == ""
    assert M.staff_member_row(None) == {"status": "", "member_state": "pending"}


def test_the_list_drops_who_has_left_and_keeps_the_work():
    users = [
        _member("S10", status="deleted", account_closed=True),
        _member("S11", status="inactive"),
        _member("S12", status="departed"),
        _member("S13", status="pending", account_closed=True, account_status="erasure_pending"),
        _member("S14", status="banned"),
        _member("S15", status="pending"),
        _member("S16", status="approved", is_approved=True),
        _member("S17", status="married_fixed", is_approved=True),
    ]
    kept = [u["tsap_id"] for u in M.staff_member_list(users)]
    print("kept:", kept)
    assert kept == ["S14", "S15", "S16", "S17"], (
        "a queue keeps banned, pending, active and married_fixed, and drops everyone who left")


def test_the_read_only_list_shows_every_record():
    users = [_member("S20", status="deleted"), _member("S21", status="approved", is_approved=True)]
    assert [u["tsap_id"] for u in M.staff_member_list(users, exclude_closed=False)] == ["S20", "S21"]

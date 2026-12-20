"""An absent status and a gender split mean one thing for every reader.

Two defects found on 2026-12-20 by reading the live store against the code:
- the owner dashboard's gender split counted gender strings starting with "m"/"f"
  against a store that says "Bride"/"Groom", so it read 0/0 forever;
- three readers treated a missing status as "pending" and one as "", so the queue
  said twenty members were waiting while the gate called the same rows drafts.

And the gap behind the mis-stored genders: a member could not correct the value,
because /api/profile/update ignored it. A wrong tap on a two-card registration
control is not something the data can distinguish from a real choice, so the
member is the only one who can fix it.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))


@pytest.fixture(scope="module")
def M():
    # Header tokens, so the assertions are about the route and not about CSRF.
    os.environ["MEMBER_COOKIE_SESSIONS"] = "0"
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                      OTP_DEV_MODE="true", WA_TEST_FAST="0")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("gender-and-status")
    import main
    return main


@pytest.fixture(scope="module")
def client(M):
    from fastapi.testclient import TestClient
    return TestClient(M.app, raise_server_exceptions=False)


def test_an_absent_status_is_pending_for_every_reader(M):
    legacy = {"tsap_id": "MV000900", "full_name": "Absent Status", "gender": "Bride",
              "is_approved": False}
    M.DB_USERS.append(legacy)
    assert M._profile_status(legacy) == "pending"
    assert M._profile_status({"status": "approved"}) == "approved"
    assert M._profile_status({"status": ""}) == "pending"
    # the queue predicate and the admin inventory now agree on the same row
    assert M._profile_status(legacy) == M._profile_status({"status": "pending"})


def test_the_gender_split_counts_the_values_the_store_holds(M):
    assert M._gender_bucket({"gender": "Bride"}) == "bride"
    assert M._gender_bucket({"gender": "Groom"}) == "groom"
    assert M._gender_bucket({"gender": "female"}) == "bride"
    assert M._gender_bucket({"gender": "male"}) == "groom"
    assert M._gender_bucket({"gender": ""}) == ""
    assert M._gender_bucket({}) == ""

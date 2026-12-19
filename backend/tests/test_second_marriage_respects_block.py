"""The second-marriage browser must respect a block, and stays teaser-only for strangers.

/second-marriage is a real product page, so a list of members in that category is
intended there. What was not intended is that the route ignored blocks: a member who
blocked you still appeared in it, by name. Anonymous callers have no block
relationship and must keep getting the teaser shape.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                  MEMBER_COOKIE_SESSIONS="1")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("second-marriage-block")
import main as M  # noqa: E402
import hardening as H  # noqa: E402
import safety  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def _member(tsap_id, phone, name, gender, approved=True, status="active", marital="divorced"):
    return {"tsap_id": tsap_id, "full_name": name, "phone": phone, "gender": gender, "age": 30,
            "is_approved": approved, "is_active": True, "status": status,
            "photo_status": "approved", "marital_status": marital,
            "caste": "Reddy", "district": "Hyderabad"}


@pytest.fixture()
def world():
    old_users, old_blocks = list(M.DB_USERS), list(M.DB_BLOCKS)
    M.DB_USERS[:] = [
        _member("BLK-VIEWER", "9300000001", "Viewer One", "Bride"),
        _member("BLK-BLOCKED", "9300000002", "Blocked Two", "Groom"),
        _member("BLK-PENDING", "9300000003", "Pending Three", "Groom", approved=False, status="pending"),
        _member("BLK-HIDDEN", "9300000004", "Hidden Four", "Groom", status="hidden"),
        _member("BLK-CLEAN", "9300000005", "Clean Five", "Groom"),
    ]
    M.DB_BLOCKS[:] = []
    M._reindex_users()
    safety.block_user("BLK-VIEWER", "BLK-BLOCKED", "test", M.DB_BLOCKS)
    try:
        yield TestClient(M.app)
    finally:
        M.DB_USERS[:] = old_users
        M.DB_BLOCKS[:] = old_blocks
        M._reindex_users()


def test_a_blocked_member_is_not_in_the_list(world):
    response = world.get("/api/second-marriage/profiles", headers={"X-Tsap-Token": H.sign_token("BLK-VIEWER")})
    assert response.status_code == 200, response.text
    ids = [row.get("tsap_id") for row in response.json()["profiles"]]
    assert "BLK-BLOCKED" not in ids, "a blocked member was listed: %s" % ids
    assert "BLK-CLEAN" in ids, "an unblocked member must still be listed: %s" % ids
    assert "BLK-PENDING" not in ids and "BLK-HIDDEN" not in ids, ids


def test_a_stranger_still_gets_teasers_only(world):
    response = world.get("/api/second-marriage/profiles")
    assert response.status_code == 200, response.text
    rows = response.json()["profiles"]
    assert rows, "the anonymous list should still return approved profiles"
    keys = set().union(*[set(row) for row in rows])
    assert "full_name" not in keys and "phone_masked" not in keys, sorted(keys)

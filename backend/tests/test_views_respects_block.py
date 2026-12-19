"""The who-viewed-me list must not name a member who blocked you.

A block is supposed to end the relationship. views_for built its list straight from
DB_VIEWS and never asked, so a member who blocked you still appeared, by name, in
your "who viewed me" list - which tells the blocked person the blocker is still
looking. safety.is_blocked is symmetric, so one check covers both directions.
"""
from __future__ import annotations

import datetime
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                  MEMBER_COOKIE_SESSIONS="1")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("views-block")
import main as M  # noqa: E402
import hardening as H  # noqa: E402
import safety  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

SOON = (datetime.datetime.utcnow() + datetime.timedelta(days=30)).isoformat()


def _member(tsap_id, phone, name, gender, approved=True, status="active"):
    return {"tsap_id": tsap_id, "full_name": name, "phone": phone, "gender": gender, "age": 30,
            "is_approved": approved, "is_active": True, "status": status,
            "photo_status": "approved", "marital_status": "never_married",
            "caste": "Reddy", "district": "Hyderabad"}


@pytest.fixture()
def world():
    old_users, old_blocks, old_views = list(M.DB_USERS), list(M.DB_BLOCKS), list(M.DB_VIEWS)
    M.DB_USERS[:] = [
        _member("BLK-VIEWER", "9300000001", "Viewer One", "Bride"),
        _member("BLK-BLOCKED", "9300000002", "Blocked Two", "Groom"),
        _member("BLK-CLEAN", "9300000005", "Clean Five", "Groom"),
    ]
    M.DB_BLOCKS[:] = []
    M._reindex_users()
    safety.block_user("BLK-VIEWER", "BLK-BLOCKED", "test", M.DB_BLOCKS)
    M.DB_VIEWS.extend([{"tsap_id": "BLK-VIEWER", "viewer_id": "BLK-BLOCKED", "at": SOON},
                       {"tsap_id": "BLK-VIEWER", "viewer_id": "BLK-CLEAN", "at": SOON}])
    next(u for u in M.DB_USERS if u["tsap_id"] == "BLK-VIEWER")["whoviewed_until"] = SOON
    try:
        yield TestClient(M.app)
    finally:
        M.DB_USERS[:] = old_users
        M.DB_BLOCKS[:] = old_blocks
        M.DB_VIEWS[:] = old_views
        M._reindex_users()


def test_a_blocker_is_not_named_in_the_who_viewed_me_list(world):
    response = world.get("/api/views/BLK-VIEWER", headers={"X-Tsap-Token": H.sign_token("BLK-VIEWER")})
    assert response.status_code == 200, response.text
    ids = [row.get("tsap_id") for row in response.json()["viewers"]]
    assert "BLK-BLOCKED" not in ids, "a member who blocked the viewer was named in their list: %s" % ids
    assert "BLK-CLEAN" in ids, "the list must still name viewers with no block: %s" % ids

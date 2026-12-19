"""The similar-profiles strip must not hand a blocked member back to the blocker.

A block is a safety control. /api/search/{tsap_id} already answers 404 to a blocked
member; /api/profiles/{tsap_id}/similar built its list from approved profiles of the
same gender and never asked, so a member who blocked someone still appeared in that
person's strip with name, age, district, caste and a masked phone.

Three states are pinned, because two of them were already right and only the block
was not: the blocked member is gone, a pending member and a hidden member stay out
(they always did, through _is_approved_profile), and an approved stranger still
appears so the route is not simply emptied. The anonymous branch is pinned too: it
has no block relationship to consult, so it must keep returning teaser rows.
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

isolate_test_stores("similar-profiles-block")
import main as M  # noqa: E402
import hardening as H  # noqa: E402
import safety  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def _member(tsap_id: str, phone: str, name: str, approved: bool = True, status: str = "active") -> dict:
    return {"tsap_id": tsap_id, "full_name": name, "phone": phone, "gender": "Bride", "age": 27,
            "is_approved": approved, "is_active": True, "status": status, "photo_status": "approved"}


@pytest.fixture()
def world():
    old_users = list(M.DB_USERS)
    old_blocks = list(M.DB_BLOCKS)
    M.DB_USERS[:] = [
        _member("SIM-TARGET", "9100000001", "Target One"),
        _member("SIM-VIEWER", "9100000002", "Viewer Two"),
        _member("SIM-BLOCKED", "9100000003", "Blocked Three"),
        _member("SIM-PENDING", "9100000004", "Pending Four", approved=False, status="pending"),
        _member("SIM-HIDDEN", "9100000005", "Hidden Five", status="hidden"),
        _member("SIM-CLEAN", "9100000006", "Clean Six"),
    ]
    M.DB_BLOCKS[:] = []
    M._reindex_users()
    safety.block_user("SIM-VIEWER", "SIM-BLOCKED", "test", M.DB_BLOCKS)
    try:
        yield TestClient(M.app)
    finally:
        M.DB_USERS[:] = old_users
        M.DB_BLOCKS[:] = old_blocks
        M._reindex_users()


def test_a_blocked_member_is_not_in_the_strip(world):
    client = world
    response = client.get("/api/profiles/SIM-TARGET/similar",
                          headers={"X-Tsap-Token": H.sign_token("SIM-VIEWER")})
    assert response.status_code == 200, response.text
    ids = [row.get("tsap_id") for row in response.json()["profiles"]]
    assert "SIM-BLOCKED" not in ids, "a blocked member came back in the blocker's own list: %s" % ids
    # Not emptied by the fix: an approved member the viewer has no block with is
    # still there, and the two members who are not approved public profiles are not.
    assert "SIM-CLEAN" in ids, ids
    assert "SIM-PENDING" not in ids, ids
    assert "SIM-HIDDEN" not in ids, ids


def test_the_anonymous_strip_is_unchanged(world):
    """No session, no block relationship: teaser rows, and the block hides nothing."""
    client = world
    response = client.get("/api/profiles/SIM-TARGET/similar")
    assert response.status_code == 200, response.text
    rows = response.json()["profiles"]
    assert rows, "the anonymous strip should still return approved profiles"
    keys = set().union(*[set(row) for row in rows])
    assert "full_name" not in keys, "the anonymous strip must not carry names: %s" % sorted(keys)
    assert "phone_masked" not in keys, "the anonymous strip must not carry phone fields: %s" % sorted(keys)
    assert len(rows) == 3, "three approved members besides the target: %d" % len(rows)

"""A blocked member must not stay in the shortlist.

saved_list skipped deactivated profiles and nothing else, so a member who blocked you
(or whom you blocked) stayed in your shortlist with name, caste, district and a
masked phone - the list a member reads when deciding who to contact. The block is
symmetric, so one check covers both directions.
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

isolate_test_stores("shortlist-block")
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
    old_users, old_blocks, old_saves = list(M.DB_USERS), list(M.DB_BLOCKS), list(M.DB_SAVES)
    M.DB_USERS[:] = [
        _member("BLK-VIEWER", "9300000001", "Viewer One", "Bride"),
        _member("BLK-BLOCKED", "9300000002", "Blocked Two", "Groom"),
        _member("BLK-CLEAN", "9300000005", "Clean Five", "Groom"),
    ]
    M.DB_BLOCKS[:] = []
    M._reindex_users()
    safety.block_user("BLK-VIEWER", "BLK-BLOCKED", "test", M.DB_BLOCKS)
    M.DB_SAVES.extend([
        {"tsap_id": "BLK-VIEWER", "saved_id": "BLK-BLOCKED", "at": SOON, "note": "", "note_at": ""},
        {"tsap_id": "BLK-VIEWER", "saved_id": "BLK-CLEAN", "at": SOON, "note": "", "note_at": ""},
    ])
    try:
        yield TestClient(M.app)
    finally:
        M.DB_USERS[:] = old_users
        M.DB_BLOCKS[:] = old_blocks
        M.DB_SAVES[:] = old_saves
        M._reindex_users()


def test_a_blocked_member_is_not_in_the_shortlist(world):
    response = world.get("/api/saved/BLK-VIEWER", headers={"X-Tsap-Token": H.sign_token("BLK-VIEWER")})
    assert response.status_code == 200, response.text
    ids = [row["profile"].get("tsap_id") for row in response.json()["saved"]]
    assert "BLK-BLOCKED" not in ids, "a blocked member stayed in the shortlist: %s" % ids
    assert "BLK-CLEAN" in ids, "an unblocked saved profile must still be there: %s" % ids

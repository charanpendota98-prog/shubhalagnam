"""The retention sweep must not remove a profile under an active legal or dispute hold.

The sweep removes profiles older than three years. A legal hold exists precisely to stop
records being destroyed while a dispute or investigation is open, and the self-service
delete path already refuses on one (main.py:6459 and 6646). The daily sweep did not
consult holds at all, so the one deletion a later fix cannot undo was available to a job
nobody is watching.

The test asserts both halves: the held profile survives, and a profile beside it that is
old enough and unheld is still swept - so it proves the filter works rather than that the
sweep stopped running.
"""
from __future__ import annotations

import os
import sys
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("retention-legal-hold")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"
os.environ["STATUS_REFRESH_SECONDS"] = "0"

import main  # noqa: E402
import enterprise_ops as EOPS  # noqa: E402
import identity_repo as IDENTITY_REPO  # noqa: E402


def _member(tsap_id: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id,
        "full_name": f"Member {tsap_id}",
        "phone": phone,
        "gender": "Female",
        "age": 30,
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "status": "approved",
        "is_approved": True,
        "account_status": "active",
        "photo_status": "approved",
        "photo_url": f"/photos/{tsap_id}.jpg",
        "credits": 0,
        "wallet": 0,
        "plan": "FREE",
        "created_at": "2020-01-01T00:00:00",
    }


def _ids() -> set:
    return {str(u.get("tsap_id")) for u in main.DB_USERS}


def test_a_held_profile_survives_the_sweep_and_an_unheld_one_does_not():
    main.DB_USERS[:] = [_member("HELD1", "9400000001"), _member("OLD1", "9400000002")]
    IDENTITY_REPO.ensure_schema()
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)

    ok, msg, hold = EOPS.place_legal_hold("HELD1", "court case pending on this profile", actor="test")
    assert ok, msg

    result = main._retention_cycle(years=3)

    assert "HELD1" in _ids(), (
        "a profile under an active legal hold must not be swept: it is the one deletion a "
        "later fix cannot undo"
    )
    assert "OLD1" not in _ids(), "the unheld profile of the same age must still be swept"
    assert result["deleted"] == 1, result
    reasons = {s.get("tsap_id"): s.get("reason") for s in result.get("skipped_active", [])}
    assert reasons.get("HELD1") == "legal_hold", (
        "the admin preview must say why an old profile survived, not leave it unexplained"
    )


def test_a_released_hold_stops_protecting():
    main.DB_USERS[:] = [_member("HELD2", "9400000003")]
    IDENTITY_REPO.ensure_schema()
    IDENTITY_REPO.sync_from_users(main.DB_USERS, token_version_fn=main.token_version)
    ok, msg, hold = EOPS.place_legal_hold("HELD2", "dispute under review", actor="test")
    assert ok, msg
    assert main._retention_cycle(years=3)["deleted"] == 0

    released, msg = EOPS.release_legal_hold(hold["hold_id"], actor="test")
    assert released, msg

    assert main._retention_cycle(years=3)["deleted"] == 1, (
        "once the hold is released the profile is sweepable again"
    )
    assert "HELD2" not in _ids()


@pytest.mark.parametrize("contents, reason", [
    (None, "legal_hold_store_missing"),
    ("directory", "legal_hold_store_unreadable"),
    ("{", "legal_hold_store_unreadable"),
    ('{"legal_holds": {}}', "legal_hold_store_malformed"),
    ('{"legal_holds": [{"status": "active"}]}', "legal_hold_store_malformed"),
])
def test_invalid_hold_store_blocks_all_sweep_writes(tmp_path, monkeypatch, contents, reason):
    state = tmp_path / "enterprise.json"
    monkeypatch.setenv("MANA_VIVAHA_ENTERPRISE_FILE", str(state))
    if contents == "directory":
        state.mkdir()
    elif contents is not None:
        state.write_text(contents, encoding="utf-8")
    monkeypatch.setattr(main.RETENTION, "BACKUP_DIR", str(tmp_path / "archives"))
    monkeypatch.setattr(main.RETENTION, "LOG_FILE", str(tmp_path / "retention.json"))
    monkeypatch.setattr(main.DBSTORE, "DB_FILE", str(tmp_path / "core.json"))
    member = _member("OLD3", "9400000004")
    main.DB_USERS[:] = [member]
    assert main._retention_save()
    original = (tmp_path / "core.json").read_bytes()

    assert main._retention_cycle(years=3) == {"success": False, "deleted": 0, "reason": reason}
    assert main.DB_USERS == [member]
    assert (tmp_path / "core.json").read_bytes() == original
    assert not (tmp_path / "archives").exists()
    assert not (tmp_path / "retention.json").exists()


def test_explicitly_empty_hold_store_allows_sweep(tmp_path, monkeypatch):
    state = tmp_path / "enterprise.json"
    state.write_text('{"legal_holds": []}', encoding="utf-8")
    monkeypatch.setenv("MANA_VIVAHA_ENTERPRISE_FILE", str(state))
    main.DB_USERS[:] = [_member("EMPTY1", "9400000005")]
    assert main._retention_cycle(years=3)["deleted"] == 1

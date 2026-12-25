"""A profile that ages out must leave the identity shadow, or the status page lies forever.

The retention sweep removes profiles older than three years from the JSON store and saves it.
Nothing removed them from identity_members - there was no DELETE anywhere in the repo - so the
first profile that aged out left the shadow with a row the store no longer had, reconcile
reported extra_in_sql, and the public status page read "Checking" (its word for reconciling)
permanently. A permanent alarm trains everyone to ignore the line that would matter.

This drives the real sweep, not a copy of it: main._retention_cycle with a store containing one
profile old enough to expire and one that is not, with the archive and the core save pointed at
temporary paths. Red on f1a84cf7: the sweep deletes the profile from the JSON store, leaves the
row, and parity is false with extra_in_sql=1 - which is the state the page would show forever.
"""
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import identity_repo as R  # noqa: E402
import main as M  # noqa: E402
import retention  # noqa: E402


def _profile(tsap_id, created_at, phone):
    return {
        "tsap_id": tsap_id,
        "phone": phone,
        "email": f"{tsap_id.lower()}@example.invalid",
        "full_name": f"Profile {tsap_id}",
        "gender": "Male",
        "status": "active",
        "account_status": "active",
        "created_at": created_at,
        "password_hash": "x" * 64,
    }


@pytest.fixture()
def sweep(monkeypatch, tmp_path):
    monkeypatch.setenv("MANA_VIVAHA_IDENTITY_DB", str(tmp_path / "identity.sqlite3"))
    monkeypatch.setattr(R, "_SCHEMA_READY_PATH", None, raising=False)
    monkeypatch.setattr(retention, "BACKUP_DIR", str(tmp_path / "backups"), raising=False)
    monkeypatch.setattr(retention, "LOG_FILE", str(tmp_path / "retention_log.json"), raising=False)
    monkeypatch.setattr(M, "_retention_save", lambda: True, raising=False)
    monkeypatch.setattr(M, "_reindex_users", lambda: None, raising=False)
    yield tmp_path
    monkeypatch.undo()


def test_a_profile_that_ages_out_leaves_the_identity_shadow(sweep):
    aged = _profile("AGED000001", "2020-01-01T00:00:00Z", "9000000001")
    kept = _profile("KEPT000002", "2026-11-11T17:12:53Z", "9000000002")
    users = [aged, kept]
    monkeypatch_users = users
    R.sync_from_users(monkeypatch_users)
    assert R.reconcile(monkeypatch_users)["parity_ok"] is True

    original = M.DB_USERS
    M.DB_USERS = monkeypatch_users
    try:
        result = M._retention_cycle(years=3)
    finally:
        remaining = list(M.DB_USERS)
        M.DB_USERS = original

    assert result["deleted"] == 1, result
    assert [u["tsap_id"] for u in remaining] == ["KEPT000002"], remaining

    report = R.reconcile(remaining)
    assert report["extra_in_sql_count"] == 0, (
        "the sweep removed the profile from the JSON store but left its identity row: "
        f"extra_in_sql={report['extra_in_sql_count']} ({report.get('extra_in_sql')}). "
        "The status page would read Checking forever."
    )
    assert report["parity_ok"] is True, report


def test_the_delete_also_removes_credentials_and_sessions(sweep):
    aged = _profile("AGED000003", "2020-01-01T00:00:00Z", "9000000003")
    R.sync_from_users([aged])
    conn = R._connect()
    try:
        conn.execute(
            "INSERT INTO member_sessions (session_id, tsap_id, created_at, last_seen_at, expires_at)"
            " VALUES (?, ?, ?, ?, ?)",
            ("sess-probe", "AGED000003", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z", "2027-01-01T00:00:00Z"),
        )
        conn.commit()
    finally:
        conn.close()

    out = R.delete_members(["AGED000003"])
    assert out["deleted"] == 1, out

    conn = R._connect()
    try:
        members = conn.execute("SELECT COUNT(*) AS n FROM identity_members WHERE tsap_id = ?", ("AGED000003",)).fetchone()["n"]
        creds = conn.execute("SELECT COUNT(*) AS n FROM identity_credentials WHERE tsap_id = ?", ("AGED000003",)).fetchone()["n"]
        sessions = conn.execute("SELECT COUNT(*) AS n FROM member_sessions WHERE tsap_id = ?", ("AGED000003",)).fetchone()["n"]
    finally:
        conn.close()
    assert (members, creds, sessions) == (0, 0, 0), (members, creds, sessions)

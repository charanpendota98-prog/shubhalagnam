"""pw_fails.json must never ride in a backup bundle.

The login throttle's store is "<10-digit phone>|<client ip>" -> {fails,
locked_until}. Bundling it puts members' phone numbers in clear inside every
backup, in exchange for preserving fifteen-minute lockout counters across a
disaster - a bad trade, and one that only looks acceptable until somebody reads
the file. state_files() excludes it by name; this test fails if the glob is ever
widened again.

Run: python3 -m pytest backend/test_backup39_state_exclusions.py -q
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backup39  # noqa: E402


def _state_dir(tmp_path):
    d = tmp_path / "state"
    d.mkdir()
    (d / "users_state.json").write_text(json.dumps({"users": 21}), encoding="utf-8")
    (d / "audit.jsonl").write_text('{"line": 1}\n', encoding="utf-8")
    (d / "halfwritten.json.tmp").write_text("{}", encoding="utf-8")
    (d / "pw_fails.json").write_text(
        json.dumps({"9876543210|203.0.113.9": {"fails": 3, "locked_until": None}}),
        encoding="utf-8")
    return d


def test_pw_fails_json_is_not_in_the_backup_set(tmp_path, monkeypatch):
    d = _state_dir(tmp_path)
    monkeypatch.setenv("MANA_VIVAHA_STATE_DIR", str(d))
    names = [os.path.basename(fp) for fp in backup39.state_files()]
    assert "pw_fails.json" not in names
    # the exclusion is the reason, not a missing file: the file is there and the
    # glob that state_files() uses would match it
    assert (d / "pw_fails.json").is_file()


def test_ordinary_stores_are_still_included(tmp_path, monkeypatch):
    d = _state_dir(tmp_path)
    monkeypatch.setenv("MANA_VIVAHA_STATE_DIR", str(d))
    names = [os.path.basename(fp) for fp in backup39.state_files()]
    assert "users_state.json" in names
    assert "audit.jsonl" in names
    assert "halfwritten.json.tmp" not in names


def test_the_phone_number_never_reaches_the_archive_bytes(tmp_path, monkeypatch):
    """The assertion that matters: not the list, the bytes."""
    d = _state_dir(tmp_path)
    monkeypatch.setenv("MANA_VIVAHA_STATE_DIR", str(d))
    marker = "9876543210"
    blob = b""
    for fp in backup39.state_files():
        with open(fp, "rb") as f:
            blob += f.read()
    assert marker.encode() not in blob

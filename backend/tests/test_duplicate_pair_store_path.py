"""Where the pair-dismissal file lives, and whether backups cover it.

The file must sit where backup39.state_files() copies wholesale and where restore
writes non-core files back to, or a restore silently loses every dismissal staff
made and the queue starts re-flagging pairs they already judged.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import duplicate_pairs  # noqa: E402


def _clear(monkeypatch):
    for key in ("TSAP_PAIR_DISMISSALS_FILE", "MANA_VIVAHA_STATE_DIR", "TSAP_DB_FILE"):
        monkeypatch.delenv(key, raising=False)


def test_the_state_directory_wins_because_the_backup_copies_it(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("MANA_VIVAHA_STATE_DIR", "/home/ubuntu/manavivaha-data")
    monkeypatch.setenv("TSAP_DB_FILE", "/srv/elsewhere/data_db.json")
    info = duplicate_pairs.describe()
    assert info["path"] == "/home/ubuntu/manavivaha-data/data_pair_dismissals.json"
    assert info["source"] == "MANA_VIVAHA_STATE_DIR"
    assert info["covered_by_backup"] is True


def test_without_a_state_dir_it_sits_beside_the_core_store(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("TSAP_DB_FILE", "/home/ubuntu/manavivaha-data/data_db.json")
    info = duplicate_pairs.describe()
    assert info["path"] == "/home/ubuntu/manavivaha-data/data_pair_dismissals.json"
    assert info["source"] == "beside TSAP_DB_FILE"
    assert info["covered_by_backup"] is False
    assert "backup writer will not copy it" in info["note"]


def test_an_explicit_override_wins(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("MANA_VIVAHA_STATE_DIR", "/home/ubuntu/manavivaha-data")
    monkeypatch.setenv("TSAP_PAIR_DISMISSALS_FILE", "/tmp/explicit.json")
    assert duplicate_pairs._store_path() == "/tmp/explicit.json"
    assert duplicate_pairs.describe()["source"] == "TSAP_PAIR_DISMISSALS_FILE"


def test_nothing_configured_falls_back_to_the_app_directory(monkeypatch):
    _clear(monkeypatch)
    info = duplicate_pairs.describe()
    assert info["path"].endswith("data_pair_dismissals.json")
    assert os.path.dirname(info["path"]) == str(HERE)
    assert info["covered_by_backup"] is False

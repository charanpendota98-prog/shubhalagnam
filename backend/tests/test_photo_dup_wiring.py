"""PHOTO_DUP_GATE wiring at the main.py level. Flag default OFF.
Disposable fixture only. main is imported inside a fixture after store isolation."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import photo_quality as Q  # noqa: E402

PORTRAIT = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()


@pytest.fixture(scope="module")
def M():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    os.environ.pop("PHOTO_DUP_GATE", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("photo-dup-wiring")
    import main
    return main


def _with_known(M, monkeypatch, owner="OTHER-1"):
    h = Q.phash(PORTRAIT)
    monkeypatch.setattr(M, "DB_USERS", [{"tsap_id": owner, "photo_checks": {"phash": format(h, "016x")}}])


def test_flag_off_records_phash_never_rejects(M, monkeypatch):
    monkeypatch.delenv("PHOTO_DUP_GATE", raising=False)
    _with_known(M, monkeypatch)
    checks = {}
    M._photo_dup_check(PORTRAIT, checks)
    assert checks["phash"] == format(Q.phash(PORTRAIT), "016x")


@pytest.mark.parametrize("val", ["", "0", "off", "yes-please", "shadow"])
def test_unrecognised_flag_values_are_off(M, monkeypatch, val):
    monkeypatch.setenv("PHOTO_DUP_GATE", val)
    _with_known(M, monkeypatch)
    M._photo_dup_check(PORTRAIT, {})


@pytest.mark.parametrize("val", ["1", "true", "on", "ON"])
def test_flag_on_rejects_reuse_on_another_profile(M, monkeypatch, val):
    monkeypatch.setenv("PHOTO_DUP_GATE", val)
    _with_known(M, monkeypatch)
    with pytest.raises(M.HTTPException) as ei:
        M._photo_dup_check(PORTRAIT, {})
    d = ei.value.detail
    assert ei.value.status_code == 422 and d["reason"] == "PHOTO_REUSED" and d["en"] and d["te"]


def test_flag_on_own_photo_is_not_a_duplicate(M, monkeypatch):
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    _with_known(M, monkeypatch, owner="ME-1")
    checks = {}
    M._photo_dup_check(PORTRAIT, checks, exclude_tid="ME-1")
    assert "phash" in checks


def test_flag_on_no_match_passes_and_bad_stored_hash_ignored(M, monkeypatch):
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    monkeypatch.setattr(M, "DB_USERS", [
        {"tsap_id": "A", "photo_checks": {"phash": "zz-not-hex"}},
        {"tsap_id": "B", "photo_checks": None},
        "not-a-dict",
        {"tsap_id": "C", "photo_checks": {"phash": format(~Q.phash(PORTRAIT) & (2**64 - 1), "016x")}},
    ])
    M._photo_dup_check(PORTRAIT, {})


def test_undecodable_bytes_do_not_500(M, monkeypatch):
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    checks = {}
    M._photo_dup_check(b"not an image", checks)
    assert "phash" not in checks

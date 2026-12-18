"""Production configuration consistency: one answer to "is this production".

Two things are checked here. First, that a production box refuses the public
surface defaults that fail open (credentialed CORS from a localhost origin) and
merely warns about the ones that fail closed (passkeys bound to localhost).
Second, that a process cannot derive its credentials under one answer to "is this
production" and run its validation under another.

A production boot cannot be exercised end to end in a test process: main is
imported once, with the test environment, and the consistency check below exists
precisely because that import-time answer is frozen. So the production-path checks
are tested where they live, as functions, and the lifespan is tested for the
mismatch it refuses.
"""
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


import main as M  # noqa: E402
import production_gates as PG  # noqa: E402

LIVE_ONLY = ["https://manavivaha.in", "https://www.manavivaha.in"]


def test_a_production_box_refuses_credentialed_cors_from_localhost():
    """allow_credentials is true on this app, so a localhost origin is a member's
    own page talking to the live site with that member's cookies."""
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        PG.validate_public_surface({"APP_ENV": "production"},
                                   LIVE_ONLY + ["http://localhost:3000"])


def test_a_production_box_with_only_live_origins_passes():
    assert PG.validate_public_surface({"APP_ENV": "production"}, LIVE_ONLY) == []


def test_loopback_addresses_count_as_local():
    for origin in ("http://127.0.0.1:8000", "http://[::1]:3000", "http://0.0.0.0:8000"):
        with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
            PG.validate_public_surface({"APP_ENV": "production"}, [origin])


def test_a_non_production_box_may_keep_local_origins():
    """The dev harness and every local preview depends on this."""
    assert PG.validate_public_surface({"APP_ENV": "test"},
                                      ["http://localhost:3000", "http://127.0.0.1:8000"]) == []


def test_passkeys_on_localhost_warn_and_do_not_stop_the_boot():
    """Fails closed: no member can use passkeys on that box, and nothing is open."""
    warnings = PG.validate_public_surface({"APP_ENV": "production"}, LIVE_ONLY,
                                          passkey_rp_id="localhost",
                                          passkey_origins=["http://localhost"])
    assert len(warnings) == 1
    assert "passkeys" in warnings[0]


def test_a_production_box_with_live_passkeys_is_quiet():
    assert PG.validate_public_surface({"APP_ENV": "production"}, LIVE_ONLY,
                                      passkey_rp_id="manavivaha.in",
                                      passkey_origins=["https://manavivaha.in"]) == []


def test_the_lifespan_refuses_a_process_whose_two_answers_disagree(monkeypatch):
    """main was imported as a test process. Booting it as production would mean
    hardening derived credentials as non-production while validation ran as
    production - the exact split the check refuses."""
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError, match="APP_ENV changed between import and startup"):
        with TestClient(M.app):
            pass


def test_the_lifespan_still_boots_when_both_answers_agree(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    with TestClient(M.app):
        assert True


def test_a_production_store_inside_the_code_directory_is_refused():
    """The fallback that made this morning's incident a persistence surface: with
    its environment missing, a store wrote next to the module, so the process's
    write target was the directory it executes from."""
    with pytest.raises(RuntimeError, match="code directory"):
        PG.assert_paths_outside_code(
            [("core profiles/payments database", str(BACKEND / "data_db.json"), False)],
            code_dir=str(BACKEND), environment="production")


def test_a_production_store_on_the_durable_volume_passes():
    PG.assert_paths_outside_code(
        [("core profiles/payments database", "/var/tmp/mv-prod/data_db.json", False)],
        code_dir=str(BACKEND), environment="production")


def test_development_may_keep_its_local_fallback():
    """A laptop has no durable volume, and the dev harness depends on the fallback."""
    PG.assert_paths_outside_code(
        [("core profiles/payments database", str(BACKEND / "data_db.json"), False)],
        code_dir=str(BACKEND), environment="non-production")

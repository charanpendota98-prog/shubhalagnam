"""A box that has not said what it is must not serve members.

The boot gate used to be `if _is_production_environment(): validate everything`.
That is a check that cannot stop the thing it exists to stop: a box with APP_ENV
missing is not "production", so it skipped storage validation, the operator-config
gate and the secret-length gate, came up as a non-production instance, and looked
healthy. Absence meant "not production" instead of "unknown, refuse to guess".

These tests fix the shape of the answer: unset is an error, an explicit
non-production value is allowed, an unrecognised value is an error.
"""
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from test_storage import isolate_test_stores

isolate_test_stores("boot-environment-gate")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  MEMBER_COOKIE_SESSIONS="true", OTP_DEV_MODE="true",
                  TSAP_AUTH_SECRET="boot-gate-secret-" + "z" * 40)

import main as M  # noqa: E402
import production_gates as PG  # noqa: E402


def _boot(monkeypatch, app_env):
    """Run the real startup path with one APP_ENV value."""
    if app_env is None:
        monkeypatch.delenv("APP_ENV", raising=False)
    else:
        monkeypatch.setenv("APP_ENV", app_env)
    with TestClient(M.app):
        return "booted"


def test_the_app_refuses_to_boot_when_app_env_is_unset(monkeypatch):
    """The demonstration case: today this boots clean, which is the hole."""
    with pytest.raises(RuntimeError, match="APP_ENV"):
        _boot(monkeypatch, None)


def test_the_app_refuses_to_boot_when_app_env_is_empty(monkeypatch):
    with pytest.raises(RuntimeError, match="APP_ENV"):
        _boot(monkeypatch, "   ")


def test_an_unrecognised_app_env_is_refused_rather_than_downgraded(monkeypatch):
    """A typo is a typo. `producton` must not mean "not production"."""
    with pytest.raises(RuntimeError, match="APP_ENV"):
        _boot(monkeypatch, "producton")


def test_a_declared_non_production_box_boots(monkeypatch):
    for value in ("test", "development", "ci"):
        assert _boot(monkeypatch, value) == "booted", value


def test_classify_environment_names_every_branch():
    assert PG.classify_environment({"APP_ENV": "production"}) == "production"
    assert PG.classify_environment({"APP_ENV": "prod"}) == "production"
    assert PG.classify_environment({"APP_ENV": "live"}) == "production"
    assert PG.classify_environment({"APP_ENV": "test"}) == "non-production"
    assert PG.classify_environment({"APP_ENV": "development"}) == "non-production"
    assert PG.classify_environment({"APP_ENV": "ci"}) == "non-production"
    for value in (None, "", "  ", "staging", "producton", "PRODUCTION "):
        env = {} if value is None else {"APP_ENV": value}
        if value == "PRODUCTION ":
            assert PG.classify_environment(env) == "production"   # case and space are not a typo
            continue
        with pytest.raises(RuntimeError, match="APP_ENV"):
            PG.classify_environment(env)

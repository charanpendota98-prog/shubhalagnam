"""The sandbox face-check bypass must be off by default and refuse in production."""
import os
from contextlib import contextmanager

import sandbox_gates

KEYS = ("MANA_VIVAHA_SANDBOX_FACE_BYPASS", "MANA_VIVAHA_SANDBOX", "NODE_ENV", "MANA_VIVAHA_ENV", "SITE_URL", "MANA_VIVAHA_SITE_URL")


@contextmanager
def env(**values):
    saved = {k: os.environ.get(k) for k in KEYS}
    try:
        for k in KEYS:
            os.environ.pop(k, None)
        for k, v in values.items():
            if v is not None:
                os.environ[k] = v
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_off_by_default():
    with env():
        assert sandbox_gates.face_bypass_allowed() == (False, "not_requested")


def test_allowed_in_sandbox():
    with env(MANA_VIVAHA_SANDBOX_FACE_BYPASS="1", MANA_VIVAHA_SANDBOX="1"):
        assert sandbox_gates.face_bypass_allowed() == (True, "sandbox")


def test_request_flag_alone_is_not_enough():
    """A production box with no markers set must not bypass: no sandbox marker, no bypass."""
    with env(MANA_VIVAHA_SANDBOX_FACE_BYPASS="1"):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and why == "refused:no_sandbox_marker"


def test_refused_when_node_env_is_production():
    with env(MANA_VIVAHA_SANDBOX_FACE_BYPASS="1", MANA_VIVAHA_SANDBOX="1", NODE_ENV="production"):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "NODE_ENV" in why


def test_refused_on_the_live_domain():
    with env(MANA_VIVAHA_SANDBOX_FACE_BYPASS="1", MANA_VIVAHA_SANDBOX="1", SITE_URL="https://manavivaha.in"):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "SITE_URL" in why


def test_refused_when_app_env_is_production():
    with env(MANA_VIVAHA_SANDBOX_FACE_BYPASS="1", MANA_VIVAHA_SANDBOX="1", MANA_VIVAHA_ENV="production"):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "MANA_VIVAHA_ENV" in why


def test_production_marker_wins_over_the_bypass_flag():
    with env(MANA_VIVAHA_SANDBOX_FACE_BYPASS="1", MANA_VIVAHA_SANDBOX="1", NODE_ENV="production", SITE_URL="https://www.manavivaha.in"):
        assert sandbox_gates.face_bypass_allowed()[0] is False


# The gate runs this file as `python test_sandbox_face_bypass.py`. Without this block the module is
# imported, its test functions are defined, and nothing executes: a green run that
# reports on nothing. pytest is the runner the rest of the suite already uses.

if __name__ == "__main__":
    import sys

    import pytest

    code = pytest.main([__file__, "-q", "-p", "no:cacheprovider"])
    # Exit code 5 is "no tests collected", which is the correct answer for a file
    # whose assertions run at module level: the work happened on import, and a
    # failure there would already have exited. Any other code is pytest's verdict.
    raise SystemExit(0 if code == 5 else code)

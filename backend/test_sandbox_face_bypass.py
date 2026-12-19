"""The sandbox face-check bypass must be off by default and refuse in production."""
import os
from contextlib import contextmanager

import sandbox_gates

KEYS = ("MANA_VIVAHA_SANDBOX_FACE_BYPASS", "MANA_VIVAHA_SANDBOX", "NODE_ENV", "MANA_VIVAHA_ENV",
        "APP_ENV", "SITE_URL", "MANA_VIVAHA_SITE_URL", "NEXT_PUBLIC_SITE_URL", "APP_URL", "CORS_ORIGINS")

SANDBOX = {"MANA_VIVAHA_SANDBOX_FACE_BYPASS": "1", "MANA_VIVAHA_SANDBOX": "1"}

# The live backend's environment, read from /proc/<pid>/environ on 2026-12-20:
# APP_ENV=production and CORS_ORIGINS naming both live hosts, with none of
# NODE_ENV, MANA_VIVAHA_ENV, SITE_URL, MANA_VIVAHA_SITE_URL,
# NEXT_PUBLIC_SITE_URL or APP_URL set. This exact shape must refuse the bypass.
LIVE_BACKEND = {"APP_ENV": "production",
                "CORS_ORIGINS": "https://manavivaha.in,https://www.manavivaha.in"}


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
    with env(**SANDBOX):
        assert sandbox_gates.face_bypass_allowed() == (True, "sandbox")


def test_allowed_in_sandbox_that_sets_app_env_test():
    """A local run that marks itself APP_ENV=test is still a sandbox."""
    with env(APP_ENV="test", **SANDBOX):
        assert sandbox_gates.face_bypass_allowed() == (True, "sandbox")


def test_request_flag_alone_is_not_enough():
    """A production box with no markers set must not bypass: no sandbox marker, no bypass."""
    with env(MANA_VIVAHA_SANDBOX_FACE_BYPASS="1"):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and why == "refused:no_sandbox_marker"


def test_refused_when_node_env_is_production():
    with env(NODE_ENV="production", **SANDBOX):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "NODE_ENV" in why


def test_refused_when_mana_vivaha_env_is_production():
    with env(MANA_VIVAHA_ENV="production", **SANDBOX):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "MANA_VIVAHA_ENV" in why


def test_refused_when_app_env_is_production():
    """APP_ENV is the marker the live backend actually carries."""
    with env(APP_ENV="production", **SANDBOX):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "APP_ENV" in why


def test_refused_when_app_env_is_live():
    """production_gates, hardening, paypro and auth_policy all treat live as production."""
    with env(APP_ENV="live", **SANDBOX):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "APP_ENV" in why


def test_refused_on_the_live_domain():
    with env(SITE_URL="https://manavivaha.in", **SANDBOX):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "SITE_URL" in why


def test_refused_for_every_live_host_variable():
    for key in ("SITE_URL", "MANA_VIVAHA_SITE_URL", "NEXT_PUBLIC_SITE_URL", "APP_URL"):
        for host in ("manavivaha.in", "www.manavivaha.in"):
            with env(**{key: "https://" + host, **SANDBOX}):
                allowed, why = sandbox_gates.face_bypass_allowed()
                assert allowed is False and key in why, (key, host, allowed, why)


def test_refused_when_cors_origins_names_a_live_host():
    for origins in ("https://manavivaha.in,https://www.manavivaha.in",
                    "https://example.test,https://manavivaha.in"):
        with env(CORS_ORIGINS=origins, **SANDBOX):
            allowed, why = sandbox_gates.face_bypass_allowed()
            assert allowed is False and "CORS_ORIGINS" in why, (origins, allowed, why)


def test_refused_on_the_live_backend_environment():
    """The case that failed before: the live env shape with both flags set."""
    with env(**LIVE_BACKEND, **SANDBOX):
        allowed, why = sandbox_gates.face_bypass_allowed()
        assert allowed is False and "APP_ENV" in why, (allowed, why)


def test_live_host_must_be_the_whole_hostname():
    """No substring matching: a lookalike host is not the live host."""
    for origins in ("https://manavivaha.in.example.com", "https://notmanavivaha.in",
                    "https://manavivaha.inexample.test"):
        with env(CORS_ORIGINS=origins, **SANDBOX):
            assert sandbox_gates.face_bypass_allowed() == (True, "sandbox"), origins


def test_production_marker_wins_over_the_bypass_flag():
    with env(NODE_ENV="production", SITE_URL="https://www.manavivaha.in", **SANDBOX):
        assert sandbox_gates.face_bypass_allowed()[0] is False


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))

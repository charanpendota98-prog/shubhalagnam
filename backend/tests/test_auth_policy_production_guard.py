"""A development auth switch must not open production.

TSAP_AUTH_MODE, TSAP_AUTH_ENFORCE and WA_TEST_FAST exist so tests and local
harnesses can skip enforcement. Copied into a production environment by mistake,
any of them used to turn enforcement off on the live site. These tests prove the
refusal: in production the switches are ignored, and both places that read them
(auth_policy for enforcement, hardening.dev_mode for the harness paths) say so.
"""

import auth_policy

DEV_SWITCHES = (
    ("TSAP_AUTH_MODE", "test"),
    ("TSAP_AUTH_MODE", "off"),
    ("TSAP_AUTH_MODE", "dev"),
    ("TSAP_AUTH_ENFORCE", "0"),
    ("TSAP_AUTH_ENFORCE", "false"),
    ("WA_TEST_FAST", "1"),
)


def test_production_keeps_enforcement_whatever_the_switches_say():
    for key, value in DEV_SWITCHES:
        env = {"APP_ENV": "production", key: value}
        assert auth_policy.is_production(env) is True
        assert auth_policy.dev_switches(env) == [key]
        assert auth_policy.auth_enforced(env) is True, f"{key}={value} opened production"


def test_production_aliases_are_treated_as_production():
    for name in ("production", "prod", "live", "PRODUCTION", " Prod "):
        env = {"APP_ENV": name, "TSAP_AUTH_MODE": "test"}
        assert auth_policy.auth_enforced(env) is True, name


def test_outside_production_the_switches_still_work():
    for key, value in DEV_SWITCHES:
        env = {"APP_ENV": "test", key: value}
        assert auth_policy.auth_enforced(env) is False, f"{key}={value} stopped working in test"
    assert auth_policy.auth_enforced({"APP_ENV": "test"}) is True


def test_hardening_dev_mode_refuses_in_production(monkeypatch):
    import hardening

    monkeypatch.setattr(hardening, "PRODUCTION", True)
    monkeypatch.setenv("TSAP_AUTH_MODE", "test")
    monkeypatch.setenv("WA_TEST_FAST", "1")
    assert hardening.dev_mode() is False, "a dev switch opened dev_mode in production"


def test_hardening_dev_mode_still_works_outside_production(monkeypatch):
    import hardening

    monkeypatch.setattr(hardening, "PRODUCTION", False)
    monkeypatch.setenv("TSAP_AUTH_MODE", "test")
    assert hardening.dev_mode() is True
    monkeypatch.delenv("TSAP_AUTH_MODE")
    monkeypatch.delenv("WA_TEST_FAST", raising=False)
    assert hardening.dev_mode() is False

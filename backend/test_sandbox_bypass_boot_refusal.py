"""A production box carrying the photo face-check bypass pair must refuse to boot.

sandbox_gates.face_bypass_allowed() is the request-time gate. This is the boot-time
one: the pair of variables that would actually switch the face check off must stop
a production process from starting at all, so a stray leftover is a loud failure
instead of a silent bypass. One variable alone enables nothing, so it is left alone
and does not cost an outage.
"""
import os

import production_gates
import sandbox_gates

PAIR = {"MANA_VIVAHA_SANDBOX": "1", "MANA_VIVAHA_SANDBOX_FACE_BYPASS": "1"}


def _env(**extra):
    env = {"APP_ENV": "production",
           "INTEREST_REFUND_ON_DECLINE": "true",
           "INTEREST_EXPIRY_DAYS": "7"}
    env.update(extra)
    return env


def _gate_with(env):
    saved = dict(os.environ)
    try:
        os.environ.clear()
        os.environ.update(env)
        return sandbox_gates.face_bypass_allowed()
    finally:
        os.environ.clear()
        os.environ.update(saved)


def test_pair_in_production_refuses_to_boot():
    env = _env(**PAIR)
    try:
        production_gates.validate_operator_config(env, True, {"owner": {"username": "owner"}})
    except RuntimeError as e:
        message = str(e)
        assert "MANA_VIVAHA_SANDBOX=1" in message and "MANA_VIVAHA_SANDBOX_FACE_BYPASS=1" in message, (
            "production did not refuse the bypass pair, it refused for something else: %s" % message)
    else:
        raise AssertionError("validate_operator_config accepted the bypass pair in production")


def test_every_production_environment_name_refuses_the_pair():
    for app_env in ("production", "prod", "live"):
        env = _env(APP_ENV=app_env, **PAIR)
        refusal = production_gates.sandbox_bypass_refusal(env)
        assert "MANA_VIVAHA_SANDBOX" in refusal, (app_env, refusal)


def test_one_variable_in_production_does_not_stop_the_boot():
    for key in PAIR:
        env = _env(**{key: "1"})
        assert production_gates.sandbox_bypass_refusal(env) == "", key
        try:
            production_gates.validate_operator_config(env, True, {"owner": {"username": "owner"}})
        except RuntimeError as e:
            assert "sandbox bypass" not in str(e).lower(), (
                "%s alone stopped the boot: %s" % (key, e))
        assert _gate_with(env)[0] is False, key


def test_pair_outside_production_is_left_alone_for_local_runs():
    for app_env in ("test", "development", "ci"):
        env = {"APP_ENV": app_env, **PAIR}
        assert production_gates.sandbox_bypass_refusal(env) == "", app_env
        assert _gate_with(env) == (True, "sandbox"), app_env


def test_pair_must_be_exactly_one():
    """The boot refusal and the request-time gate agree on what "set" means."""
    env = _env(MANA_VIVAHA_SANDBOX="true", MANA_VIVAHA_SANDBOX_FACE_BYPASS="1")
    assert production_gates.sandbox_bypass_refusal(env) == ""
    assert _gate_with(env) == (False, "refused:no_sandbox_marker")


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))

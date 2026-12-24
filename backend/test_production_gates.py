"""The 32-character floor on ADMIN_KEY and TSAP_AUTH_SECRET is a security claim, so it gets a test.

That floor is load-bearing in an argument made on 24 Dec: a placeholder admin key was
committed publicly in this repository, and the reason it could never have been the
production value is that production refuses to boot on a key shorter than 32 characters.
Nothing asserted that refusal. Several tests import production_gates and check other
refusals; none set a short key and required this one, so the floor could be relaxed and
the argument would quietly stop being true.

Run as a script, which is how the backend matrix runs every test_*.py here:

    python3 backend/test_production_gates.py

It exits non-zero on any failure, so a relaxed comparison fails the gate rather than
passing a file that defines tests and calls none of them.
"""
import sys
import traceback

import production_gates

CONTROL = ["owner"]


def _env(**overrides):
    env = {
        "APP_ENV": "production",
        "INTEREST_REFUND_ON_DECLINE": "true",
        "INTEREST_EXPIRY_DAYS": "7",
        "EMAIL_MODE": "resend",
        "RESEND_API_KEY": "re_test_key_not_a_secret",
        "MANA_VIVAHA_EMAIL_FROM": "alerts@manavivaha.in",
        "TSAP_AUTH_SECRET": "s" * 32,
        "ADMIN_KEY": "k" * 32,
    }
    env.update(overrides)
    return env


def _validate(env):
    return production_gates.validate_operator_config(env, True, CONTROL)


def _refusal(env):
    try:
        _validate(env)
    except RuntimeError as e:
        return str(e)
    return None


def exactly_32_is_accepted():
    # A floor, not a ceiling: exactly 32 must pass, or the rule is 33 and every
    # existing 32-character key is a boot failure.
    _validate(_env())


def short_admin_key_is_refused():
    for length in (8, 30, 31):
        message = _refusal(_env(ADMIN_KEY="k" * length))
        assert message is not None, "a %d-character ADMIN_KEY booted production" % length
        assert "ADMIN_KEY" in message and "32" in message, (
            "a %d-character ADMIN_KEY was refused for some other reason: %s" % (length, message))


def short_auth_secret_is_refused():
    for length in (8, 30, 31):
        message = _refusal(_env(TSAP_AUTH_SECRET="s" * length))
        assert message is not None, "a %d-character TSAP_AUTH_SECRET booted production" % length
        assert "TSAP_AUTH_SECRET" in message and "32" in message, (
            "a %d-character TSAP_AUTH_SECRET was refused for some other reason: %s" % (length, message))


def whitespace_does_not_count_towards_the_floor():
    # The comparison strips first. 32 characters of which 4 are padding is a 28-character
    # key and must be refused as one.
    message = _refusal(_env(ADMIN_KEY="k" * 28 + "    "))
    assert message is not None, "padding was counted as key material"
    assert "ADMIN_KEY" in message, message


def the_refusal_names_the_key_that_is_short():
    # A gate that says "a secret is too short" makes the operator guess which one.
    message = _refusal(_env(ADMIN_KEY="k" * 31))
    assert message is not None, "a 31-character ADMIN_KEY booted production"
    assert "ADMIN_KEY" in message, message
    assert "TSAP_AUTH_SECRET" not in message, "the refusal blamed the other key: %s" % message


CHECKS = [
    ("exactly 32 is accepted", exactly_32_is_accepted),
    ("a short ADMIN_KEY is refused", short_admin_key_is_refused),
    ("a short TSAP_AUTH_SECRET is refused", short_auth_secret_is_refused),
    ("whitespace does not count towards the floor", whitespace_does_not_count_towards_the_floor),
    ("the refusal names the key that is short", the_refusal_names_the_key_that_is_short),
]


def main():
    failed = 0
    for name, fn in CHECKS:
        try:
            fn()
        except Exception:
            failed += 1
            print("  FAIL %s" % name)
            traceback.print_exc()
        else:
            print("  PASS %s" % name)
    print("=" * 76)
    print("PRODUCTION GATE SECRET FLOOR: %d pass / %d fail" % (len(CHECKS) - failed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

"""The 32-character floor on the production secrets is a fact other rules lean on.

docs/agent-procedures/027 entry 47 says to find what would have refused a value before
reading the live state, and the answer it gives for a 30-character admin key is this
gate: production_gates refuses to start in production when ADMIN_KEY or
TSAP_AUTH_SECRET is under 32 characters. That answer is only worth quoting while
something asserts it, and nothing did until this file.

What it asserts, and why each case is here rather than in prose:
  * a 30-character ADMIN_KEY is refused, and the message names ADMIN_KEY and the floor,
    so the refusal cannot be mistaken for one of the gate's other refusals;
  * a 31-character TSAP_AUTH_SECRET is refused the same way;
  * the 30-character placeholder from the 2026-12-24 incident is refused;
  * a key that is 35 characters with whitespace and 31 once stripped is refused, because
    the floor measures the stripped value;
  * a 32-character key is not refused by the floor, which is the boundary. It is refused
    later, by the email gate, and that refusal is the proof the first one was passed.

Run: python3 test_production_gates_refusal.py
"""
import unittest

import production_gates

FLOOR = "32+ random chars"
CONTROL = {"owner": {"username": "owner"}}


def _env(**extra):
    env = {
        "APP_ENV": "production",
        "INTEREST_REFUND_ON_DECLINE": "true",
        "INTEREST_EXPIRY_DAYS": "7",
        "ADMIN_KEY": "k" * 40,
        "TSAP_AUTH_SECRET": "s" * 40,
    }
    env.update(extra)
    return env


def _refusal(env):
    """The gate's refusal message, or None when it accepted the configuration."""
    try:
        production_gates.validate_operator_config(env, True, CONTROL)
    except RuntimeError as exc:
        return str(exc)
    return None


class TheSecretFloorRefuses(unittest.TestCase):
    def test_a_30_character_admin_key_is_refused_by_the_floor(self):
        message = _refusal(_env(ADMIN_KEY="a" * 30))
        self.assertIsNotNone(message, "production_gates accepted a 30-character ADMIN_KEY, so the floor entry 47 quotes does not exist")
        self.assertIn("ADMIN_KEY", message, "production_gates refused, but not for ADMIN_KEY: %s" % message)
        self.assertIn(FLOOR, message, "production_gates refused ADMIN_KEY for something other than the length floor: %s" % message)

    def test_a_31_character_auth_secret_is_refused_by_the_floor(self):
        message = _refusal(_env(TSAP_AUTH_SECRET="s" * 31))
        self.assertIsNotNone(message, "production_gates accepted a 31-character TSAP_AUTH_SECRET")
        self.assertIn("TSAP_AUTH_SECRET", message, "production_gates refused, but not for TSAP_AUTH_SECRET: %s" % message)
        self.assertIn(FLOOR, message, "production_gates refused TSAP_AUTH_SECRET for something other than the floor: %s" % message)

    def test_the_placeholder_from_the_incident_is_refused(self):
        """change-me-admin-random-32chars is 30 characters: it could never have booted."""
        message = _refusal(_env(ADMIN_KEY="change-me-admin-random-32chars"))
        self.assertIsNotNone(message, "the 2026-12-24 placeholder would boot production, so entry 47's answer is wrong")
        self.assertIn(FLOOR, message, "refused, but not by the floor: %s" % message)

    def test_the_floor_measures_the_stripped_value(self):
        message = _refusal(_env(ADMIN_KEY="  " + "a" * 31 + "  "))
        self.assertIsNotNone(message, "35 characters of which 31 are real was accepted, so the floor does not strip")
        self.assertIn(FLOOR, message, "refused, but not by the floor: %s" % message)

    def test_32_characters_passes_the_floor(self):
        message = _refusal(_env(ADMIN_KEY="a" * 32))
        self.assertIsNotNone(message, "the fixture is expected to be refused by the email gate, which proves the floor was passed")
        self.assertNotIn(FLOOR, message, "32 characters was refused by the floor, so the boundary is not 32: %s" % message)


if __name__ == "__main__":
    unittest.main(verbosity=2)

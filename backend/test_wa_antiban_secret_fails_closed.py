import hashlib
import hmac
import importlib
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
import wa_antiban

PUBLISHED_DEFAULT_PSEUDONYM_SHA256 = "1eaa364688c347902b9a25ba5edc30fb700f126a4d4ec053683e7442b314764a"
FIXTURE_TARGET = "fixture-target-0001"
TEST_KEY = "wa-antiban-unit-test-key"


class TargetHashSecretTests(unittest.TestCase):
    def reload_with(self, env):
        with patch.dict(os.environ, env, clear=False):
            return importlib.reload(wa_antiban)

    def test_missing_key_refuses_to_derive_pseudonym(self):
        module = self.reload_with({
            "WA_TARGET_HASH_SECRET": "",
            "TSAP_AUTH_SECRET": "",
            "JWT_SECRET": "",
        })
        with self.assertRaisesRegex(RuntimeError, "real WhatsApp target-hash key"):
            module._target_key(FIXTURE_TARGET)

    def test_configured_key_does_not_match_published_pseudonym(self):
        module = self.reload_with({
            "WA_TARGET_HASH_SECRET": TEST_KEY,
            "TSAP_AUTH_SECRET": "",
            "JWT_SECRET": "",
        })
        actual = module._target_key(FIXTURE_TARGET)
        expected = "target_" + hmac.new(
            TEST_KEY.encode("utf-8"), FIXTURE_TARGET.encode("utf-8"), hashlib.sha256
        ).hexdigest()[:32]
        self.assertEqual(actual, expected)
        self.assertNotEqual(
            hashlib.sha256(actual.encode("utf-8")).hexdigest(),
            PUBLISHED_DEFAULT_PSEUDONYM_SHA256,
        )


if __name__ == "__main__":
    unittest.main()

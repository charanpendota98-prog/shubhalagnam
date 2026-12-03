"""Pin (v2.3 step 7b, Arena finding 1): no production module imports the
test-only legacy seed helper. The .dockerignore testutil_*.py rule keeps the
file out of the image; this test keeps the rule honest in the source tree."""
import os
import re
import unittest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED_MODULE = "testutil_legacy_seed"
# Files allowed to import the seed: test scripts and the helper itself.
ALLOWED_PREFIXES = ("test_", "assault", "testutil_")


class TestNoProductionSeedImport(unittest.TestCase):
    def test_no_production_import(self):
        offenders = []
        pat = re.compile(r"^\s*(from\s+%s\s+import|import\s+%s\b)"
                         % (SEED_MODULE, SEED_MODULE), re.M)
        for root, _dirs, files in os.walk(BACKEND):
            for fn in files:
                if not fn.endswith(".py") or fn.startswith(ALLOWED_PREFIXES):
                    continue
                path = os.path.join(root, fn)
                with open(path, encoding="utf-8") as fh:
                    if pat.search(fh.read()):
                        offenders.append(os.path.relpath(path, BACKEND))
        self.assertEqual(offenders, [],
                         "production modules import the test-only seed: %s" % offenders)


if __name__ == "__main__":
    unittest.main()

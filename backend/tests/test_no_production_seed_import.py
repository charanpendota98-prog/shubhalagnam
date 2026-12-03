"""Pin (v2.3 step 7b, Arena findings 1 + R2.4): no production module imports
the test-only legacy seed helper. The .dockerignore testutil_*.py rule keeps
the file out of the image; this test keeps the rule honest in the source
tree. AST-based, so import_module / __import__ / string aliases cannot
sneak past it."""
import ast
import os
import unittest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED_MODULE = "testutil_legacy_seed"
# Files allowed to import the seed: test scripts and the helper itself.
ALLOWED_PREFIXES = ("test_", "assault", "testutil_")


def _imports_seed(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == SEED_MODULE or alias.name.startswith(SEED_MODULE + "."):
                    return True
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "") == SEED_MODULE or \
                    (node.module or "").startswith(SEED_MODULE + "."):
                return True
        elif isinstance(node, ast.Constant):
            # Catches importlib.import_module("testutil_legacy_seed") and
            # __import__("testutil_legacy_seed") - the module name as a
            # string constant anywhere in production code.
            if node.value == SEED_MODULE:
                return True
    return False


class TestNoProductionSeedImport(unittest.TestCase):
    def test_no_production_import(self):
        offenders = []
        for root, _dirs, files in os.walk(BACKEND):
            for fn in files:
                if not fn.endswith(".py") or fn.startswith(ALLOWED_PREFIXES):
                    continue
                path = os.path.join(root, fn)
                with open(path, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read(), filename=path)
                if _imports_seed(tree):
                    offenders.append(os.path.relpath(path, BACKEND))
        self.assertEqual(offenders, [],
                         "production modules import the test-only seed: %s" % offenders)

    def test_guard_catches_dynamic_import(self):
        # The guard itself must not be vacuous: dynamic-import shapes fail it.
        for snippet in ("import testutil_legacy_seed",
                        "from testutil_legacy_seed import seed_commission",
                        "importlib.import_module('testutil_legacy_seed')",
                        "__import__(\"testutil_legacy_seed\")"):
            tree = ast.parse(snippet)
            self.assertTrue(_imports_seed(tree), snippet)
        clean = ast.parse("import referral\nX = 'testutil_legacy_seed.py'\n")
        self.assertFalse(_imports_seed(clean))


if __name__ == "__main__":
    unittest.main()

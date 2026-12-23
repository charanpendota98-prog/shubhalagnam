#!/usr/bin/env python3
"""The photo signing key cannot fall back to the public constant in production.

TWO GUARDS, and they are not the same guard:

1. THE IMPORT PIN. ecosystem3.py line 35 imports hardening at module level, so a
   production process that imports ecosystem3 has already run hardening's own check and
   raised before any photo link could be signed. That is what protects every process
   today, and it is a property of an import rather than of this module, so it is pinned
   by a test that goes red the moment someone drops the import. This is the reachable
   guard and the one to trust.

2. THE LOCAL CHECK. _photo_signing_key also refuses on its own when APP_ENV is production
   and neither secret is set. While the import above stands this check is UNREACHABLE, and
   it is kept deliberately as belt and braces for the day the import goes away. Its
   docstring says so. The test below reaches it directly - module imported with a secret,
   environment then emptied - which is the only way to exercise a guard that the startup
   path cannot reach.

Each case runs in a fresh interpreter: the key is derived from the process environment at
call time, so an in-process test would be measuring the test's own os.environ.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PASS = 0
FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  ok: {name}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} {detail}")


def run(code, env_extra, drop=("TSAP_AUTH_SECRET", "JWT_SECRET")):
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env.update(env_extra)
    env["PYTHONPATH"] = HERE
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, cwd=HERE)


print("== guard 1: importing ecosystem3 imports hardening, which is what refuses in production ==")
r = run("import sys, ecosystem3; print('HARDENING' if 'hardening' in sys.modules else 'NONE')", {"APP_ENV": "test"})
check("importing ecosystem3 leaves hardening imported", "HARDENING" in r.stdout, r.stdout[:80] or r.stderr[-160:])

r = run("import ecosystem3; print('IMPORTED')", {"APP_ENV": "production", "ADMIN_KEY": "test-admin-key-1234567890"})
check(
    "a production interpreter with no secret refuses before signing anything",
    r.returncode != 0 and "TSAP_AUTH_SECRET/JWT_SECRET must be configured in production" in (r.stderr + r.stdout),
    (r.stderr + r.stdout)[-200:],
)

print("== guard 2: the local check refuses when it is reached with no secret in production ==")
LOCAL = (
    "import os, ecosystem3;"
    "os.environ['APP_ENV'] = 'production';"
    "os.environ.pop('TSAP_AUTH_SECRET', None); os.environ.pop('JWT_SECRET', None);"
    "ecosystem3._photo_signing_key();"
    "print('DERIVED')"
)
r = run(LOCAL, {"APP_ENV": "test", "TSAP_AUTH_SECRET": "test-only-secret-value"})
check("production with no secret raises from the local check", r.returncode != 0 and "DERIVED" not in r.stdout, (r.stderr + r.stdout)[-200:])
check(
    "and the refusal names the setting and says what it will not do",
    "must be configured in production" in (r.stderr + r.stdout) and "refusing to sign" in (r.stderr + r.stdout),
    (r.stderr + r.stdout)[-200:],
)

print("== the key still works where it should ==")
# Imported in the test environment and then flipped to production at call time: a bare
# import under APP_ENV=production trips unrelated startup gates (durable token-version
# storage among them), and those are not what this test is measuring.
PROD_WITH_SECRET = (
    "import os, ecosystem3;"
    "os.environ['APP_ENV'] = 'production';"
    "os.environ['TSAP_AUTH_SECRET'] = 'test-only-secret-value';"
    "print('KEYLEN', len(ecosystem3._photo_signing_key()))"
)
r = run(PROD_WITH_SECRET, {"APP_ENV": "test", "TSAP_AUTH_SECRET": "test-only-secret-value"})
check("production with a secret derives a 32-byte key", r.returncode == 0 and "KEYLEN 32" in r.stdout, (r.stdout + r.stderr)[-160:])
r = run("import ecosystem3; print('KEYLEN', len(ecosystem3._photo_signing_key()))", {"APP_ENV": "test"})
check("development with no secret still derives a key", r.returncode == 0 and "KEYLEN 32" in r.stdout, (r.stdout + r.stderr)[-160:])

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)

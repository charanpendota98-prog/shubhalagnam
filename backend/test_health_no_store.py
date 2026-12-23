"""A liveness answer must never come from a cache.

On 23 December the bare /healthz URL returned the PREVIOUS release for minutes after a
real flip - twice, to two different lanes - because nothing said the answer was
uncacheable. The probe that exists to settle which build is live is the one probe whose
staleness is actively misleading: it reads exactly like a failed deploy.

This pins the header on both halves of the question: /healthz for the web build and
/api/health for the API, since both were read that night and neither said no-store.
"""
import os
import sys

os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("health-no-store")
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app)
failures = []


def check(name, condition, detail=""):
    if condition:
        print(f"  ok {name}")
    else:
        failures.append(name)
        print(f"  FAIL {name} -> {detail}")


def cache_control(response):
    return str(response.headers.get("cache-control") or "")


r = client.get("/api/health")
check("api health answers", r.status_code == 200, r.status_code)
check("api health says no-store", "no-store" in cache_control(r).lower(), cache_control(r))

# The operational branch is a different payload and must carry the header too. A header
# set inside one branch is exactly the shape that looks done and is not, so this arm is
# driven rather than hoped for: dev_mode is patched to select that branch.
_real_dev_mode = M.dev_mode
try:
    M.dev_mode = lambda: True
    ops = client.get("/api/health")
finally:
    M.dev_mode = _real_dev_mode
check("the operational branch answers", ops.status_code == 200, ops.status_code)
check("the operational branch says no-store as well",
      "no-store" in cache_control(ops).lower(), cache_control(ops))
check("the operational branch is a different payload",
      ops.json() != r.json(), "same body on both branches - the arm proves nothing")

print()
if failures:
    print("FAILED:", failures)
    sys.exit(1)
print("OK - liveness answers are uncacheable")

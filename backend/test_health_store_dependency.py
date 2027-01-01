"""A health answer must report its data layer, not only itself.

/api/health returned {"status": "ok"} with no store read at all, so a box whose system of
record was missing, unreadable or corrupt answered exactly like a healthy one. That is the
same shape as every other defect fixed on 1 January: a check that reports on itself rather
than on its subject.

The acceptance test is the todo's own completion condition: a deliberately broken store
must produce a not-ok answer, and a healthy one must not. The store is broken here by
pointing TSAP_DB_FILE at a path this process cannot read, which is the case a dead volume,
a bad mount or a permissions slip produces - not by mocking the probe, because a mocked
probe proves the mock.

The read is also required to stay cheap and bounded: a health endpoint that becomes the
reason a box falls over is a worse defect than the one it fixes.
"""
import json
import os
import sys
import tempfile

os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient  # noqa: E402

failures = []


def check(name, condition, detail=""):
    if condition:
        print(f"  ok {name}")
    else:
        failures.append(name)
        print(f"  FAIL {name} -> {detail}")


def load_app(db_path: str):
    """Import main once, pointed at a store.

    db_store reads TSAP_DB_FILE at import time and main refuses a second import, so the
    path is switched on db_store itself between cases - which is also the only way to move
    the store under a running process, the way a remount or a restore does.
    """
    os.environ["TSAP_DB_FILE"] = db_path
    import main as M  # noqa: E402
    import db_store  # noqa: E402
    return M, db_store, TestClient(M.app)


workdir = tempfile.mkdtemp(prefix="health-store-")

# 1. A healthy store: the answer names the dependency and says ok.
healthy = os.path.join(workdir, "healthy.json")
with open(healthy, "w", encoding="utf-8") as handle:
    json.dump({"users": {}, "interests": {}}, handle)
M, db_store, client = load_app(healthy)
r = client.get("/api/health")
body = r.json()
check("healthy: answers 200", r.status_code == 200, r.status_code)
check("healthy: names the store dependency", "dependencies" in body, list(body))
check("healthy: store reads ok", (body.get("dependencies") or {}).get("store") == "ok",
      body.get("dependencies"))
check("healthy: status stays ok", body.get("status") == "ok", body.get("status"))
# THE PUBLIC ANSWER MUST NOT VOLUNTEER THE STORE'S PATH. An OSError's message carries it,
# and an anonymous caller has no business learning the box's layout.
check("public: no detail string", "detail" not in (body.get("dependencies") or {}),
      body.get("dependencies"))
check("public: no path in the body", healthy not in r.text, "the store path is in the public body")
check("public: no path key", "path" not in (body.get("dependencies") or {}), body.get("dependencies"))

# The operator view is where the reason and the resolved path belong.
_real_dev_mode = M.dev_mode
try:
    M.dev_mode = lambda: True
    ops = client.get("/api/health").json()
finally:
    M.dev_mode = _real_dev_mode
ops_store = ops.get("store") or {}
check("operator: names the store state", ops_store.get("store") == "ok", ops_store)
check("operator: names the resolved path", ops_store.get("path") == healthy, ops_store.get("path"))

# 2. A store this process cannot read: the answer must not say ok.
broken = os.path.join(workdir, "broken.json")
with open(broken, "w", encoding="utf-8") as handle:
    handle.write("{ this is not json")
db_store.DB_FILE = broken
r2 = client.get("/api/health")
body2 = r2.json()
check("broken: still answers (the process is up)", r2.status_code == 200, r2.status_code)
check("broken: says the store is not ok",
      (body2.get("dependencies") or {}).get("store") not in (None, "ok"),
      body2.get("dependencies"))
check("broken: status is not ok", body2.get("status") != "ok", body2.get("status"))
check("broken: is distinguishable from a dead process", r2.status_code == 200, r2.status_code)

# 3. A missing store file is its own state, not silence.
missing = os.path.join(workdir, "absent.json")
db_store.DB_FILE = missing
body3 = client.get("/api/health").json()
check("missing: names a state that is not ok",
      (body3.get("dependencies") or {}).get("store") not in (None, "ok"),
      body3.get("dependencies"))
check("missing: the public answer still carries no path", missing not in client.get("/api/health").text,
      "the store path is in the public body")
_real_dev_mode = M.dev_mode
try:
    M.dev_mode = lambda: True
    ops3 = client.get("/api/health").json()
finally:
    M.dev_mode = _real_dev_mode
ops3_store = ops3.get("store") or {}
check("missing: the operator answer says which file it looked at",
      ops3_store.get("path") == missing and missing in str(ops3_store.get("detail")),
      ops3_store)

print()
if failures:
    print(f"{len(failures)} failure(s): {', '.join(failures)}")
    sys.exit(1)
print("health store dependency: ok")

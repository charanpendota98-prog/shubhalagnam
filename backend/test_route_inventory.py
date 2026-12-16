#!/usr/bin/env python3
"""docs/ROUTE_INVENTORY.md must match routes in code (regenerate from the repo root with TREE=$(git write-tree) and backend/gen_route_inventory.py --tree "$TREE")."""
import os
import subprocess
import sys
import tempfile

os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("route-inventory-test")

import gen_route_inventory as gen  # noqa: E402

PASS = FAIL = 0


def check(name, cond, evidence=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name} :: {evidence}")


print("\n🗺️ ROUTE INVENTORY")
fresh = gen.build()
committed = open(gen.OUT, encoding="utf-8").read() if os.path.exists(gen.OUT) else ""
check("1 docs/ROUTE_INVENTORY.md matches the code (run gen_route_inventory.py --tree <git-write-tree> to refresh)", committed == fresh,
      "stale or missing")

# Exercise the CLI with the staged tree ID and surface the report in this CI log.
tree_id = subprocess.check_output(["git", "write-tree"], cwd=gen.ROOT, text=True).strip()
tree_check = subprocess.run(
    [sys.executable, gen.__file__, "--check", "--tree", tree_id],
    cwd=gen.ROOT,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)
print(tree_check.stdout.rstrip())
check("1b --check validates and reports its input tree",
      tree_check.returncode == 0 and f"tree {tree_id}:" in tree_check.stdout and "is current" in tree_check.stdout,
      tree_check.stdout)

with tempfile.TemporaryDirectory() as tmp:
    missing_app = os.path.join(tmp, "frontend", "src", "app")
    try:
        gen.frontend_pages(missing_app)
        missing_app_rejected = False
    except FileNotFoundError:
        missing_app_rejected = True
check("1c a missing frontend app tree is rejected, not counted as zero routes", missing_app_rejected)

with tempfile.TemporaryDirectory() as tmp:
    empty_app = os.path.join(tmp, "frontend", "src", "app")
    os.makedirs(empty_app)
    try:
        gen.frontend_pages(empty_app)
        empty_app_rejected = False
    except RuntimeError:
        empty_app_rejected = True
check("1d an empty frontend app tree is rejected, not counted as zero routes", empty_app_rejected)

wrong_tree = "0" * (64 if len(tree_id) == 64 else 40)
wrong_tree_check = subprocess.run(
    [sys.executable, gen.__file__, "--check", "--tree", wrong_tree],
    cwd=gen.ROOT,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
)
check("1e --check rejects a tree ID that does not match its staged inputs",
      wrong_tree_check.returncode != 0 and "does not match the staged source tree" in wrong_tree_check.stderr,
      wrong_tree_check.stdout + wrong_tree_check.stderr)

rows = gen.backend_routes()
mods = {mod for _p, _m, _n, mod in rows}
check("2 inventory covers include_router() routes, not only @app decorators",
      any(mod.startswith("routers.") for mod in mods), sorted(mods))
# Generator unit controls: prefix, nested include and websocket handling must not drop routes.
from fastapi import APIRouter, FastAPI  # noqa: E402
_a, _r, _inner = FastAPI(), APIRouter(), APIRouter()


@_inner.get("/inner")
def _i():
    return {}


@_r.get("/x")
def _x():
    return {}


_r.include_router(_inner, prefix="/o")
_a.include_router(_r, prefix="/api")


@_a.websocket("/ws")
async def _w(ws):
    return None


_got = {(m, p) for m, p, _e, _rt in gen._walk(_a.routes)}
check("2b include-time prefix applied", ("GET", "/api/x") in _got, sorted(_got))
check("2c nested include_router routes kept", ("GET", "/api/o/inner") in _got, sorted(_got))
check("2d websocket routes listed", ("WS", "/ws") in _got, sorted(_got))
check("3 sanity floor: >=400 backend registrations and >=100 frontend pages",
      len(rows) >= 400 and len(gen.frontend_pages()) >= 100, (len(rows), len(gen.frontend_pages())))
print(f"\nRESULT: {PASS} pass / {FAIL} fail")
sys.exit(1 if FAIL else 0)

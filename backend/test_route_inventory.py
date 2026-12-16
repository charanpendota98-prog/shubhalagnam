#!/usr/bin/env python3
"""docs/ROUTE_INVENTORY.md must match backend routes and frontend paths from Git."""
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

PASS = FAIL = SKIP = 0


def check(name, cond, evidence=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name} :: {evidence}")


def skip(name, reason):
    global SKIP
    SKIP += 1
    print(f"  ⏭️ {name} :: skipped: {reason}")


print("\n🗺️ ROUTE INVENTORY")
tree_id = subprocess.check_output(["git", "write-tree"], cwd=gen.ROOT, text=True).strip()
fresh = gen.build(tree_id)
committed = open(gen.OUT, encoding="utf-8").read() if os.path.exists(gen.OUT) else ""
check("1 docs/ROUTE_INVENTORY.md matches the code (run gen_route_inventory.py --tree <git-write-tree> to refresh)", committed == fresh,
      "stale or missing")

with tempfile.TemporaryDirectory(prefix="route-inventory-probe-", dir=os.path.join(gen.ROOT, "frontend", "src", "app")) as probe_dir:
    probe_route = "/" + os.path.relpath(probe_dir, os.path.join(gen.ROOT, "frontend", "src", "app")).replace(os.sep, "/")
    with open(os.path.join(probe_dir, "page.tsx"), "w", encoding="utf-8") as probe:
        probe.write("export default function UnindexedRouteProbe() { return null }\n")
    tree_pages_ignore_worktree = probe_route not in gen.frontend_pages(tree_id)
check("1a frontend routes come from the supplied Git tree, not unindexed worktree files",
      tree_pages_ignore_worktree, probe_route)

# Exercise the CLI with the current index tree ID and surface both inputs in this CI log.
tree_check = subprocess.run(
    [sys.executable, gen.__file__, "--check", "--tree", tree_id],
    cwd=gen.ROOT,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)
print(tree_check.stdout.rstrip())
backend_diagnostic = tree_check.stdout or ""
backend_refusal = "backend input identity unavailable:" in backend_diagnostic
ci_mode = os.environ.get("CI", "").strip().lower() in {"1", "true", "yes"}
if backend_refusal:
    reason = f"backend identity refused: {backend_diagnostic.strip()}"
    if ci_mode:
        check("1b backend working-tree identity is available in CI", False,
              f"CI={os.environ.get('CI')!r}; {reason}")
    else:
        skip("1b backend working-tree identity is unavailable", reason)
else:
    check("1b --check reports backend and frontend inputs separately",
          tree_check.returncode == 0
          and f"backend: working tree, index tree {tree_id}; frontend: tree {tree_id}" in tree_check.stdout
          and f"tree {tree_id}: docs/ROUTE_INVENTORY.md is current" in tree_check.stdout,
          tree_check.stdout)

# Git trees cannot store directories without files. An empty tree represents a
# missing frontend/src/app; a README-only app tree represents an empty route tree.
def make_tree(entries=""):
    return subprocess.check_output(["git", "mktree"], cwd=gen.ROOT, input=entries, text=True).strip()

missing_app_tree = make_tree()
missing_app_message = f"frontend tree {missing_app_tree} contains no frontend/src/app/**/page.tsx routes"
try:
    gen.build(missing_app_tree)
    missing_app_rejected = False
    missing_app_evidence = f"expected RuntimeError {missing_app_message!r}; build returned an inventory"
except RuntimeError as exc:
    missing_app_rejected = str(exc) == missing_app_message
    missing_app_evidence = "" if missing_app_rejected else f"expected {missing_app_message!r}, got {str(exc)!r}"
check("1c a missing frontend app tree is rejected with its own diagnostic", missing_app_rejected, missing_app_evidence)

empty_blob = subprocess.check_output(["git", "hash-object", "-w", "--stdin"], cwd=gen.ROOT, input="not a route\n", text=True).strip()
app_tree = make_tree(f"100644 blob {empty_blob}\tREADME.md\n")
src_tree = make_tree(f"040000 tree {app_tree}\tapp\n")
frontend_tree = make_tree(f"040000 tree {src_tree}\tsrc\n")
empty_app_tree = make_tree(f"040000 tree {frontend_tree}\tfrontend\n")
empty_app_message = f"frontend tree {empty_app_tree} contains no frontend/src/app/**/page.tsx routes"
try:
    gen.build(empty_app_tree)
    empty_app_rejected = False
    empty_app_evidence = f"expected RuntimeError {empty_app_message!r}; build returned an inventory"
except RuntimeError as exc:
    empty_app_rejected = str(exc) == empty_app_message
    empty_app_evidence = "" if empty_app_rejected else f"expected {empty_app_message!r}, got {str(exc)!r}"
check("1d an empty frontend app tree is rejected with its own diagnostic", empty_app_rejected, empty_app_evidence)

if backend_refusal:
    reason = "backend working-tree identity is unavailable, so the index-mismatch path cannot be isolated"
    if ci_mode:
        check("1e staged index mismatch can be isolated in CI", False,
              f"CI={os.environ.get('CI')!r}; {reason}")
    else:
        skip("1e staged index mismatch is unavailable", reason)
else:
    with tempfile.TemporaryDirectory() as tmp:
        alternate_index = os.path.join(tmp, "index")
        env = os.environ.copy()
        env["GIT_INDEX_FILE"] = alternate_index
        probe_rel = "backend/.route-inventory-index-probe"
        probe_path = os.path.join(gen.ROOT, probe_rel)
        subprocess.run(["git", "read-tree", tree_id], cwd=gen.ROOT, env=env, check=True)
        try:
            with open(probe_path, "w", encoding="utf-8") as probe:
                probe.write("staged mutation for mismatch-path test\n")
            subprocess.run(["git", "add", "--", probe_rel], cwd=gen.ROOT, env=env, check=True)
            staged_tree_id = subprocess.check_output(["git", "write-tree"], cwd=gen.ROOT, env=env, text=True).strip()
            wrong_tree_check = subprocess.run(
                [sys.executable, gen.__file__, "--check", "--tree", tree_id],
                cwd=gen.ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        finally:
            if os.path.exists(probe_path):
                os.remove(probe_path)
    mismatch_diagnostic = (wrong_tree_check.stdout or "") + (wrong_tree_check.stderr or "")
    check("1e staged index mutation reaches the distinct --tree mismatch diagnostic",
          staged_tree_id != tree_id
          and wrong_tree_check.returncode != 0
          and f"--tree does not match the current Git index tree ID; current index tree is {staged_tree_id}" in mismatch_diagnostic
          and "backend sources are read from the working tree" not in mismatch_diagnostic,
          mismatch_diagnostic)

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
      len(rows) >= 400 and len(gen.frontend_pages(tree_id)) >= 100, (len(rows), len(gen.frontend_pages(tree_id))))
print(f"\nRESULT: {PASS} pass / {FAIL} fail / {SKIP} skip")
sys.exit(1 if FAIL else 0)

#!/usr/bin/env python3
"""
Generate docs/ROUTE_INVENTORY.md from the code (not from memory).

Backend: the mounted FastAPI route table, including routes added with include_router().
Frontend: every frontend/src/app/**/page.tsx, with route groups like (telugu) removed.

Usage (from the repo root, after staging the backend/frontend source being inventoried):
    TREE=$(git write-tree)
    python3 backend/gen_route_inventory.py --tree "$TREE"         # rewrite docs/ROUTE_INVENTORY.md
    python3 backend/gen_route_inventory.py --check --tree "$TREE"  # exit 1 if the file is stale

`--tree` must be the tree identity of the staged input. The command prints that
identity with its result, so the generated inventory can be tied to its source.
`backend/test_route_inventory.py` runs the same check in CI.
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs", "ROUTE_INVENTORY.md")
sys.path.insert(0, HERE)


def _walk(routes, prefix=""):
    """Yield (method, full_path, endpoint_or_None, route) for every served route.

    Follows include_router() entries recursively (nested routers) and applies the
    include-time prefix. WebSocket routes and mounts have no HTTP methods and are
    listed as WS / MOUNT so they cannot be invisible to the staleness gate.
    """
    for route in routes:
        original = getattr(route, "original_router", None)
        if original is not None:
            ctx = getattr(route, "include_context", None)
            yield from _walk(original.routes, prefix + (getattr(ctx, "prefix", "") or ""))
            continue
        path = prefix + (getattr(route, "path", "") or "")
        if not getattr(route, "path", None):
            continue
        methods = getattr(route, "methods", None)
        endpoint = getattr(route, "endpoint", None)
        if methods:
            for method in sorted(m for m in methods if m not in ("HEAD", "OPTIONS")):
                yield method, path, endpoint, route
        elif type(route).__name__ == "APIWebSocketRoute" or hasattr(route, "path_regex") and endpoint is not None:
            yield "WS", path, endpoint, route
        else:
            yield "MOUNT", path, getattr(route, "app", None), route


def backend_routes():
    import main as app_main
    rows = {}
    for method, path, endpoint, route in _walk(app_main.app.routes):
        name = getattr(endpoint, "__name__", "") or getattr(route, "name", "") or ""
        module = getattr(endpoint, "__module__", "") or ""
        # Starlette serves the FIRST registration of a duplicate path+method; keep that one.
        rows.setdefault((path, method), (name, module))
    return sorted((p, m, n, mod) for (p, m), (n, mod) in rows.items())


def frontend_pages(app_root=None):
    base = app_root or os.path.join(ROOT, "frontend", "src", "app")
    if not os.path.isdir(base):
        raise FileNotFoundError(f"frontend app directory is missing: {base}")
    pages = []
    for dirpath, _dirs, files in os.walk(base):
        if "page.tsx" not in files:
            continue
        rel = os.path.relpath(dirpath, base)
        parts = [p for p in ([] if rel == "." else rel.split(os.sep)) if not (p.startswith("(") and p.endswith(")"))]
        pages.append("/" + "/".join(parts))
    if not pages:
        raise RuntimeError(f"frontend app directory contains no page.tsx routes: {base}")
    return sorted(set(pages))


def build():
    be = backend_routes()
    fe = frontend_pages()
    out = [
        "# Route inventory (generated)",
        "",
        "Generated from code by `backend/gen_route_inventory.py`. Do not edit by hand: stage the source tree, set `TREE=$(git write-tree)`, then run",
        "`python3 backend/gen_route_inventory.py --tree \"$TREE\"` to rewrite or add `--check` to verify. Commit the result. `backend/test_route_inventory.py`",
        "fails CI when this file is stale. It lists what exists; auth rules and behavior live in the code and tests.",
        "",
        f"Backend: {len(be)} method+path registrations. Frontend: {len(fe)} page routes.",
        "",
        "## Backend routes",
        "",
        "| Method | Path | Handler | Module |",
        "|---|---|---|---|",
    ]
    out += [f"| {m} | `{p}` | `{n}` | `{mod}` |" for p, m, n, mod in be]
    out += ["", "## Frontend page routes", "", "| Route |", "|---|"]
    out += [f"| `{p}` |" for p in fe]
    return "\n".join(out) + "\n"


def input_tree_identity():
    """Return the staged Git tree, refusing source files not represented by it."""
    try:
        unstaged = subprocess.run(
            ["git", "diff", "--quiet", "--", "backend", "frontend"],
            cwd=ROOT,
            check=False,
        )
        if unstaged.returncode != 0:
            raise RuntimeError("stage backend/frontend changes before generating so --tree identifies the source")
        untracked = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard", "--", "backend", "frontend"],
            cwd=ROOT,
            check=True,
            text=True,
            capture_output=True,
        ).stdout.strip()
        if untracked:
            raise RuntimeError("stage new backend/frontend source files before generating so --tree identifies the source")
        return subprocess.run(
            ["git", "write-tree"],
            cwd=ROOT,
            check=True,
            text=True,
            capture_output=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"could not identify the staged Git tree: {exc}") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if docs/ROUTE_INVENTORY.md is stale")
    parser.add_argument("--tree", required=True, help="staged Git tree ID from `git write-tree`")
    args = parser.parse_args(argv)
    try:
        tree_id = input_tree_identity()
    except RuntimeError as exc:
        parser.error(str(exc))
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", args.tree):
        parser.error("--tree must be a Git tree ID")
    if args.tree != tree_id:
        parser.error(f"--tree does not match the staged source tree; current tree is {tree_id}")

    for _k, _v in (("AUTO_POST_ON_REGISTER", "false"), ("WA_ENABLED", "false"), ("PAYMENTS_LIVE", "false")):
        os.environ.setdefault(_k, _v)
    from test_storage import isolate_test_stores
    isolate_test_stores("route-inventory")
    text = build()
    if args.check:
        current = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if current != text:
            print(f"tree {tree_id}: docs/ROUTE_INVENTORY.md is stale; regenerate from this tree")
            return 1
        print(f"tree {tree_id}: docs/ROUTE_INVENTORY.md is current")
    else:
        current = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else None
        if current != text:
            tmp = OUT + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.replace(tmp, OUT)
        action = "wrote" if current != text else "already current"
        print(f"tree {tree_id}: {OUT} {action}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

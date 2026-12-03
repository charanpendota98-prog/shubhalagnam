#!/usr/bin/env python3
"""
Generate docs/ROUTE_INVENTORY.md from the code (not from memory).

Backend: the mounted FastAPI route table, including routes added with include_router().
Frontend: every frontend/src/app/**/page.tsx, with route groups like (telugu) removed.

Usage (from backend/):
    python3 gen_route_inventory.py            # rewrite docs/ROUTE_INVENTORY.md
    python3 gen_route_inventory.py --check    # exit 1 if the committed file is stale

test_route_inventory.py runs the same check in CI, so a new route without a regenerated
inventory fails the Backend job.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs", "ROUTE_INVENTORY.md")
sys.path.insert(0, HERE)


def backend_routes():
    import main as app_main
    rows = {}
    for entry in app_main.app.routes:
        router = getattr(entry, "original_router", None)
        for route in (router.routes if router is not None else [entry]):
            path = getattr(route, "path", "")
            methods = getattr(route, "methods", None)
            if not path or not methods:
                continue
            endpoint = getattr(route, "endpoint", None)
            name = getattr(endpoint, "__name__", "") or getattr(route, "name", "")
            module = getattr(endpoint, "__module__", "") or ""
            for method in sorted(m for m in methods if m not in ("HEAD", "OPTIONS")):
                rows[(path, method)] = (name, module)
    return sorted((p, m, n, mod) for (p, m), (n, mod) in rows.items())


def frontend_pages():
    base = os.path.join(ROOT, "frontend", "src", "app")
    pages = []
    for dirpath, _dirs, files in os.walk(base):
        if "page.tsx" not in files:
            continue
        rel = os.path.relpath(dirpath, base)
        parts = [p for p in ([] if rel == "." else rel.split(os.sep)) if not (p.startswith("(") and p.endswith(")"))]
        pages.append("/" + "/".join(parts))
    return sorted(set(pages))


def build():
    be = backend_routes()
    fe = frontend_pages()
    out = [
        "# Route inventory (generated)",
        "",
        "Generated from code by `backend/gen_route_inventory.py`. Do not edit by hand: run",
        "`cd backend && python3 gen_route_inventory.py` and commit the result. `backend/test_route_inventory.py`",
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


if __name__ == "__main__":
    from test_storage import isolate_test_stores
    isolate_test_stores("route-inventory")
    text = build()
    if "--check" in sys.argv:
        current = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if current != text:
            print("docs/ROUTE_INVENTORY.md is stale: run python3 gen_route_inventory.py")
            sys.exit(1)
        print("docs/ROUTE_INVENTORY.md is current")
    else:
        with open(OUT, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {OUT}")

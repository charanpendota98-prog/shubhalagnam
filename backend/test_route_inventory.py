#!/usr/bin/env python3
"""docs/ROUTE_INVENTORY.md must match the routes in code (regenerate: python3 gen_route_inventory.py)."""
import os
import sys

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
check("1 docs/ROUTE_INVENTORY.md matches the code (run gen_route_inventory.py to refresh)", committed == fresh,
      "stale or missing")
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

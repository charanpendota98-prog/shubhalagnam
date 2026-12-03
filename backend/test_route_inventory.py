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
check("2 inventory covers include_router() routes, not only @app decorators", len({m for *_x, m in rows}) > 1 and
      any(mod != "main" for _p, _m, _n, mod in rows), sorted({mod for *_x, mod in rows})[:6])
check("3 sanity floor: >=400 backend registrations and >=100 frontend pages",
      len(rows) >= 400 and len(gen.frontend_pages()) >= 100, (len(rows), len(gen.frontend_pages())))
print(f"\nRESULT: {PASS} pass / {FAIL} fail")
sys.exit(1 if FAIL else 0)

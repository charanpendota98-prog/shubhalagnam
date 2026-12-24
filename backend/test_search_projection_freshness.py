"""The search projection must hold a member added after boot, and must follow an edit.

The projection (enterprise_sql.rebuild_search_projection) is what /api/v2/search reads.
It is not rebuilt on the search path, by design - a DELETE plus re-INSERT of every
approved profile inside BEGIN IMMEDIATE, on the one route that has to stay cheap, is how
two members searching at once serialise against each other. It is rebuilt inside
_persist_core_state, the funnel every mutation goes through, and by the admin route.

That design is only as good as the funnel, so this file pins the funnel from the outside:
a member added after boot is indexed, the row carries that member's own values, and an
edit followed by the funnel call shows up in the index.

RED PROOF, and it is the whole reason this file exists: delete the
`ESQL.rebuild_search_projection(...)` line from _persist_core_state and the third check
below fails while the first two still pass. A guard that cannot fail that way would pass
on an empty projection - both sides zero - which is why the fixture builds a real row
first and asserts the count moves.
"""
import os
import sys
import tempfile

os.environ.setdefault("APP_ENV", "test")
os.environ["MANA_VIVAHA_STATE_DIR"] = tempfile.mkdtemp(prefix="proj-fresh-")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main as M              # noqa: E402
import enterprise_sql as ESQL  # noqa: E402

_passed = []
_failed = []


def check(name, ok, detail=None):
    (_passed if ok else _failed).append(name)
    print(("  ok  " if ok else "  FAIL") + " " + name + ("" if ok else " -> " + repr(detail)))


def v2_rows():
    res = ESQL.query_indexed_search_v2(gender="Bride", age_min=18, age_max=60, limit=10)
    return {str(r.get("tsap_id")): r for r in (res.get("results") or [])}


M._ensure_db_initialized()
ESQL.ensure_enterprise_schema()
_baseline = ESQL.rebuild_search_projection(M.DB_USERS, M.ECOSYSTEM3.parse_salary_bounds_inr)

# A member with a real-shaped id and a status the projection accepts. The fixture must
# produce an actual row: a guard whose fixture indexes nothing is a guard that passes
# because both sides are zero.
_probe = {"tsap_id": "MV7901", "full_name": "Probe Bride", "gender": "Bride", "age": 27,
          "caste": "Kamma", "district": "Guntur", "state": "Andhra Pradesh", "religion": "Hindu",
          "status": "approved", "account_status": "active", "is_approved": True,
          "salary": "10 LPA", "marital_status": "Never Married", "height": "5'4\""}
# A probe left in a developer's store by an earlier run must not become a duplicate row
# and an IntegrityError, so the fixture removes its own id before it adds it.
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") != "MV7901"]
M.DB_USERS.append(_probe)
_after = ESQL.rebuild_search_projection(M.DB_USERS, M.ECOSYSTEM3.parse_salary_bounds_inr)
_rows = v2_rows()
check("an approved member added after boot is indexed",
      _after == _baseline + 1 and "MV7901" in _rows, (_baseline, _after, sorted(_rows)))
check("the indexed row carries that member's own values",
      (_rows.get("MV7901") or {}).get("caste") == "Kamma"
      and (_rows.get("MV7901") or {}).get("district") == "Guntur",
      _rows.get("MV7901"))

# The funnel is the contract: an edit that goes through _persist_core_state must reach the
# index. This is the check that fails when the rebuild is removed from the funnel.
_probe["caste"] = "Balija"
M._persist_core_state()
_rows = v2_rows()
check("a mutation through the store funnel refreshes the indexed row",
      (_rows.get("MV7901") or {}).get("caste") == "Balija", _rows.get("MV7901"))

# Teardown: the probe must not survive in a developer's store, or the next run starts
# with it already indexed and the count assertion above becomes 1 -> 1.
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") != "MV7901"]
M._persist_core_state()

print()
print("SEARCH PROJECTION FRESHNESS: %d passed, %d failed" % (len(_passed), len(_failed)))
if _failed:
    print("FAILED:", _failed)
    sys.exit(1)
print("ALL GREEN")

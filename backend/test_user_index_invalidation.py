"""The member lookup index follows the member list, whatever changed it.

_USERS_ID_MAP is derived from DB_USERS. It used to be rebuilt by hand at fourteen
call sites, so a path that changed the list without one of them left the index
pointing at a record that was no longer in the list: an erased member kept resolving
through _find_user, a replaced record kept returning the old fields, and a suite that
rebuilds the list between cases read the previous case's member. Twenty suites went
red on that alone, which also blinded the gate: a real regression and this one looked
identical from a red run.

The fix is that the list reports its own changes. This file proves the three shapes a
mutation takes - replace, remove, and in-place record swap - and that the boot check
reports a disagreement instead of refusing to serve.

Run with ``python test_user_index_invalidation.py``.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "user-index-invalidation-test-secret")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

_TEST_STORE = isolate_test_stores("user-index-invalidation")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

passed = failed = 0


def check(label, ok, extra=""):
    global passed, failed
    if ok:
        passed += 1
        print("PASS", label)
    else:
        failed += 1
        print("FAIL", label, ("| " + str(extra)) if extra else "")


def member(tsap_id, name, **extra):
    base = {
        "tsap_id": tsap_id, "full_name": name, "gender": "Groom", "phone": "90000" + tsap_id[-5:],
        "age": 30, "status": "active", "is_approved": True, "photo_status": "approved",
        "created_at": "2026-01-01T00:00:00", "credits": 3,
    }
    base.update(extra)
    return base


def reset(*rows):
    main.DB_USERS.clear()
    main.DB_USERS.extend(rows)


# --- 1. a REPLACE of the whole list is seen -----------------------------------
reset(member("MVIDX0001", "First Name"))
first = main._find_user("MVIDX0001")
check("a member is found and cached", (first or {}).get("full_name") == "First Name", first)

reset(member("MVIDX0001", "Second Name"))
after = main._find_user("MVIDX0001")
check("after the list is rebuilt, the lookup returns the live record",
      (after or {}).get("full_name") == "Second Name", after)

# --- 2. a REMOVE is seen ------------------------------------------------------
reset(member("MVIDX0002", "Present"))
check("a member is found before removal", main._find_user("MVIDX0002") is not None)
main.DB_USERS.remove(main.DB_USERS[0])
check("an erased member stops resolving", main._find_user("MVIDX0002") is None)

# --- 3. an in-place RECORD SWAP is seen ---------------------------------------
reset(member("MVIDX0003", "Before Swap"))
main._find_user("MVIDX0003")
main.DB_USERS[0] = member("MVIDX0003", "After Swap")
swapped = main._find_user("MVIDX0003")
check("a record replaced at its index is returned, not the old one",
      (swapped or {}).get("full_name") == "After Swap", swapped)

# --- 4. the boot check reports rather than raises -----------------------------
reset(member("MVIDX0004", "Healthy"), member("MVIDX0005", "Healthy Too"))
main._find_user("MVIDX0004")
check("a consistent index reports no problems", main.user_index_problems() == [], main.user_index_problems())

main._USERS_ID_MAP["GHOST0001"] = member("GHOST0001", "Not In The List")
problems = main.user_index_problems()
check("a stale index entry is reported", any("disagree" in p for p in problems), problems)

check("a duplicate id in the list is reported",
      any("appears 2 times" in p for p in (reset(member("MVIDX0006", "One"), member("MVIDX0006", "Two")) or main.user_index_problems())),
      main.user_index_problems())

# The check must never be able to stop the site: it returns strings, and a call with a
# deliberately corrupted index still leaves the app serving.
main._USERS_ID_MAP["GHOST0002"] = {"tsap_id": "GHOST0002", "full_name": "Ghost"}
try:
    main.user_index_problems()
    raised = False
except Exception:
    raised = True
check("the check returns instead of raising on a corrupted index", not raised)
health = client.get("/api/health")
check("a corrupted index does not stop the app serving", health.status_code == 200, health.status_code)

# --- 5. the index is rebuilt on the next lookup, not by the caller ------------
reset(member("MVIDX0007", "Rebuilt"))
main._USERS_ID_MAP.clear()          # simulate an index that was thrown away
main._USERS_INDEX_VERSION = -1
check("a lookup rebuilds the index on its own", (main._find_user("MVIDX0007") or {}).get("full_name") == "Rebuilt")
check("and reports no problems afterwards", main.user_index_problems() == [], main.user_index_problems())

reset()
print()
print("=== RESULT: %d pass / %d fail ===" % (passed, failed))
if failed:
    raise SystemExit(1)
print("USER INDEX INVALIDATION PASS")

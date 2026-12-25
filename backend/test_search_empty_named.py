"""An empty matches list must name the member's own choices that produced it.

The rule this pins: a strict filter that returns nothing is only honest if the page says
why. "No profiles match your filters yet" on its own reads as a broken site or as "there
is nobody for you", and the member cannot tell which of their own choices did it.

What the route owes the page: every criterion that was in effect when the list emptied,
with its name in both languages, and no guess at a single culprit - with several gates set
any of them could be the one, and naming one would be a confident wrong answer about the
member's own request.

Run: python3 test_search_empty_named.py (from backend/)
"""
import os
import sys
from unittest.mock import patch

os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("search-empty-named")
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

c = TestClient(M.app)
PASS, FAILED = 0, []


def check(name, cond, *extra):
    global PASS
    if cond:
        PASS += 1
        print(f"  ok {name}")
    else:
        FAILED.append(name)
        print(f"  FAIL {name} -> {extra!r}")


def member(tsap, gender, caste, district, age, created):
    return {"tsap_id": tsap, "full_name": f"Member {tsap}", "phone": f"90000{tsap[-4:]}",
            "gender": gender, "age": age, "caste": caste, "district": district,
            "state": "TS", "mother_tongue": "Telugu", "education": "B.Tech",
            "job": "Software / IT Professional", "salary": "10 LPA", "marital_status": "Never Married",
            "status": "approved", "is_approved": True, "account_status": "active", "created_at": created}


M.DB_USERS[:] = [
    member("VIEW1", "Male", "Reddy", "Hyderabad", 28, "2026-12-01T09:00:00+00:00"),
    member("F001", "Female", "Kamma", "Guntur", 25, "2026-12-02T09:00:00+00:00"),
]
M.DB_USERS[0].update({"tsap_id": "VIEW1", "gender": "Male", "caste": "Reddy", "district": "Hyderabad",
                      "religion": "Hindu", "status": "approved", "is_approved": True,
                      "account_status": "active"})
PREFS = {"castes": ["Kamma"], "age_min": 24, "age_max": 27,
         "min_salary": "₹5 - 7 Lakhs / year", "saved_at": "2026-12-05T09:00:00+00:00"}
M.DB_USERS[0]["partner_preferences"] = PREFS


def search(query):
    with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
        return c.get(f"/api/search?limit=50{query}").json()


# 1. A list emptied by the request filter names the member's own choices as well, because
#    they were all in effect when it emptied.
empty = search("&district=Nowhere")
prefs = empty.get("preferences") or {}
check("E1 the emptied list is empty and says it was the saved choices",
      empty.get("count") == 0 and prefs.get("reason") == "no_profile_inside_saved_preferences",
      (empty.get("count"), prefs.get("reason")))
check("E2 every criterion in effect is named, not one guessed culprit",
      [row.get("key") for row in prefs.get("emptied_by") or []] == ["age", "caste", "min_salary"],
      prefs.get("emptied_by"))
check("E3 each named criterion carries its name in both languages",
      all(row.get("label") and row.get("label_te") for row in prefs.get("emptied_by") or [])
      and [row.get("label") for row in prefs.get("emptied_by") or []] == ["age", "community", "minimum income"]
      and [row.get("label_te") for row in prefs.get("emptied_by") or []] == ["వయస్సు", "కులం", "ఆదాయం"],
      prefs.get("emptied_by"))

# 2. A list that is NOT empty never carries the naming: a member looking at profiles must
#    not be told their choices emptied anything.
live = search("")
check("E4 a non-empty list carries no emptied_by at all",
      live.get("count") == 1 and not (live.get("preferences") or {}).get("emptied_by"),
      (live.get("count"), (live.get("preferences") or {}).get("emptied_by")))

# 3. With no saved preferences there is nothing to name, and the page keeps its own filter
#    wording rather than claiming a cause it cannot know.
M.DB_USERS[0]["partner_preferences"] = {}
plain = search("&district=Nowhere")
check("E5 a member with no saved choices gets no naming and no saved-choices reason",
      plain.get("count") == 0
      and not (plain.get("preferences") or {}).get("emptied_by")
      and (plain.get("preferences") or {}).get("reason") != "no_profile_inside_saved_preferences",
      (plain.get("count"), plain.get("preferences")))
M.DB_USERS[0]["partner_preferences"] = PREFS

# 4. The naming is honest about the case that actually produces an empty page: the request
#    filters exclude everybody, so relaxing a saved choice cannot help. The route must not
#    pretend otherwise, which is why there is no per-criterion widen action here.
check("E6 the empty answer carries no promise that widening would return anybody",
      (prefs.get("closest_relaxation") or {}).get("would_return") == 0,
      prefs.get("closest_relaxation"))

print(f"\nSEARCH EMPTY NAMED: {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

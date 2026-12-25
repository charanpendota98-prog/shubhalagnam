"""A relaxation step may exist only for a criterion the evaluator could have run.

The defect this pins: the sub-community gate refuses only when the VIEWER is Hindu (the
religion test inside the sub_castes block of _evaluate_partner_preferences_match), but the
relaxation step was created whenever sub_castes was non-empty, with no religion test. So a
member who is not Hindu - or who left the religion field - carried a step for a criterion
the evaluator never applied, and the empty page named it: "sub-community choice not
applied" about a choice that was never in effect.

Same class as the marital-key bug: a step that exists for a gate that did not run. The rule
is the same line twice: the step is created from the condition the gate uses.

Run: python3 test_relaxation_step_scope.py (from backend/)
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

isolate_test_stores("relaxation-step-scope")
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


def member(tsap, gender, caste, sub_caste, age, created, religion="Hindu"):
    record = {"tsap_id": tsap, "full_name": f"Member {tsap}", "phone": f"90000{tsap[-4:]}",
              "gender": gender, "age": age, "caste": caste, "sub_caste": sub_caste,
              "district": "Guntur", "state": "TS", "mother_tongue": "Telugu",
              "education": "B.Tech", "job": "Software / IT Professional", "salary": "10 LPA",
              "marital_status": "Never Married", "status": "approved", "is_approved": True,
              "account_status": "active", "created_at": created}
    if religion:
        record["religion"] = religion
    return record


M.DB_USERS[:] = [
    member("VIEW1", "Male", "Kamma", "Golla", 28, "2026-12-01T09:00:00+00:00"),
    member("F001", "Female", "Kamma", "Vaddera", 25, "2026-12-02T09:00:00+00:00"),
    member("F002", "Female", "Kamma", "Vaddera", 26, "2026-12-03T09:00:00+00:00"),
]
SAVED = {"castes": ["Kamma"], "sub_castes": ["Golla"], "saved_at": "2026-12-05T09:00:00+00:00"}


def emptied_by_for(religion):
    """A list emptied by the REQUEST filter, so every step in effect is reported."""
    viewer = M.DB_USERS[0]
    viewer.pop("religion", None)
    if religion:
        viewer["religion"] = religion
    viewer["partner_preferences"] = dict(SAVED)
    M._USERS_ID_MAP.clear()
    with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
        payload = c.get("/api/search?limit=50&district=Nowhere").json()
    prefs = payload.get("preferences") or {}
    return [row.get("key") for row in prefs.get("emptied_by") or []]


check("S1 a member with no religion is not told a sub-community choice was given up",
      "sub_castes" not in emptied_by_for(None), emptied_by_for(None))
check("S2 a member of another faith is not told it either",
      "sub_castes" not in emptied_by_for("Muslim"), emptied_by_for("Muslim"))
check("S3 a Hindu member with the same saved list IS told the sub-community choice was in effect",
      "sub_castes" in emptied_by_for("Hindu"), emptied_by_for("Hindu"))
for religion in (None, "Muslim", "Hindu"):
    keys = emptied_by_for(religion)
    check(f"S4 community is still named for religion={religion!r}", "caste" in keys, keys)

print(f"\nRELAXATION STEP SCOPE: {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

# 4. THE ORDER IS THE PRODUCT'S, SO IT IS PINNED RATHER THAN IMPLIED. Age and height are
#    bands and move first; the categorical choices follow narrowest first, because giving
#    up a narrow criterion costs the fewest profiles. sub_castes sat last until 25 Dec for
#    no reason, which made a member give up community before sub-community.
_ORDER_MEMBER = {"castes": ["Kamma"], "sub_castes": ["Golla"], "marital_statuses": ["Never Married"],
                 "marital_chosen": True, "min_salary": "₹5 - 7 Lakhs / year", "diet": "Vegetarian",
                 "age_min": 24, "age_max": 27, "saved_at": "2026-12-05T09:00:00+00:00"}
_viewer = M.DB_USERS[0]
_viewer["religion"] = "Hindu"
_viewer["partner_preferences"] = dict(_ORDER_MEMBER)
M._USERS_ID_MAP.clear()
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    _payload = c.get("/api/search?limit=50&district=Nowhere").json()
_ordered = [row.get("key") for row in (_payload.get("preferences") or {}).get("emptied_by") or []]
check("S5 the criteria are reported in the chain's own order, narrowest categorical first",
      _ordered == ["age", "caste", "sub_castes", "marital_status", "min_salary", "diet"], _ordered)

print(f"\nRELAXATION STEP SCOPE (with order): {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

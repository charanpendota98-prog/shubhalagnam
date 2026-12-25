"""A choice the member set that removes nobody must be named on the page.

The defect this pins: a member sets "Kamma only", the list does not narrow because no
profile states a community, and the page says nothing - so the member believes the filter
worked and reads an unfiltered list as a filtered one. The 21 Dec decision made naming
these the second half of the fix; the gates were the first.

Three rules this file holds the route to:
  - a criterion is named only when the member actually chose it, so a default the save
    route wrote (diet "Any", an 18-70 band, the old marital default) is never named
  - a criterion the widening notice already named is never named again as inactive
  - the count is taken over the page the member is looking at, not over the whole pool

Run: python3 test_search_inactive_notice.py (from backend/)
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

isolate_test_stores("search-inactive-notice")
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


def member(tsap, gender, caste, district, age, created, education="B.Tech",
           job="Software / IT Professional", salary="10 LPA", marital_status="Never Married"):
    return {"tsap_id": tsap, "full_name": f"Member {tsap}", "phone": f"90000{tsap[-4:]}",
            "gender": gender, "age": age, "caste": caste, "district": district,
            "state": "TS" if district == "Hyderabad" else "AP", "mother_tongue": "Telugu",
            "education": education, "job": job, "salary": salary,
            "marital_status": marital_status,
            "status": "approved", "is_approved": True, "account_status": "active",
            "created_at": created}


def blank(record, *fields):
    """A candidate who left these fields empty, the way most real records arrive."""
    for field in fields:
        record[field] = ""
    return record


M.DB_USERS[:] = [
    member("VIEW1", "Male", "Reddy", "Hyderabad", 28, "2026-12-01T09:00:00+00:00"),
    blank(member("F001", "Female", "Kamma", "Guntur", 25, "2026-12-02T09:00:00+00:00"),
          "salary", "marital_status"),
    blank(member("F002", "Female", "Kamma", "Guntur", 26, "2026-12-03T09:00:00+00:00"),
          "salary", "marital_status"),
]
VIEWER = {"tsap_id": "VIEW1", "gender": "Male", "caste": "Reddy", "district": "Hyderabad",
          "religion": "Hindu", "status": "approved", "is_approved": True, "account_status": "active"}
M.DB_USERS[0].update(VIEWER)


def inactive_for(prefs):
    M.DB_USERS[0]["partner_preferences"] = prefs
    with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
        response = c.get("/api/search?limit=50")
    payload = response.json()
    return payload, (payload.get("preferences") or {}).get("inactive") or []


def keys(rows):
    return [row.get("key") for row in rows]


# 1. A stated choice whose field no profile carries is named, with the count it was
#    measured over and the reason the page needs in order to say something true.
payload, rows = inactive_for({"age_min": 24, "age_max": 27, "min_salary": "₹5 - 7 Lakhs / year",
                              "saved_at": "2026-12-05T09:00:00+00:00"})
check("I1 an income choice nobody states is named as inactive",
      keys(rows) == ["min_salary"], (keys(rows), payload.get("preferences")))
check("I2 the row carries the reason, the count and the label in both languages",
      rows and rows[0].get("reason") == "field_blank" and rows[0].get("missing") == 2
      and rows[0].get("total") == 2 and rows[0].get("label") == "minimum income"
      and rows[0].get("label_te") == "ఆదాయం",
      rows)
check("I3 the list itself is not affected by naming it", payload.get("count") == 2,
      payload.get("count"))

# 2. A default is not a choice. The save route writes diet "Any" and a full age band for
#    members who never answered, and naming those would tell the member they chose
#    something they did not.
payload, rows = inactive_for({"age_min": 18, "age_max": 70, "diet": "Any",
                              "marital_statuses": ["Never Married"],
                              "saved_at": "2026-12-05T09:00:00+00:00"})
check("I4 a default is never named as an inactive choice", keys(rows) == [], (keys(rows), rows))

# 3. Education and profession are shown and never filter. A member who set them is told
#    exactly that, in the other sentence, rather than that the data is missing.
payload, rows = inactive_for({"age_min": 24, "age_max": 27,
                              "educations": ["B.Tech / B.E."], "jobs": ["Software / IT Professional"],
                              "saved_at": "2026-12-05T09:00:00+00:00"})
check("I5 education and profession are named as shown-but-not-filtering",
      keys(rows) == ["educations", "jobs"]
      and all(row.get("reason") == "reported_only" for row in rows), rows)

# 4. A criterion the widening notice already named is not named again: it was reported as
#    given up, and calling it inactive in the next sentence would contradict it.
payload, rows = inactive_for({"castes": ["Balija"], "age_min": 18, "age_max": 23,
                              "min_salary": "₹5 - 7 Lakhs / year",
                              "saved_at": "2026-12-05T09:00:00+00:00"})
relaxed = [step.get("key") for step in (payload.get("preferences") or {}).get("relaxed") or []]
check("I6 a criterion the widening notice named is not named again as inactive",
      "caste" in relaxed and "caste" not in keys(rows) and "age" not in keys(rows),
      (relaxed, keys(rows)))
check("I7 a choice that is still in effect is still named after a widening",
      "min_salary" in keys(rows), keys(rows))

# 5. An empty list is the empty state's page. A notice about what did not filter, printed
#    above "no profiles", describes a list that is not there.
M.DB_USERS[1]["is_approved"] = False
M.DB_USERS[2]["is_approved"] = False
payload, rows = inactive_for({"age_min": 24, "age_max": 27, "min_salary": "₹5 - 7 Lakhs / year",
                              "saved_at": "2026-12-05T09:00:00+00:00"})
check("I8 an empty list carries no inactive notice at all",
      payload.get("count") == 0 and rows == [], (payload.get("count"), rows))
M.DB_USERS[1]["is_approved"] = True
M.DB_USERS[2]["is_approved"] = True

# 6. The nine criteria the notice can name are the nine the evaluator checks. A gate added
#    to the evaluator and not to the table would be a criterion the page could never call
#    inactive, which is the same silent-filter shape this file exists to prevent.
FULL_CANDIDATE = {"tsap_id": "X1", "gender": "Female", "age": 26, "caste": "Kamma",
                  "sub_caste": "Golla", "marital_status": "Never Married",
                  "education": "B.Tech", "job": "Software / IT Professional",
                  "salary": "₹10 - 15 Lakhs / year", "height": "5.4", "diet": "Vegetarian"}
FULL_PREFS = {"age_min": 24, "age_max": 27, "castes": ["Kamma"], "sub_castes": ["Golla"],
              "marital_statuses": ["Never Married"], "marital_chosen": True,
              "educations": ["B.Tech"], "jobs": ["Software / IT Professional"],
              "min_salary": "₹5 - 7 Lakhs / year", "height_min": "5.0", "height_max": "5.6",
              "diet": "Vegetarian"}
_ok, _checks = M._evaluate_partner_preferences_match(
    dict(VIEWER, religion="Hindu"), FULL_PREFS, FULL_CANDIDATE, rank_only=True)
# The card's row for sub-community is keyed "sub_caste" and the saved preference is
# "sub_castes". The notice speaks the saved-preference key, because that is the key the
# widening notice uses and the two notices have to be able to agree about which criterion
# they are talking about. The alias is written here rather than in the mapping so that a
# gate added to the evaluator still fails this check until somebody names it.
_CARD_KEY_TO_CRITERION = {"sub_caste": "sub_castes"}
_checked_criteria = {_CARD_KEY_TO_CRITERION.get(ch.get("key"), ch.get("key")) for ch in _checks}
check("I9 every criterion the evaluator checks is one the notice can name",
      _checked_criteria == set(M._CRITERION_CANDIDATE_FIELD),
      (sorted(_checked_criteria), sorted(M._CRITERION_CANDIDATE_FIELD)))

# 7. The labels come from the one table the widening notice renders from, so a criterion
#    cannot arrive on the page with no name in either language.
check("I10 every nameable criterion has a label in both languages",
      all(M._RELAXED_LABEL.get(key) for key in M._CRITERION_CANDIDATE_FIELD),
      sorted(set(M._CRITERION_CANDIDATE_FIELD) - set(M._RELAXED_LABEL)))

print(f"\nSEARCH INACTIVE NOTICE: {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

# 8. THE DISTINGUISHABLE-RESPONSE TEST, which is the one this file exists for: a member
#    whose community preference excludes somebody and a member whose identical-looking
#    preference excludes nobody must get responses a page can tell apart. Asserting a
#    string exists would pass on both; asserting the two responses DIFFER cannot.
def _community_case(candidate_castes):
    # The viewer object is REUSED rather than rebuilt: the route resolves the member
    # through a cache keyed on the id, so a freshly built dict with the same tsap_id is a
    # different object to it and the request reads the previous fixture's preferences. A
    # fixture that replaces the member is a fixture testing the old member.
    viewer = M.DB_USERS[0]
    M._USERS_ID_MAP.clear()
    M.DB_USERS[:] = [
        viewer,
        blank(member("F001", "Female", candidate_castes[0], "Guntur", 25, "2026-12-02T09:00:00+00:00"),
              "salary", "marital_status"),
        blank(member("F002", "Female", candidate_castes[1], "Guntur", 26, "2026-12-03T09:00:00+00:00"),
              "salary", "marital_status"),
    ]
    return inactive_for({"castes": ["Kamma"], "saved_at": "2026-12-05T09:00:00+00:00"})


_excluding, excluding_rows = _community_case(["Kamma", "Reddy"])
# Both candidates leave the field blank: the member stated a community choice and it
# removed nobody, because there was nothing to compare against. This is the case that must
# be told. The MIXED case (one candidate states it, one does not) is deliberately not
# named: the filter had something to bind on, so the member is not looking at an
# unfiltered list and "your choice removed nobody" would be false.
_non_excluding, non_excluding_rows = _community_case(["", ""])
check("I11 both members get a non-empty list, so neither is the empty-state path",
      _excluding.get("count", 0) > 0 and _non_excluding.get("count", 0) > 0,
      (_excluding.get("count"), _non_excluding.get("count")))
check("I12 the member whose community choice excluded somebody is not told the community choice is inactive",
      "caste" not in [row.get("key") for row in excluding_rows], excluding_rows)
check("I13 the member whose community choice excluded nobody is told the community choice is inactive",
      "caste" in [row.get("key") for row in non_excluding_rows]
      and next(r for r in non_excluding_rows if r.get("key") == "caste").get("reason") == "field_blank"
      and next(r for r in non_excluding_rows if r.get("key") == "caste").get("missing")
      == next(r for r in non_excluding_rows if r.get("key") == "caste").get("total"),
      non_excluding_rows)
check("I14 the two responses are distinguishable on the field the page reads",
      (excluding_rows != non_excluding_rows)
      and (_excluding.get("preferences") or {}).get("inactive") != (_non_excluding.get("preferences") or {}).get("inactive"),
      ((_excluding.get("preferences") or {}).get("inactive"), (_non_excluding.get("preferences") or {}).get("inactive")))

print(f"\nSEARCH INACTIVE NOTICE (with the A/B): {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

"""
Saved partner preferences must reach the search list, and the toggle must exist.

The defect this pins: /api/search never read partner_preferences, so a member who
set caste, district and age was shown a list that ignored all three. The fix ranks
by preference fit and filters to it - with two guards, because a filter that can
empty a page is how a member concludes the site is broken: an explicit
include_outside_prefs toggle, and a fallback that keeps the list and states the
reason when nothing inside the preferences survives.

Run: python3 test_search_preferences.py (backend/ nunchi)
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

isolate_test_stores("search-preferences")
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


def member(tsap, gender, caste, district, age, created, education="B.Tech", job="Software / IT Professional"):
    return {"tsap_id": tsap, "full_name": f"Member {tsap}", "phone": f"90000{tsap[-4:]}",
            "gender": gender, "age": age, "caste": caste, "district": district,
            "state": "TS" if district == "Hyderabad" else "AP", "mother_tongue": "Telugu",
            "education": education, "job": job, "salary": "10 LPA", "status": "approved",
            "is_approved": True, "account_status": "active", "created_at": created}


M.DB_USERS[:] = [
    member("VIEW1", "Male", "Reddy", "Hyderabad", 28, "2026-12-01T09:00:00+00:00"),
    member("IN001", "Female", "Kamma", "Guntur", 25, "2026-12-02T09:00:00+00:00"),
    member("OUT01", "Female", "Reddy", "Hyderabad", 30, "2026-12-03T09:00:00+00:00"),
    member("OUT02", "Female", "Kamma", "Guntur", 35, "2026-12-04T09:00:00+00:00"),
    member("EDU1", "Female", "Kamma", "Guntur", 26, "2026-12-06T09:00:00+00:00", education="MBBS / MD / MS", job="Doctor / Medical"),
    member("EDU2", "Female", "Kamma", "Guntur", 26, "2026-12-07T09:00:00+00:00", education="B.Com", job="Software / IT Professional"),
]
VIEWER = {"tsap_id": "VIEW1", "gender": "Male", "caste": "Reddy", "district": "Hyderabad",
          "status": "approved", "is_approved": True, "account_status": "active",
          "partner_preferences": {"castes": ["Kamma"], "districts": ["Guntur"],
                                  "age_min": 24, "age_max": 27, "saved_at": "2026-12-05T09:00:00+00:00"}}
M.DB_USERS[0].update(VIEWER)


def ids(response):
    return [row.get("tsap_id") for row in (response.json().get("results") or [])]


with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    default = c.get("/api/search?limit=50")
    check("P1 saved preferences filter the list to the profiles inside them",
          default.status_code == 200 and "IN001" in ids(default)
          and not ({"OUT01", "OUT02"} & set(ids(default))),
          (default.status_code, default.json().get("total"), ids(default)))
    check("P2 the response says preferences were applied and why",
          default.json().get("preferences", {}).get("applied") is True
          and default.json().get("ranking_basis", "").startswith("preferences_then_"),
          default.json().get("preferences"), default.json().get("ranking_basis"))

    outside = c.get("/api/search?limit=50&include_outside_prefs=true")
    # Asserted on the three other members, not on the total: whether the viewer's own
    # profile is in the pool is the self-exclusion patch's contract, not this one's.
    check("P3 the toggle returns the full pool and says it was requested",
          {"IN001", "OUT01", "OUT02"} <= set(ids(outside))
          and outside.json().get("preferences", {}).get("applied") is False
          and outside.json().get("preferences", {}).get("reason") == "include_outside_requested",
          (outside.json().get("total"), outside.json().get("preferences")))

    M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"], castes=["Balija"])
    fallback = c.get("/api/search?limit=50")
    check("P4 nothing inside the preferences falls back to the list, never to an empty page",
          {"IN001", "OUT01", "OUT02"} <= set(ids(fallback))
          and fallback.json().get("preferences", {}).get("applied") is False
          and fallback.json().get("preferences", {}).get("reason") == "no_profile_inside_saved_preferences",
          (fallback.json().get("total"), fallback.json().get("preferences")))

    M.DB_USERS[0].pop("partner_preferences", None)
    none_saved = c.get("/api/search?limit=50")
    check("P5 no saved preferences means no filtering and a stated reason",
          {"IN001", "OUT01", "OUT02"} <= set(ids(none_saved))
          and none_saved.json().get("preferences", {}).get("reason") == "no_saved_preferences",
          none_saved.json().get("preferences"))

signed_out = c.get("/api/search?limit=50")
check("P6 signed out is unchanged: teaser envelope, no preferences block claim",
      signed_out.json().get("teaser") is True
      and signed_out.json().get("preferences", {}).get("reason") == "sign_in_required",
      signed_out.json().get("preferences"))

# ---------------------------------------------------------------- ranking, never hiding
viewer_rec = M.DB_USERS[0]
list_prefs = {"castes": ["Kamma"], "age_min": 24, "age_max": 40,
              "educations": ["MBBS / MD / MS"], "jobs": ["Doctor / Medical"],
              "mother_tongues": ["Telugu"], "family_types": ["Nuclear"]}
met_candidate = {"tsap_id": "C1", "gender": "Female", "caste": "Kamma", "age": 30,
                 "education": "MBBS / MD / MS", "job": "Doctor / Medical",
                 "mother_tongue": "Telugu", "family_type": "Nuclear"}
diff_candidate = dict(met_candidate, tsap_id="C2", education="B.Com",
                      job="Software / IT Professional", family_type="Joint")
blank_candidate = {"tsap_id": "C3", "gender": "Female", "caste": "Kamma", "age": 30}

def statuses(candidate):
    _ok, checks = M._evaluate_partner_preferences_match(viewer_rec, list_prefs, candidate)
    return {c.get("key"): c.get("status") for c in checks if isinstance(c, dict)}

met_status = statuses(met_candidate)
diff_status = statuses(diff_candidate)
blank_status = statuses(blank_candidate)
check("P7 education, job, mother tongue and family type are compared and reported",
      all(met_status.get(k) == "met" for k in ("educations", "jobs", "mother_tongues", "family_types"))
      and all(diff_status.get(k) == "not_met" for k in ("educations", "jobs", "family_types")),
      (met_status, diff_status))
check("P8 a blank field is unknown, never not_met - a blank is a fact about the record",
      blank_status.get("educations") == "unknown" and blank_status.get("jobs") == "unknown"
      and blank_status.get("family_types") == "unknown",
      blank_status)

M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    # The claim is not "everybody still appears" - the gate choices (community, age)
    # legitimately remove OUT01 and OUT02. The claim is that the education list
    # changes nobody's eligibility: an impossible list returns the same set as a
    # sensible one.
    M.DB_USERS[0]["partner_preferences"] = dict(
        M.DB_USERS[0]["partner_preferences"], educations=["MBBS / MD / MS"])
    sensible = set(ids(c.get("/api/search?limit=50")))
    M.DB_USERS[0]["partner_preferences"] = dict(
        M.DB_USERS[0]["partner_preferences"], educations=["No Such Degree"])
    impossible = c.get("/api/search?limit=50")
    check("P9 an impossible education list hides nobody: same set as a sensible one",
          set(ids(impossible)) == sensible and sensible,
          (sorted(sensible), ids(impossible)))
    M.DB_USERS[0]["partner_preferences"] = dict(
        M.DB_USERS[0]["partner_preferences"], educations=["MBBS / MD / MS"])
    ranked = c.get("/api/search?limit=50")
    ranked_ids = ids(ranked)
    check("P10 the ranking moves: the candidate with the listed education sorts first",
          "EDU1" in ranked_ids and "EDU2" in ranked_ids
          and ranked_ids.index("EDU1") < ranked_ids.index("EDU2"),
          ranked_ids)

# ---------------------------------------------------------------- the fail-open guard
import logging

class _Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages = []
    def emit(self, record):
        self.messages.append(record.getMessage())

_capture = _Capture()
_tsap_log = logging.getLogger("tsap")
_tsap_log.addHandler(_capture)
_tsap_log.setLevel(logging.WARNING)
try:
    singular_prefs = {"caste": ["Kamma"], "district": ["Guntur"], "age_min": 24, "age_max": 40}
    M._evaluate_partner_preferences_match(viewer_rec, singular_prefs, met_candidate)
    warnings = [m for m in _capture.messages if "does not read" in m]
    check("P11 a singular-key preferences dict logs exactly one warning naming the keys",
          len(warnings) == 1 and "caste" in warnings[0] and "castes" in warnings[0]
          and "district" in warnings[0] and "districts" in warnings[0],
          warnings)
    _capture.messages.clear()
    M._evaluate_partner_preferences_match(viewer_rec, list_prefs, met_candidate)
    quiet = [m for m in _capture.messages if "does not read" in m]
    check("P12 a correctly keyed preferences dict logs nothing", quiet == [], quiet)
    _capture.messages.clear()
    tamil_candidate = dict(met_candidate, tsap_id="C4", mother_tongue="Tamil")
    tamil_ok, tamil_checks = M._evaluate_partner_preferences_match(viewer_rec, list_prefs, tamil_candidate)
    tamil_status = {c.get("key"): c.get("status") for c in tamil_checks if isinstance(c, dict)}
    check("P13 a mother tongue that differs is not_met and the profile is still eligible",
          tamil_ok is True and tamil_status.get("mother_tongues") == "not_met",
          (tamil_ok, tamil_status))
finally:
    _tsap_log.removeHandler(_capture)

print(f"\nSEARCH PREFERENCES: {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

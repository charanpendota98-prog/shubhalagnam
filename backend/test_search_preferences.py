"""Saved partner preferences must ORDER the search list, and never shrink it.

The defect this pins: /api/search never read partner_preferences, so a member who set
community, district and age was shown a list that ignored all three.

The rule it pins, which is the important half: preferences reorder, they do not
filter. The store this was measured on has 21 members in 13 distinct districts, so a
district filter - the obvious implementation - would empty most lists outright, and
gating on age, community and marital status took one real member's 8 candidates down
to 2 and another's 8 down to 1. A member reads that as "this site has two people on
it". Ranking carries the same signal with the page still full.

Run: python3 test_search_preferences.py (from backend/)
"""
import json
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


def member(tsap, gender, caste, district, age, created, education="B.Tech",
           job="Software / IT Professional"):
    return {"tsap_id": tsap, "full_name": f"Member {tsap}", "phone": f"90000{tsap[-4:]}",
            "gender": gender, "age": age, "caste": caste, "district": district,
            "state": "TS" if district == "Hyderabad" else "AP", "mother_tongue": "Telugu",
            "education": education, "job": job, "salary": "10 LPA", "status": "approved",
            "is_approved": True, "account_status": "active", "created_at": created}


# Newest first as written, so the newest member is OUT02 and the one inside the
# viewer's preferences (IN001) is second newest.
M.DB_USERS[:] = [
    member("VIEW1", "Male", "Reddy", "Hyderabad", 28, "2026-12-01T09:00:00+00:00"),
    member("IN001", "Female", "Kamma", "Guntur", 25, "2026-12-02T09:00:00+00:00"),
    member("OUT01", "Female", "Reddy", "Hyderabad", 30, "2026-12-03T09:00:00+00:00"),
    member("OUT02", "Female", "Kamma", "Guntur", 35, "2026-12-04T09:00:00+00:00"),
    member("EDU1", "Female", "Kamma", "Guntur", 26, "2026-12-06T09:00:00+00:00",
           education="MBBS / MD / MS", job="Doctor / Medical"),
    member("EDU2", "Female", "Kamma", "Guntur", 26, "2026-12-07T09:00:00+00:00",
           education="B.Com", job="Software / IT Professional"),
]
VIEWER = {"tsap_id": "VIEW1", "gender": "Male", "caste": "Reddy", "district": "Hyderabad",
          # Registration requires a religion, so the fixture carries one: without it the
          # Hindu-only sub-community gate cannot apply, and a fixture that omits a
          # required field tests a member who cannot exist.
          "religion": "Hindu",
          "status": "approved", "is_approved": True, "account_status": "active",
          "partner_preferences": {"castes": ["Kamma"], "districts": ["Guntur"],
                                  "age_min": 24, "age_max": 27, "saved_at": "2026-12-05T09:00:00+00:00"}}
M.DB_USERS[0].update(VIEWER)
ALL_OTHERS = {"IN001", "OUT01", "OUT02", "EDU1", "EDU2"}


def ids(response):
    return [row.get("tsap_id") for row in (response.json().get("results") or [])]


with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    default = c.get("/api/search?limit=50")
    # Pass one: the three gate choices decide who is in. IN001, EDU1 and EDU2 are
    # Kamma, inside 24-27; OUT01 is the wrong community and OUT02 is outside the band.
    check("R1 the gate choices decide who is in the list",
          default.status_code == 200 and set(ids(default)) == {"IN001", "EDU1", "EDU2"},
          (default.status_code, default.json().get("total"), ids(default)))
    check("R2 the rest of the preferences order it, the chosen sort breaking ties",
          ids(default) == ["EDU2", "EDU1", "IN001"], ids(default))
    check("R3 a list the gates did not empty is not widened and says so",
          default.json().get("preferences", {}).get("applied") is True
          and default.json().get("preferences", {}).get("widened") is False
          and default.json().get("preferences", {}).get("relaxed") == []
          and "detail_te" not in json.dumps(default.json().get("preferences", {}))
          and default.json().get("ranking_basis", "").startswith("preferences_then_"),
          (default.json().get("preferences"), default.json().get("ranking_basis")))

    # Pass two: a gate nobody meets. Age is widened first and still finds nobody
    # (nobody lists Balija), so the community choice is relaxed as well - and both
    # steps are named in the response rather than applied quietly.
    M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"], castes=["Balija"],
                                                age_min=18, age_max=23)
    widened = c.get("/api/search?limit=50")
    relaxed = widened.json().get("preferences", {}).get("relaxed") or []
    check("R4 an emptied list is widened one gate at a time, and the steps are named",
          widened.json().get("preferences", {}).get("widened") is True
          and [step.get("key") for step in relaxed] == ["age", "caste"]
          and set(ids(widened)) == {"IN001", "EDU1", "EDU2"},
          (widened.json().get("preferences"), ids(widened)))
    # The sentence the member reads is built in the page from these numbers, in the
    # member's own language. The route sends the band as data, never as the sentence.
    check("R5 the age step carries the stated band and the widened band as numbers",
          relaxed[0].get("stated") == [18, 23] and relaxed[0].get("widened_to") == [18, 26]
          and relaxed[0].get("key") == "age",
          relaxed)
    # Both languages side by side, the same shape a preference check uses (note/note_te).
    check("R5b every step carries its Telugu, and the English detail is unchanged",
          relaxed[0].get("detail_te", "").startswith("వయస్సు 18-23")
          and relaxed[1].get("detail_te") == "కులం ఎంపిక వర్తించలేదు"
          and relaxed[0].get("detail") == "age 18-23 widened to 18-26",
          [step.get("detail_te") for step in relaxed])

    # The fixture the browser lane stubs with and the route must not drift apart: a
    # fixture that is allowed to run ahead of the route makes every test built on it
    # pass while the product returns something else. This is a shape assertion, not a
    # golden file - adding a field is fine, losing one this file names is not.
    RELAXED_STEP_FIELDS = {"key", "detail", "detail_te", "stated", "widened_to"}
    check("R5d the route emits every field the widened fixture declares",
          RELAXED_STEP_FIELDS <= set(relaxed[0]) and {"key", "detail", "detail_te"} <= set(relaxed[1]),
          [sorted(step) for step in relaxed])

    # A criterion with no Telugu wording yet must come back with detail_te ABSENT, not
    # with an English clause and not with a placeholder: the frontend names it by its
    # label instead. A field that is always populated has never had its absence tested.
    _unknown = M._relaxed_step("districts", detail="district choice not applied")
    check("R5c a step with no Telugu wording carries no detail_te at all",
          "detail_te" not in _unknown and _unknown.get("detail") == "district choice not applied"
          and _unknown.get("key") == "districts",
          _unknown)

    # Every criterion this module can write Telugu for must be exercised here, or a
    # table entry ships with its absence case as the only test of it. Marital status
    # was in the table and untested until this check existed.
    _missing_te = [k for k in M._RELAXED_TE
                   if not M._relaxed_step(k, stated=[1, 2], widened_to=[0, 3]).get("detail_te")]
    check("R5e every criterion with Telugu wording actually produces it",
          _missing_te == [], _missing_te)
    check("R5f the marital status step carries its own Telugu",
          M._relaxed_step("marital_status").get("detail_te") == "వైవాహిక స్థితి ఎంపిక వర్తించలేదు",
          M._relaxed_step("marital_status"))

    # The page must not keep its own copy of the nine keys: it knew three, so a step for
    # education, income, profession, diet or sub-community rendered an empty sentence.
    # Every key this module can write a step for carries its own label in both languages.
    _labelled = [k for k in M._RELAXED_TE
                 if not (M._relaxed_step(k, stated=[1, 2], widened_to=[0, 3]).get("label")
                         and M._relaxed_step(k, stated=[1, 2], widened_to=[0, 3]).get("label_te"))]
    check("R5g every step carries its own label in both languages",
          _labelled == [] and set(M._RELAXED_LABEL) == set(M._RELAXED_TE),
          (_labelled, sorted(set(M._RELAXED_TE) ^ set(M._RELAXED_LABEL))))
    check("R5h the label and the Telugu sentence are different fields, not the same copy",
          M._relaxed_step("educations", detail="education choice not applied").get("label_te") == "విద్య"
          and M._relaxed_step("educations").get("detail_te") == "విద్య ఎంపిక వర్తించలేదు",
          M._relaxed_step("educations"))
    check("R5a each widening step names only itself",
          [step.get("detail") for step in relaxed] == ["age 18-23 widened to 18-26",
                                                      "community choice not applied"],
          [step.get("detail") for step in relaxed])

    # Age alone can be enough to empty a list. Here every candidate is Kamma but
    # older than the band, so widening age by three years is the first step that
    # returns anything, and community is never relaxed.
    M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"], castes=["Kamma"],
                                                age_min=18, age_max=23)
    age_only = c.get("/api/search?limit=50")
    age_relaxed = age_only.json().get("preferences", {}).get("relaxed") or []
    check("R6 age alone is relaxed first and stops there when it is enough",
          age_only.json().get("preferences", {}).get("widened") is True
          and [step.get("key") for step in age_relaxed] == ["age"]
          and set(ids(age_only)) == {"IN001", "EDU1", "EDU2"},
          (age_only.json().get("preferences"), ids(age_only)))

    M.DB_USERS[0].pop("partner_preferences", None)
    none_saved = c.get("/api/search?limit=50")
    check("R7 no saved preferences means no filtering, no reordering and a stated reason",
          set(ids(none_saved)) == ALL_OTHERS
          and none_saved.json().get("preferences", {}).get("reason") == "no_saved_preferences"
          and none_saved.json().get("ranking_basis") == "creation_time_descending",
          (none_saved.json().get("preferences"), none_saved.json().get("ranking_basis")))

signed_out = c.get("/api/search?limit=50")
check("R8 signed out is unchanged: teaser envelope, no preferences claim",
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


def statuses(candidate, rank_only=True):
    _ok, checks = M._evaluate_partner_preferences_match(viewer_rec, list_prefs, candidate,
                                                        rank_only=rank_only)
    return {c.get("key"): c.get("status") for c in checks if isinstance(c, dict)}


met_status = statuses(met_candidate)
diff_status = statuses(diff_candidate)
blank_status = statuses(blank_candidate)
check("R20 education, job, mother tongue and family type are compared and reported",
      all(met_status.get(k) == "met" for k in ("educations", "jobs", "mother_tongues", "family_types"))
      and all(diff_status.get(k) == "not_met" for k in ("educations", "jobs", "family_types")),
      (met_status, diff_status))
check("R21 a blank field is unknown, never not_met - a blank is a fact about the record",
      blank_status.get("educations") in (None, "unknown")
      and blank_status.get("jobs") in (None, "unknown")
      and blank_status.get("family_types") in (None, "unknown")
      and "not_met" not in blank_status.values(),
      blank_status)


def gate_case(candidate):
    """The three choices the spec calls hard, compared without refusing anybody."""
    # marital_chosen: the member answered the question. Without it the stored value is
    # the default the old save route wrote, and the gate correctly reads it as unanswered.
    prefs = {"age_min": 24, "age_max": 27, "castes": ["Kamma"],
             "marital_statuses": ["Never Married"], "marital_chosen": True}
    _ok, checks = M._evaluate_partner_preferences_match(viewer_rec, prefs, candidate, rank_only=True)
    return _ok, {c.get("key"): c.get("status") for c in checks if isinstance(c, dict)}


outside_age = dict(met_candidate, tsap_id="C4", age=45)
ok_age, st_age = gate_case(outside_age)
check("R22 an age outside the band is a not_met check under ranking, not a refusal",
      ok_age is True and st_age.get("age") == "not_met", (ok_age, st_age))

outside_caste = dict(met_candidate, tsap_id="C5", caste="Reddy")
ok_caste, st_caste = gate_case(outside_caste)
check("R23 a community outside the choice is a not_met check under ranking, not a refusal",
      ok_caste is True and st_caste.get("caste") == "not_met", (ok_caste, st_caste))

divorced = dict(met_candidate, tsap_id="C6", marital_status="Divorced")
ok_marital, st_marital = gate_case(divorced)
check("R24 a marital status outside the choice is a not_met check under ranking, not a refusal",
      ok_marital is True and st_marital.get("marital_status") == "not_met", (ok_marital, st_marital))

# The default meaning is unchanged: the preview route still refuses on the same three,
# so ranking in the search cannot quietly loosen the page that filters on eligibility.
ok_filter, _ = M._evaluate_partner_preferences_match(viewer_rec, list_prefs, outside_age)
check("R25 without rank_only the same candidate is still refused (eligibility is unchanged)",
      ok_filter is False, ok_filter)

# ---------------------------------------------------------------- faith-specific choices
hindu_viewer = dict(viewer_rec, religion="Hindu")
star_prefs = {"stars": ["Rohini"], "rasis": ["Vrishabha"]}
same_star = {"tsap_id": "H1", "gender": "Female", "religion": "Hindu", "caste": "Kamma",
             "age": 30, "star": "Rohini", "rasi": "Vrishabha"}
other_star = dict(same_star, tsap_id="H2", star="Ashwini")
muslim_candidate = dict(same_star, tsap_id="H3", religion="Muslim", star="Rohini")

_ok, same_checks = M._evaluate_partner_preferences_match(hindu_viewer, star_prefs, same_star, rank_only=True)
_ok, other_checks = M._evaluate_partner_preferences_match(hindu_viewer, star_prefs, other_star, rank_only=True)
_ok, muslim_checks = M._evaluate_partner_preferences_match(hindu_viewer, star_prefs, muslim_candidate, rank_only=True)


def by_key(checks):
    return {c.get("key"): c.get("status") for c in checks if isinstance(c, dict)}


check("R26 a Hindu star and rasi choice is compared for a Hindu candidate",
      by_key(same_checks).get("stars") == "met" and by_key(other_checks).get("stars") == "not_met",
      (by_key(same_checks), by_key(other_checks)))
check("R27 a faith field is never compared across faiths",
      "stars" not in by_key(muslim_checks), by_key(muslim_checks))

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
    check("R28 a singular-key preferences dict logs exactly one warning naming the keys",
          len(warnings) == 1 and "caste" in warnings[0] and "castes" in warnings[0]
          and "district" in warnings[0] and "districts" in warnings[0],
          warnings)
finally:
    _tsap_log.removeHandler(_capture)

# Education is the fourth gate, and the first one added after the three the engine
# started with. 14 of the 14 members with preferences fill it, so a list that ignores
# it ignores the choice they make most often.
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            educations=["B.Tech"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_education = c.get("/api/search?limit=50")
check("R30 an education outside the choice keeps a member out of pass one",
      set(ids(by_education)) == {"IN001"},
      (ids(by_education), by_education.json().get("preferences")))

# A candidate who listed no education stays in, and one who listed an education outside
# the choice goes out, in the SAME request. The guard is `pref and cand and ...`, and
# R30 above cannot tell an empty field from a mismatch because every member it looks at
# lists an education. Drop the second clause and this is the only check that notices.
_eedu1 = member("EEDU1", "Female", "Kamma", "Guntur", 26, "2026-12-23T09:00:00+00:00",
                education="")
_eedu2 = member("EEDU2", "Female", "Kamma", "Guntur", 26, "2026-12-23T10:00:00+00:00",
                education="B.A")
_eedu3 = member("EEDU3", "Female", "Kamma", "Guntur", 26, "2026-12-23T11:00:00+00:00",
                education="B.Tech")
M.DB_USERS.extend([_eedu1, _eedu2, _eedu3])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            educations=["B.Tech"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    empty_education = c.get("/api/search?limit=50")
check("R73 a candidate who listed no education stays in, one outside the choice does not",
      "EEDU1" in ids(empty_education) and "EEDU3" in ids(empty_education)
      and "EEDU2" not in ids(empty_education),
      ids(empty_education))
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") not in ("EEDU1", "EEDU2", "EEDU3")]

# The same pair for profession, which is the same guard one line down.
_ejob1 = member("EJOB1", "Female", "Kamma", "Guntur", 26, "2026-12-23T12:00:00+00:00")
_ejob1["job"] = ""
_ejob2 = member("EJOB2", "Female", "Kamma", "Guntur", 26, "2026-12-23T13:00:00+00:00")
_ejob2["job"] = "Doctor / Medical"
_ejob3 = member("EJOB3", "Female", "Kamma", "Guntur", 26, "2026-12-23T14:00:00+00:00")
_ejob3["job"] = "Software / IT Professional"
M.DB_USERS.extend([_ejob1, _ejob2, _ejob3])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            jobs=["Software / IT Professional"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    empty_job = c.get("/api/search?limit=50")
check("R74 a candidate who listed no profession stays in, one outside the choice does not",
      "EJOB1" in ids(empty_job) and "EJOB3" in ids(empty_job)
      and "EJOB2" not in ids(empty_job),
      ids(empty_job))
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") not in ("EJOB1", "EJOB2", "EJOB3")]
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# The widening chain: the three original gates first, in their fixed order, and a
# newly added field last. This is the assertion that makes "last" a rule rather than a
# comment - a field inserted earlier in the chain changes this list and fails here.
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            castes=["Balija"], educations=["B.Sc"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    four_steps = c.get("/api/search?limit=50")
_steps = [step.get("key") for step in
          (four_steps.json().get("preferences", {}).get("relaxed") or [])]
check("R31 education is relaxed, and only alongside the choices that also exclude",
      _steps == ["caste", "educations"],
      (_steps, four_steps.json().get("preferences")))
# The smallest set is community and education, so the age band is still applied: OUT01
# at 30 and OUT02 at 35 stay out even though their community gate was relaxed. A
# relaxation gives up the choice it names and nothing else.
check("R32 the widened list is the same pool with gates ignored, never a wider pool",
      set(ids(four_steps)) <= ALL_OTHERS and "OUT02" not in ids(four_steps)
      and set(ids(four_steps)) == {"IN001", "EDU1", "EDU2"},
      ids(four_steps))
check("R33 the education step carries Telugu and its own English detail",
      (four_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1].get("detail_te")
      == "విద్య ఎంపిక వర్తించలేదు",
      (four_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# Minimum income is a floor, not a list: it can only remove the candidates whose whole
# listed range is below it, and a candidate who lists nothing stays in. On the real
# store it is inert - not one of the 21 rows lists a salary - so this pair is the only
# place the rule can be exercised at all.
# A member who lists no income at all, added and removed here so no other test sees it.
_no_income = member("NOINC", "Female", "Kamma", "Guntur", 26, "2026-12-08T09:00:00+00:00")
_no_income["salary"] = ""
M.DB_USERS.append(_no_income)
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            min_salary="15 LPA")
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_income = c.get("/api/search?limit=50")
check("R34 a candidate whose whole range is below the floor is out of pass one",
      set(ids(by_income)) == {"NOINC"},
      (ids(by_income), by_income.json().get("preferences")))
check("R35 a candidate who lists no income stays in, because blank is not a mismatch",
      "NOINC" in ids(by_income), ids(by_income))

# The member with no income is gone before this: the five-step scenario needs the
# salary gate to still be excluding everyone when the education step has been tried.
M.DB_USERS.remove(_no_income)
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            castes=["Balija"], educations=["B.Sc"],
                                            min_salary="50 LPA")
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    five_steps = c.get("/api/search?limit=50")
_steps5 = [step.get("key") for step in
           (five_steps.json().get("preferences", {}).get("relaxed") or [])]
check("R36 income is relaxed last, after the three original gates and education",
      _steps5 == ["caste", "educations", "min_salary"],
      (_steps5, five_steps.json().get("preferences")))
check("R37 the income step carries its own Telugu",
      (five_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1].get("detail_te")
      == "ఆదాయ పరిమితి ఎంపిక వర్తించలేదు",
      (five_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# Profession is a list like education: outside the choice is out of pass one, and a
# candidate who lists no profession stays in.
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            jobs=["Doctor / Medical"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_job = c.get("/api/search?limit=50")
check("R38 a profession outside the choice keeps a member out of pass one",
      set(ids(by_job)) == {"EDU1"}, (ids(by_job), by_job.json().get("preferences")))

_no_job = member("NOJOB", "Female", "Kamma", "Guntur", 26, "2026-12-09T09:00:00+00:00")
_no_job["job"] = ""
M.DB_USERS.append(_no_job)
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_job_blank = c.get("/api/search?limit=50")
check("R39 a candidate who lists no profession stays in",
      set(ids(by_job_blank)) == {"EDU1", "NOJOB"}, ids(by_job_blank))
M.DB_USERS.remove(_no_job)

M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            castes=["Balija"], educations=["B.Sc"],
                                            min_salary="50 LPA", jobs=["Pilot"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    six_steps = c.get("/api/search?limit=50")
_steps6 = [step.get("key") for step in
           (six_steps.json().get("preferences", {}).get("relaxed") or [])]
check("R40 profession is relaxed last, after the three gates, education and income",
      _steps6 == ["caste", "educations", "min_salary", "jobs"],
      (_steps6, six_steps.json().get("preferences")))
check("R41 the profession step carries its own Telugu",
      (six_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1].get("detail_te")
      == "ఉద్యోగ ఎంపిక వర్తించలేదు",
      (six_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# Diet is a single value, and only a definite difference excludes: a combination the
# catalogue cannot compare stays in, because "cannot tell" is not a mismatch.
_diet_veg = member("DIETV", "Female", "Kamma", "Guntur", 26, "2026-12-10T09:00:00+00:00")
_diet_veg["diet"] = "Vegetarian"
_diet_non = member("DIETN", "Female", "Kamma", "Guntur", 26, "2026-12-11T09:00:00+00:00")
_diet_non["diet"] = "Non-Vegetarian"
M.DB_USERS.extend([_diet_veg, _diet_non])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            diet="Vegetarian")
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_diet = c.get("/api/search?limit=50")
check("R42 a candidate whose diet definitely differs is out of pass one",
      "DIETN" not in ids(by_diet) and "DIETV" in ids(by_diet), ids(by_diet))
check("R43 a candidate with no diet listed stays in",
      {"IN001", "EDU1", "EDU2"} <= set(ids(by_diet)), ids(by_diet))

# The diet step can only be reached when every remaining candidate has a diet that
# definitely differs, so the four base members are given one for this scenario and
# cleared afterwards. A blank diet always passes, which is the rule being tested.
M.DB_USERS.remove(_diet_veg)
M.DB_USERS.remove(_diet_non)
for _row in M.DB_USERS:
    _row["diet"] = "Vegetarian"
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            castes=["Balija"], educations=["B.Sc"],
                                            min_salary="50 LPA", jobs=["Pilot"],
                                            diet="Non-Vegetarian")
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    seven_steps = c.get("/api/search?limit=50")
_steps7 = [step.get("key") for step in
           (seven_steps.json().get("preferences", {}).get("relaxed") or [])]
check("R44 diet is relaxed last, after the gates, education, income and profession",
      _steps7 == ["caste", "educations", "min_salary", "jobs", "diet"],
      (_steps7, seven_steps.json().get("preferences")))
check("R45 the diet step carries its own Telugu",
      (seven_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1].get("detail_te")
      == "ఆహార ఎంపిక వర్తించలేదు",
      (seven_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1])
for _row in M.DB_USERS:
    _row["diet"] = ""
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# Sub-community pairs with community and is Hindu-only, so the gate is only applied
# when the viewer is Hindu - the religion-first rule, tested in R47b below.
_sub_balija = member("SUBB", "Female", "Kamma", "Guntur", 26, "2026-12-12T09:00:00+00:00")
_sub_balija["sub_caste"] = "Kamma (Any)"
_sub_other = member("SUBO", "Female", "Kamma", "Guntur", 26, "2026-12-13T09:00:00+00:00")
_sub_other["sub_caste"] = "Chowdary"
M.DB_USERS.extend([_sub_balija, _sub_other])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            sub_castes=["Chowdary"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_sub = c.get("/api/search?limit=50")
check("R46 a sub-community outside the choice keeps a member out of pass one",
      "SUBB" not in ids(by_sub) and "SUBO" in ids(by_sub), ids(by_sub))
check("R47 a candidate with no sub-community stays in",
      {"IN001", "EDU1", "EDU2"} <= set(ids(by_sub)), ids(by_sub))
M.DB_USERS.remove(_sub_balija)

# The sub-community gate is Hindu-only. The comment above this scenario said the rule was
# "tested in R47b" and there was no R47b anywhere in the file, so the religion check could
# be deleted and the whole suite stayed green - the newest gate's religion-first rule was
# claimed as tested and was not.
_hindu_backup = M.DB_USERS[0]["religion"]
_mslb = member("MSLB", "Female", "Kamma", "Guntur", 26, "2026-12-21T09:00:00+00:00")
_mslb["sub_caste"] = "Balija"
_mslc = member("MSLC", "Female", "Kamma", "Guntur", 26, "2026-12-22T09:00:00+00:00")
_mslc["sub_caste"] = "Chowdary"
M.DB_USERS.extend([_mslb, _mslc])
M.DB_USERS[0]["religion"] = "Muslim"
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            sub_castes=["Chowdary"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_sub_muslim = c.get("/api/search?limit=50")
check("R47b a sub-community saved by a member whose faith does not have the field excludes nobody",
      {"MSLB", "MSLC"} <= set(ids(by_sub_muslim)), ids(by_sub_muslim))
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") not in ("MSLB", "MSLC")]
M.DB_USERS[0]["religion"] = _hindu_backup
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])
# Every remaining candidate must fail the sub-community gate, or the diet step admits
# them all and the chain stops before the last step can be reached. Each step ignores
# one more gate than the one before, so the pool only grows: a step is reached only
# while every candidate still fails something further down the chain.
for _row in M.DB_USERS:
    _row["sub_caste"] = "Chowdary"
    _row["diet"] = "Vegetarian"
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            castes=["Balija"], educations=["B.Sc"],
                                            min_salary="50 LPA", jobs=["Pilot"],
                                            sub_castes=["Balija"], diet="Non-Vegetarian")
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    eight_steps = c.get("/api/search?limit=50")
_steps8 = [step.get("key") for step in
           (eight_steps.json().get("preferences", {}).get("relaxed") or [])]
check("R48 sub-community is relaxed last, after every other step",
      _steps8 == ["caste", "educations", "min_salary", "jobs", "diet", "sub_castes"],
      (_steps8, eight_steps.json().get("preferences")))
check("R49 the sub-community step carries its own Telugu",
      (eight_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1].get("detail_te")
      == "ఉపకులం ఎంపిక వర్తించలేదు",
      (eight_steps.json().get("preferences", {}).get("relaxed") or [{}])[-1])
for _row in M.DB_USERS:
    _row["diet"] = ""
    _row["sub_caste"] = ""
M.DB_USERS.remove(_sub_other)
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# Height is a band, so it widens NUMERICALLY rather than being given up: two inches
# each side, right after age, because a band that grows is a milder step than a choice
# that is dropped. It only enters the chain when the member set a band at all.
_short = member("SHORT", "Female", "Kamma", "Guntur", 26, "2026-12-14T09:00:00+00:00")
_short["height"] = "5.2"
_tall = member("TALL", "Female", "Kamma", "Guntur", 26, "2026-12-15T09:00:00+00:00")
_tall["height"] = "5.9"
M.DB_USERS.extend([_short, _tall])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            height_min="5'0\"", height_max="5'4\"")
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_height = c.get("/api/search?limit=50")
check("R50 a height outside the band keeps a member out of pass one",
      "TALL" not in ids(by_height) and "SHORT" in ids(by_height), ids(by_height))
check("R51 a candidate with no height listed stays in",
      {"IN001", "EDU1", "EDU2"} <= set(ids(by_height)), ids(by_height))

# The widening itself: a band nobody is inside widens two inches each side, admits the
# 5'2" member and still refuses the 5'9" one. This is the only test that proves the
# step moves the numbers rather than dropping the choice.
# Every candidate must be outside the band, or the blank-height members keep the list
# non-empty and no widening is needed. The three base members are given 5'9" for this
# scenario and cleared after it.
for _row in M.DB_USERS:
    if _row.get("tsap_id") not in {"VIEW1", "SHORT"}:
        _row["height"] = "5.9"
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            height_min="5'4\"", height_max="5'6\"")
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    widened_height = c.get("/api/search?limit=50")
_relaxed_h = widened_height.json().get("preferences", {}).get("relaxed") or []
_hstep = next((step for step in _relaxed_h if step.get("key") == "height"), {})
check("R52 a height band widens by two inches each side and says so in numbers",
      _hstep.get("key") == "height" and _hstep.get("stated") == [64, 66]
      and _hstep.get("widened_to") == [62, 68]
      and "SHORT" in ids(widened_height) and "TALL" not in ids(widened_height),
      (_relaxed_h, ids(widened_height)))
check("R53 the height step carries its own Telugu",
      (_hstep.get("detail_te") or "").startswith("ఎత్తు 64-66"),
      _hstep.get("detail_te"))
for _row in M.DB_USERS:
    _row["height"] = ""
M.DB_USERS.remove(_short)
M.DB_USERS.remove(_tall)
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# A widening the notice names must be in effect in the list it returns. The chain built
# every step after height from the age widening alone, so when the height step found
# nobody and a later step succeeded, the member was told "height 64-66 widened to 62-68"
# and received a list still filtered on 64-66. HA and HD fail the same two choices; HD
# differs only in being inside the widened band, so HD is returned exactly when the
# widening is carried forward.
for _row in M.DB_USERS:
    if _row.get("tsap_id") != "VIEW1":
        _row["height"] = "5.9"
_ha = member("HA", "Female", "Kamma", "Guntur", 26, "2026-12-17T09:00:00+00:00",
             education="B.Com")
_ha["height"] = "5.9"
_ha["marital_status"] = "Never Married"
_hd = member("HD", "Female", "Kamma", "Guntur", 26, "2026-12-18T09:00:00+00:00",
             education="B.Com")
_hd["height"] = "5.2"
_hd["marital_status"] = "Never Married"
M.DB_USERS.extend([_ha, _hd])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            height_min="5'4\"", height_max="5'6\"",
                                            marital_statuses=["Never Married"],
                                            educations=["B.Sc"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    carried = c.get("/api/search?limit=50")
_relaxed67 = [step.get("key") for step in
              (carried.json().get("preferences", {}).get("relaxed") or [])]
check("R67 a height widening the notice names is in effect in the list returned",
      _relaxed67 == ["height", "educations"] and set(ids(carried)) == {"HD"},
      (ids(carried), _relaxed67))
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") not in ("HA", "HD")]

# A one-sided band is a band: "5'4\" and above" was ignored unless BOTH ends were set,
# so that member's height choice was never relaxed and never named.
for _row in M.DB_USERS:
    if _row.get("tsap_id") != "VIEW1":
        _row["height"] = "5.0"
_os = member("OS", "Female", "Kamma", "Guntur", 26, "2026-12-19T09:00:00+00:00")
_os["height"] = "5.2"
M.DB_USERS.append(_os)
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            height_min="5'4\"")
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    one_sided = c.get("/api/search?limit=50")
_os_step = next((step for step in (one_sided.json().get("preferences", {}).get("relaxed") or [])
                 if step.get("key") == "height"), {})
check("R68 a one-sided height band relaxes too, and says which side moved",
      _os_step.get("sides") == "min" and _os_step.get("stated") == [64, 0]
      and _os_step.get("widened_to") == [62, 0] and ids(one_sided) == ["OS"]
      and (_os_step.get("detail_te") or "").startswith("ఎత్తు 64 అంగుళాల"),
      (_os_step, ids(one_sided)))
M.DB_USERS.remove(_os)
for _row in M.DB_USERS:
    _row["height"] = ""
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# The notice names the choices the member actually made and nothing else. The fixture
# carries a marital choice, because a fixture without one cannot tell a step that was
# skipped for the right reason from a step whose key is misspelled - which is how the
# marital step went missing for every member while this test stayed green.
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            castes=["Balija"], educations=["B.Sc"],
                                            marital_statuses=["Never Married"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    added_flags = c.get("/api/search?limit=50")
_relaxed54 = (added_flags.json().get("preferences", {}).get("relaxed") or [])
check("R54 a member is told only about the choices they actually made",
      [step.get("key") for step in _relaxed54]
      == ["caste", "educations"]
      and all("added" not in step for step in _relaxed54),
      _relaxed54)
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# A member who chose "never married" must have that choice named when it is the one
# given up. The step table spelled the key marital_status while the saved key is
# marital_statuses, so the step was skipped for every member and the gate was dropped
# at a later step under that later step's name: the member saw a divorced profile and
# a notice crediting her EDUCATION choice. Two candidates, each failing exactly one
# choice, is the smallest fixture where the wrong name can be seen.
_div = member("DIV", "Female", "Kamma", "Guntur", 26, "2026-12-14T09:00:00+00:00",
              education="B.Sc")
_div["marital_status"] = "Divorced"
_bcom = member("BCOM", "Female", "Kamma", "Guntur", 26, "2026-12-15T09:00:00+00:00",
               education="B.Com")
_bcom["marital_status"] = "Never Married"
M.DB_USERS.extend([_div, _bcom])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            marital_statuses=["Never Married"],
                                            marital_chosen=True,
                                            educations=["B.Sc"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    by_marital = c.get("/api/search?limit=50")
_relaxed65 = [step.get("key") for step in
              (by_marital.json().get("preferences", {}).get("relaxed") or [])]
check("R65 the marital choice is named when it is the one given up, and education is not blamed",
      ids(by_marital) == ["DIV"] and _relaxed65 == ["marital_status"],
      (ids(by_marital), _relaxed65))
check("R66 the marital step carries its own Telugu and its own numbers",
      next((step for step in (by_marital.json().get("preferences", {}).get("relaxed") or [])
            if step.get("key") == "marital_status"), {}).get("detail_te")
      == "వైవాహిక స్థితి ఎంపిక వర్తించలేదు",
      by_marital.json().get("preferences", {}).get("relaxed"))
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") not in ("DIV", "BCOM")]
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# A default the save route used to write is not a choice. Ten of the fourteen live rows
# carry marital_statuses ["Never Married"] because the save wrote it for members who
# never answered, and the gate then excluded divorced and widowed members from their own
# results. The exact default is unanswered unless the row says the member chose it.
_divorced = member("DIVW", "Female", "Kamma", "Guntur", 26, "2026-12-20T09:00:00+00:00")
_divorced["marital_status"] = "Divorced"
M.DB_USERS.append(_divorced)
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            marital_statuses=["Never Married"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    default_marital = c.get("/api/search?limit=50")
check("R69 a marital default the member never chose excludes nobody",
      "DIVW" in ids(default_marital)
      and (default_marital.json().get("preferences") or {}).get("widened") is False,
      (ids(default_marital), default_marital.json().get("preferences")))
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            marital_statuses=["Never Married"],
                                            marital_chosen=True)
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    chosen_marital = c.get("/api/search?limit=50")
check("R70 a marital choice the member did make still excludes",
      "DIVW" not in ids(chosen_marital)
      and (chosen_marital.json().get("preferences") or {}).get("widened") is False,
      (ids(chosen_marital), chosen_marital.json().get("preferences")))
M.DB_USERS.remove(_divorced)
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# The save route stops writing a preference the member did not save: a save that
# carries neither question leaves neither key behind, and a save that does carry one
# records it and records that the member chose it.
# Main added a session guard ahead of the member lookup on 2026-12-24: the route now
# asks main.token_from_request whether anyone is signed in before it reads the id, and
# hardening.require_owner asks hardening.token_from_request whose session it is. The
# fixture has to sign in at both names, or the save is refused before it runs.
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}), \
     patch("hardening.token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    saved = c.post("/api/profile/preferences",
                   json={"tsap_id": "VIEW1", "age_min": 24, "age_max": 27,
                         "castes": ["Kamma"]})
_saved_prefs = M.DB_USERS[0].get("partner_preferences") or {}
check("R71 a save that does not carry a question writes no answer to it",
      saved.status_code == 200 and "marital_statuses" not in _saved_prefs
      and "diet" not in _saved_prefs and "marital_chosen" not in _saved_prefs,
      (saved.status_code, sorted(_saved_prefs)))
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}), \
     patch("hardening.token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    saved_choice = c.post("/api/profile/preferences",
                          json={"tsap_id": "VIEW1", "marital_statuses": ["Never Married"],
                                "diet": "Any"})
_saved_choice = M.DB_USERS[0].get("partner_preferences") or {}
check("R72 a save that does carry the question records the answer and that it was chosen",
      saved_choice.status_code == 200
      and _saved_choice.get("marital_statuses") == ["Never Married"]
      and _saved_choice.get("marital_chosen") is True
      and _saved_choice.get("diet") == "Any",
      (saved_choice.status_code, _saved_choice))
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# The card has to explain the order. The explanation came from a legacy dict that
# nothing has written since the save route moved to partner_preferences, so every row
# arrived with no reasons while the order was computed from the member's real choices.
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    explained = c.get("/api/search?limit=50")
_rows_x = explained.json().get("results") or []
check("R55 every row explains the choices that ordered it",
      bool(_rows_x) and all(row.get("preference_checks") for row in _rows_x)
      and any(str(ch.get("key")) in {"castes", "caste", "age"} for ch in
              (_rows_x[0].get("preference_checks") or [])),
      [(row.get("tsap_id"), row.get("preference_checks")) for row in _rows_x[:2]])
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# Nobody inside the member's choices, and no relaxation helps: the honest answer is
# nobody. The route used to fall through to the UNGATED list here - everybody, with
# widened false and no notice - which is the preference system switched off silently.
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"],
                                            age_min=18, age_max=19)
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    nobody = c.get("/api/search?limit=50")
_nb = nobody.json()
check("R56 a list the choices empty is empty, not the ungated list",
      ids(nobody) == [] and (_nb.get("preferences") or {}).get("applied") is False
      and (_nb.get("preferences") or {}).get("widened") is False
      and (_nb.get("preferences") or {}).get("reason") == "no_profile_inside_saved_preferences",
      (ids(nobody), _nb.get("preferences")))
# The empty answer has to be actionable and true. It used to name the choice that
# excluded the most and a count from DROPPING that choice - a relaxation the chain does
# not perform for age, which widens the band by three years - so a member could take the
# offer and still see nobody. When every choice relaxed still returns nobody, which is
# the only way this branch is reached, the honest answer is that relaxing will not help.
check("R57 the empty answer says relaxing will not help instead of promising a number",
      (_nb.get("preferences") or {}).get("closest_relaxation", {}).get("advice")
      == "no_relaxation_helps"
      and "key" not in ((_nb.get("preferences") or {}).get("closest_relaxation") or {})
      and (_nb.get("preferences") or {}).get("closest_relaxation", {}).get("would_return") == 0,
      (_nb.get("preferences") or {}).get("closest_relaxation"))
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# A blank value is unknown, not a mismatch, in the ROUTE'S OWN FILTERS as well as in the
# gates: a member who never stated a field must not vanish because someone filtered on
# it. Three of the eleven filters are exercised here - income, height and diet - because
# they are the three that emptied a page outright.
_blank = member("BLANK1", "Female", "Kamma", "Guntur", 26, "2026-12-16T09:00:00+00:00")
# The fixture's default income is a stated 10 LPA, so an income filter passed on this
# member would prove nothing. Blank it: this member has stated no income at all.
_blank["salary"] = ""
M.DB_USERS.append(_blank)
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    sal_filter = c.get("/api/search?limit=50&salary_min=500000")
    ht_filter = c.get("/api/search?limit=50&height_max=170")
    diet_filter = c.get("/api/search?limit=50&diet=Vegetarian")
check("R58 a member with no income stated is not hidden by an income filter",
      "BLANK1" in ids(sal_filter), ids(sal_filter))
check("R59 a member with no height stated is not hidden by a height filter",
      "BLANK1" in ids(ht_filter), ids(ht_filter))
check("R60 a member with no diet stated is not hidden by a diet filter",
      "BLANK1" in ids(diet_filter), ids(diet_filter))
M.DB_USERS.remove(_blank)

# A height bound typed in centimetres is a height, not a bound of zero: "170" used to
# parse as unknown, and the route read the unknown as a real upper bound and emptied
# the page. A parse that fails must never silently become a filter.
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    cm_filter = c.get("/api/search?limit=50&height_max=170")
check("R61 a centimetre height bound filters instead of emptying the page",
      len(ids(cm_filter)) > 0, ids(cm_filter))

# The same rule for every filter the route applies to a field a member states, not only
# the three above: caste, sub_caste, district, state, education, marital_status,
# mother_tongue, family_type, diet, height, salary. One member states none of them and
# must survive all eleven; one member states the other value in each and must still be
# dropped by it, or the sweep would pass on a route whose filters had stopped filtering.
_ghost = member("BLANK2", "Female", "", "", 26, "2026-12-16T09:00:00+00:00")
_ghost.update({"caste": "", "sub_caste": "", "district": "", "state": "",
               "education": "", "marital_status": "", "mother_tongue": "",
               "family_type": "", "diet": "", "height": "", "salary": ""})
_stated = member("STATED1", "Female", "Kamma", "Guntur", 26, "2026-12-16T09:00:00+00:00")
_stated.update({"sub_caste": "Chowdary", "state": "Telangana", "education": "B.Sc",
                "marital_status": "Divorced", "mother_tongue": "Tamil",
                "family_type": "Joint", "diet": "Non-Vegetarian",
                "height": "150 cm", "salary": "3 LPA"})
M.DB_USERS.extend([_ghost, _stated])
_sweep_qs = ["caste=Reddy", "sub_caste=Balija", "district=Hyderabad", "state=Karnataka",
             "education=M.Tech", "marital_status=Never Married", "mother_tongue=Telugu",
             "family_type=Nuclear", "diet=Vegetarian", "height_max=140",
             "salary_min=2000000"]
_sweep = {}
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    _unfiltered = ids(c.get("/api/search?limit=50"))
    for _q in _sweep_qs:
        _sweep[_q] = ids(c.get(f"/api/search?limit=50&{_q}"))
check("R63 a member who stated none of the eleven filtered fields survives every one",
      "BLANK2" in _unfiltered and all("BLANK2" in _sweep[q] for q in _sweep_qs),
      {q: ("BLANK2" in _sweep[q]) for q in _sweep_qs})
check("R64 the same eleven filters still drop a member who stated the other value",
      all("STATED1" not in _sweep[q] for q in _sweep_qs),
      {q: ("STATED1" in _sweep[q]) for q in _sweep_qs})
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") not in ("BLANK2", "STATED1")]

# The stored band is brought up to date the same way every other preference route does
# it: a member who registered at 24 must not still filter 18-23 at 30.
_old_band = M._default_age_band(24, "Groom")
M.DB_USERS[0]["dob"] = "1996-01-01"
M.DB_USERS[0]["created_at"] = "2020-01-01T09:00:00+00:00"   # registered at 24, now 30
M.DB_USERS[0]["partner_preferences"] = {"age_min": _old_band[0], "age_max": _old_band[1],
                                        "saved_at": "2024-01-01T09:00:00+00:00"}
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
    _aged_resp = c.get("/api/search?limit=50")
aged = _aged_resp.json()
_band = (aged.get("preferences") or {})
# With the band brought up to date (24-29) the three Kamma women at 25 and 26 are
# inside it and nothing needs widening. With the band left at the registration value
# (18-23) nobody would be inside it and the route would have widened instead.
check("R62 the search uses the up-to-date age band, not the one written at registration",
      set(ids(_aged_resp)) == {"IN001", "EDU1", "EDU2"}
      and _band.get("applied") is True and _band.get("widened") is False,
      (ids(_aged_resp), _band))
M.DB_USERS[0].pop("dob", None)
M.DB_USERS[0]["created_at"] = "2026-12-01T09:00:00+00:00"
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])

# Membership must not depend on the sort. Until this was fixed the whole preferences
# block sat behind `elif not score_requested`, so a member who switched to the score
# sort was shown profiles their age, community and marital choices exclude: two sorts
# of one page, two populations. A sort may change ORDER; it may never change WHO.
M.DB_USERS[0]["partner_preferences"] = dict(VIEWER["partner_preferences"])
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
try:
    with patch.object(M, "token_from_request", lambda request: {"tsap_id": "VIEW1"}):
        by_new = c.get("/api/search?limit=50&sort=new")
        by_score = c.get("/api/search?limit=50&sort=score")
    check("R29 the gates hold on every sort, not only the default one",
          sorted(ids(by_new)) == sorted(ids(by_score)) == ["EDU1", "EDU2", "IN001"]
          and set(ids(by_score)) < ALL_OTHERS,
          (sorted(ids(by_new)), sorted(ids(by_score))))
finally:
    os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)

print(f"\nSEARCH PREFERENCES: {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

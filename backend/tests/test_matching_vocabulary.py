"""Matching v2: preferences are read by what a label means, not by its text.

The site writes the same fact in more than one vocabulary. The preference form
offers "Software / IT Professional" while a profile says "Software Engineer", a
qualification is "B.Tech / B.E." on one screen and "B.Tech" on another, and a
state is "TS" in one place and "Telangana" in another. Comparing those as raw
strings turned correct matches into misses, silently.
"""
import pytest

import match_fit as MF
import models


# ------------------------------------------------------------------- jobs
def test_profile_job_meets_the_preference_label_for_the_same_job():
    assert MF._check("jobs", {"jobs": ["Software / IT Professional"]}, {"job": "Software Engineer"}) == "met"
    assert MF._check("jobs", {"jobs": ["Software / IT Professional"]}, {"job": "Data Scientist / AI Engineer"}) == "met"
    assert MF._check("jobs", {"jobs": ["Teacher / Lecturer / Professor"]}, {"job": "Lecturer / Assistant Professor"}) == "met"
    assert MF._check("jobs", {"jobs": ["Doctor / Medical / Healthcare"]}, {"job": "Dentist"}) == "met"


def test_a_different_job_still_differs():
    assert MF._check("jobs", {"jobs": ["Software / IT Professional"]}, {"job": "Civil Engineer / Builder"}) == "differs"
    assert MF._check("jobs", {"jobs": ["Bank Officer / PO / Manager"]}, {"job": "Software Engineer"}) == "differs"


def test_nursing_is_not_medicine():
    # A member who asked for doctors is not shown a nurse: the label leads with
    # Doctor, and a narrower list costs fewer matches than a broken promise.
    for wanted in ("Doctor / Medical / Healthcare", "Doctor / Surgeon / Medical Specialist"):
        assert MF._check("jobs", {"jobs": [wanted]}, {"job": "Staff Nurse / Healthcare"}) == "differs"


def test_government_preference_covers_bank_officers_and_civil_services():
    wanted = {"jobs": ["Govt Employee / PSU / Bank"]}
    for job in ("Bank Officer / PO / Manager", "Govt Employee (Central / State)", "IAS / IPS / Group 1 Officer"):
        assert MF._check("jobs", wanted, {"job": job}) == "met"


def test_unknown_job_title_is_never_a_miss():
    # "We did not recognise the title" must never cost a member a match.
    assert MF._check("jobs", {"jobs": ["Software / IT Professional"]}, {"job": "Astronaut"}) == "unknown"
    assert MF._check("jobs", {"jobs": ["Software / IT Professional"]}, {"job": ""}) == "unknown"


def test_wildcards_count_nothing_and_exclude_nobody():
    for wildcard in ("Any Working Professional", "Any (Working or Homemaker)", "NRI / Working Abroad"):
        assert MF._check("jobs", {"jobs": [wildcard]}, {"job": "Software Engineer"}) is None
        assert MF._check("jobs", {"jobs": [wildcard, "Software / IT Professional"]}, {"job": "Software Engineer"}) == "met"


def test_preference_builder_defaults_still_match():
    # _generate_default_preferences writes these shorter labels; a vocabulary
    # layer that only knew the form's labels would quietly stop matching them.
    wanted = {"jobs": ["Software / IT Professional", "Govt Employee / PSU", "Doctor / Medical",
                       "Banking / Finance", "Private Firm", "Any Working"]}
    for job in ("Software Engineer", "Govt Employee (Central / State)", "Doctor / Physician",
                "Financial Analyst / Auditor", "HR / Marketing / Sales Manager"):
        assert MF._check("jobs", wanted, {"job": job}) == "met"


# -------------------------------------------------------------- education
def test_a_higher_qualification_meets_a_lower_preference():
    assert MF._check("educations", {"educations": ["B.Tech / B.E."]}, {"education": "M.Tech / M.E."}) == "met"
    assert MF._check("educations", {"educations": ["Degree / Post Graduate"]}, {"education": "MBBS"}) == "met"


def test_a_lower_qualification_still_differs():
    assert MF._check("educations", {"educations": ["M.Tech / M.E."]}, {"education": "B.Tech / B.E."}) == "differs"


def test_label_variants_of_one_qualification_match():
    assert models.education_level("B.Tech") == models.education_level("B.Tech / B.E.")
    assert models.education_level("MBA") == models.education_level("MBA / PGDM")


def test_unknown_qualification_is_never_a_miss():
    assert MF._check("educations", {"educations": ["B.Tech / B.E."]}, {"education": "Astronaut training"}) == "unknown"


# ----------------------------------------------------------------- states
@pytest.mark.parametrize("listed", ["TS", "Telangana", "తెలంగాణ", "telangana state"])
def test_state_label_means_the_same_state(listed):
    assert MF._check("states", {"states": ["TS"]}, {"state": listed}) == "met"


def test_other_state_differs():
    assert MF._check("states", {"states": ["TS"]}, {"state": "AP"}) == "differs"
    assert MF._check("states", {"states": ["TS", "AP"]}, {"state": "ఆంధ్రప్రదేశ్"}) == "met"


# --------------------------------------------------------------- religion
def test_religion_gate_reads_both_languages():
    prefs = {"jobs": ["Software / IT Professional"]}
    assert MF.evaluate_fit(prefs, {"religion": "హిందూ", "job": "Software Engineer"}, viewer_religion="Hindu")["eligible"]
    assert not MF.evaluate_fit(prefs, {"religion": "Muslim", "job": "Software Engineer"}, viewer_religion="Hindu")["eligible"]
    assert not MF.evaluate_fit(prefs, {"religion": "Hindu", "job": "Software Engineer"}, viewer_religion="")["eligible"]


def test_hindu_only_fields_are_never_read_for_another_religion():
    prefs = dict({"stars": ["Rohini"], "rasis": ["Vrushabham"]}, jobs=["Software / IT Professional"])
    out = MF.evaluate_fit(prefs, {"religion": "Muslim", "star": "Rohini", "rasi": "Vrushabham",
                                  "job": "Software Engineer"},
                          viewer_religion="Muslim", confirmed=["stars", "rasis", "jobs"])
    assert [c["key"] for c in out["checks"]] == ["jobs"]


# ------------------------------------------------------------- vocabulary
def test_job_families_are_identifiers_not_labels():
    # The mapping is keyed by internal identifiers so a copy pass can rewrite
    # every label without changing a match.
    assert models.JOB_FAMILIES
    for family in models.JOB_FAMILIES:
        assert family == family.lower() and family.replace("_", "").isalpha(), family
    for label, families in models._JOB_LABELS.items():
        assert families, label
        assert set(families) <= models.JOB_FAMILIES, (label, families)


def test_rewriting_a_label_changes_no_match(monkeypatch):
    assert MF._check("jobs", {"jobs": ["Software / IT Professional"]}, {"job": "Software Engineer"}) == "met"
    rewritten = dict(models._JOB_LABELS_NORM)
    rewritten[models._vocab_text("Software Professional (IT)")] = models._JOB_LABELS_NORM["software it professional"]
    monkeypatch.setattr(models, "_JOB_LABELS_NORM", rewritten)
    assert MF._check("jobs", {"jobs": ["Software Professional (IT)"]}, {"job": "Software Engineer"}) == "met"

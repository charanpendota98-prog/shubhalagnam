"""Two functions decide eligibility, and they must move together.

1. ``match_fit.verdict`` / ``match_fit._gate`` — the engine (Best fit, and every
   matches route once MANA_VIVAHA_MATCH_FIT_ENABLED is on).
2. ``main._evaluate_partner_preferences_match`` — the older filter that the
   member-facing matches routes have always used.

They disagreed about a candidate who left the community blank: the engine
reports it as hidden-because-not-listed when community is a must-have, the
older filter passed it silently. Same lenient outcome, different reporting, so
a member could be told "2 hidden because they have not listed this" while the
list showed them anyway. And the older filter never applied the religion-first
rule at all, so a Hindu member's list could carry a Muslim profile that left
community blank.

These tests pin both paths on the same matrix. Change either one and this file
fails, which is the point: whoever edits one sees the other in the same test.
The flag decides which rule is in force; the flag-off expectations below are
the behaviour the site has today, kept deliberately so a release cannot change
what a member sees without the operator turning the flag on.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main as M
import match_fit as MF

VIEWER = {"tsap_id": "ME", "gender": "Groom", "religion": "Hindu"}
PREFS = {"age_min": 24, "age_max": 32, "castes": ["Kamma"], "caste_no_bar": False,
         "marital_statuses": ["Never Married"], "districts": ["Hyderabad"]}


def bride(tsap_id="B1", **kw):
    base = {"tsap_id": tsap_id, "gender": "Bride", "religion": "Hindu", "age": 27,
            "caste": "Kamma", "marital_status": "Never Married", "district": "Hyderabad",
            "created_at": "2026-12-01T00:00:00"}
    base.update(kw)
    return base


CASES = {
    "listed_community": bride(),
    "blank_community": bride("B2", caste=""),
    "other_community": bride("B3", caste="Reddy"),
    "other_religion_blank_community": bride("B4", religion="Muslim", caste=""),
    "outside_age": bride("B5", age=45),
    "different_marital_status": bride("B6", marital_status="Divorced"),
}

# The behaviour the live site has today (flag off). other_religion_blank_community
# is True: the older filter has no religion rule, and that is the defect this
# branch fixes behind the flag, not silently.
FLAG_OFF = {
    "listed_community": True,
    "blank_community": True,
    "other_community": False,
    "other_religion_blank_community": True,
    "outside_age": False,
    "different_marital_status": False,
}


@pytest.fixture
def flag(monkeypatch):
    def set_flag(on):
        if on:
            monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "1")
        else:
            monkeypatch.delenv("MANA_VIVAHA_MATCH_FIT_ENABLED", raising=False)
    return set_flag


@pytest.mark.parametrize("name", sorted(CASES))
def test_flag_off_keeps_todays_verdict_for_every_case(name, flag):
    flag(False)
    verdict, _checks = M._evaluate_partner_preferences_match(VIEWER, PREFS, CASES[name])
    assert verdict is FLAG_OFF[name]


@pytest.mark.parametrize("name", sorted(CASES))
def test_flag_on_makes_the_engine_the_only_decider(name, flag):
    """With the flag on the two paths cannot disagree, case by case."""
    flag(True)
    legacy, _checks = M._evaluate_partner_preferences_match(VIEWER, PREFS, CASES[name])
    engine = MF.verdict(VIEWER, PREFS, CASES[name])["eligible"]
    assert legacy is engine


def test_flag_on_applies_religion_first_on_the_older_path(flag):
    """The one member-visible change: another religion's profile is not a match.

    A Muslim candidate who left community blank passed the older filter, so a
    Hindu member's matches could contain her. With the flag on she is not a
    match, because the engine decides and the engine is religion-first."""
    flag(False)
    assert M._evaluate_partner_preferences_match(
        VIEWER, PREFS, CASES["other_religion_blank_community"])[0] is True
    flag(True)
    assert M._evaluate_partner_preferences_match(
        VIEWER, PREFS, CASES["other_religion_blank_community"])[0] is False
    assert MF.verdict(VIEWER, PREFS, CASES["other_religion_blank_community"])["reason"] == "religion"


def test_flag_on_honours_a_must_have_on_both_paths(flag):
    """A must-have community hides a blank one, and the engine says which field."""
    prefs = dict(PREFS, must_have=["castes"])
    flag(True)
    legacy, _checks = M._evaluate_partner_preferences_match(VIEWER, prefs, CASES["blank_community"])
    engine = MF.verdict(VIEWER, prefs, CASES["blank_community"])
    assert legacy is False and engine["eligible"] is False
    assert engine["hidden_not_listed"] == ["castes"]


def test_flag_on_never_reports_a_hard_gate_failure_as_unlisted(flag):
    """Only a must-have miss is "hidden, and countable". Age and community misses
    are not, because showing unlisted profiles would not reveal them either."""
    prefs = dict(PREFS, must_have=["castes"])
    flag(True)
    outside_age = MF.verdict(VIEWER, prefs, CASES["outside_age"])
    assert outside_age["eligible"] is False and outside_age["hidden_not_listed"] == []
    assert outside_age["reason"] == "age"

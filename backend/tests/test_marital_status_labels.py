"""Matching v1: marital status is compared by what a label means, not by its letters.

Registration stores "Pelli Kaledu" (or Telugu) for a first marriage while the
partner-preference form stores "Never Married". The old gate compared the raw
strings, so a member who left the default preferences saw no first-marriage
candidates at all - the list looked empty, not broken.
"""
import ast
import os
from pathlib import Path

import pytest

import match_fit as MF
import models
import quality as QUALITY
from community_catalog import canonical_community

SRC = Path(__file__).resolve().parents[1] / "main.py"


@pytest.mark.parametrize("label,expected", [
    ("Never Married", "never_married"),
    ("Pelli Kaledu", "never_married"),
    ("pelli kaledu / first marriage", "never_married"),
    ("Unmarried", "never_married"),
    ("పెళ్లి కాలేదు", "never_married"),
    ("Divorced", "divorced"),
    ("విడాకులు పొందినవారు", "divorced"),
    ("Awaiting Divorce", "awaiting_divorce"),
    ("Separated", "separated"),
    ("Widow", "widowed"),
    ("Widower", "widowed"),
    ("వితంతువు", "widowed"),
    ("", ""),
    (None, ""),
    ("Prefer not to say", ""),
])
def test_label_classes(label, expected):
    assert models.marital_status_class(label) == expected


@pytest.mark.parametrize("candidate,wanted,expected", [
    ("Pelli Kaledu", ["Never Married"], True),
    ("Never Married", ["Pelli Kaledu"], True),
    ("పెళ్లి కాలేదు", ["Never Married", "Divorced"], True),
    ("Widower", ["Widow"], True),
    ("Divorced", ["Never Married"], False),
    ("Divorced", ["Awaiting Divorce"], False),
    ("Awaiting Divorce", ["Divorced"], False),
    ("Separated", ["Divorced"], False),
    ("Pelli Kaledu", [], False),
    ("", ["Never Married"], False),
    # A label the site does not recognise is still compared literally.
    ("Prefer not to say", ["Prefer not to say"], True),
])
def test_label_matching(candidate, wanted, expected):
    assert models.marital_status_matches(candidate, wanted) is expected


PREFS = {"age_min": 22, "age_max": 35, "castes": ["Kamma"],
         "marital_statuses": ["Never Married"], "educations": ["B.Tech"]}


def test_fit_engine_keeps_a_first_marriage_candidate():
    """The regression that made the best-fit list empty: same state, different words."""
    candidate = {"religion": "Hindu", "age": 28, "caste": "Kamma",
                 "marital_status": "Pelli Kaledu", "education": "B.Tech",
                 "created_at": "2026-12-01T00:00:00"}
    fit = MF.evaluate_fit(PREFS, candidate, viewer_religion="Hindu", confirmed=["educations"])
    assert fit["eligible"] is True
    assert fit["matched"] == 1


def test_fit_engine_still_hides_a_different_state():
    candidate = {"religion": "Hindu", "age": 28, "caste": "Kamma",
                 "marital_status": "Divorced", "education": "B.Tech"}
    fit = MF.evaluate_fit(PREFS, candidate, viewer_religion="Hindu", confirmed=["educations"])
    assert fit["eligible"] is False


@pytest.mark.parametrize("religion", ["Muslim", "Christian"])
def test_religion_first_never_scores_hindu_only_fields(religion):
    """A Muslim or Christian member never scores on a Hindu-only field."""
    prefs = dict(PREFS, stars=["Rohini"], rasis=["Mesha"], gothram_exclude=True, dosham="Yes",
                 educations=["B.Tech"])
    candidate = {"religion": religion, "age": 28, "caste": "Kamma", "marital_status": "Pelli Kaledu",
                 "education": "B.Tech", "star": "Rohini", "rasi": "Mesha", "gothram": "Kashyapa",
                 "dosham": "Yes"}
    fit = MF.evaluate_fit(prefs, candidate, viewer_religion=religion,
                          confirmed=["stars", "rasis", "gothram_exclude", "dosham", "educations"])
    keys = {check["key"] for check in fit["checks"]}
    assert not keys & {"stars", "rasis", "gothram_exclude", "dosham"}
    assert keys == {"educations"}
    assert fit["matched"] == 1
    assert fit["show_count"] is False          # only one counted choice exists for them


def test_a_different_religion_is_never_eligible():
    candidate = {"religion": "Muslim", "age": 28, "caste": "Kamma", "marital_status": "Never Married"}
    fit = MF.evaluate_fit(PREFS, candidate, viewer_religion="Hindu", confirmed=["educations"])
    assert fit["eligible"] is False


def _main_gate():
    """main.py's own eligibility gate, compiled without importing the whole app."""
    tree = ast.parse(SRC.read_text())
    names = {"_evaluate_partner_preferences_match", "_has_overlap", "_clean_str"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert {n.name for n in nodes} == names, "main.py moved these functions; update this test"
    scope = {"re": __import__("re"), "QUALITY": QUALITY, "List": list, "Dict": dict,
             "marital_status_matches": models.marital_status_matches,
             "safety": type("S", (), {"is_blocked": staticmethod(lambda *a: False)}),
             # The gate now asks whether the engine is on before it decides, so
             # the hand-built scope has to answer that question too. Off here:
             # this test is about the labels the legacy gate uses.
             "_match_fit_enabled": lambda: False,
             "_MF": __import__("match_fit"),
             # _has_overlap compares on the surviving label, so the gate asks the catalogue
             # which spelling survives. The real function, not a stub: it is a pure lookup,
             # and a stub here would let the two spellings stop matching without this test
             # noticing - which is the whole behaviour the gate is being tested for.
             "canonical_community": canonical_community,
             "DB_BLOCKS": []}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SRC), "exec"), scope)
    return scope["_evaluate_partner_preferences_match"]


def test_preferences_route_gate_uses_the_same_labels():
    gate = _main_gate()
    viewer = {"tsap_id": "ME", "gender": "Groom"}
    prefs = {"age_min": 22, "age_max": 35, "marital_statuses": ["Never Married"]}
    ok, _checks = gate(viewer, prefs, {"tsap_id": "MV2", "gender": "Bride", "age": 27,
                                       "marital_status": "Pelli Kaledu"})
    assert ok is True
    ok, _checks = gate(viewer, prefs, {"tsap_id": "MV3", "gender": "Bride", "age": 27,
                                       "marital_status": "Divorced"})
    assert ok is False

"""A must-have choice that no candidate can satisfy must not save silently.

Marking a field must-have hides every profile that has not listed it. On a site
where no profile has listed it yet, that empties the member's matches, and the
member only finds out after saving and reloading. The save route refuses.
"""
import pytest
from fastapi import HTTPException

import main as M


def _profile(tsap_id, gender="Bride", religion="Hindu", **fields):
    base = {"tsap_id": tsap_id, "gender": gender, "religion": religion,
            "is_banned": False, "is_approved": True}
    base.update(fields)
    return base


@pytest.fixture
def site(monkeypatch):
    """A viewer and a small pool, with the pool edited per test."""
    users = [
        _profile("ME", gender="Groom"),
        _profile("B1", age=26),
        _profile("B2", age=29),
    ]
    monkeypatch.setattr(M, "DB_USERS", users, raising=False)
    monkeypatch.setattr(M, "DB_BLOCKS", [], raising=False)
    return users


def test_community_must_have_is_refused_when_nobody_has_a_community(site):
    # No profile in the pool carries a community, which is the live shape.
    assert M._must_have_that_matches_nobody({"tsap_id": "ME", "gender": "Groom", "religion": "Hindu"},
                                            ["castes"]) == "castes"


def test_age_must_have_is_allowed_when_profiles_have_ages(site):
    assert M._must_have_that_matches_nobody({"tsap_id": "ME", "gender": "Groom", "religion": "Hindu"},
                                            ["age"]) == ""


def test_marital_must_have_is_refused_when_nobody_has_a_marital_status(site):
    assert M._must_have_that_matches_nobody({"tsap_id": "ME", "gender": "Groom", "religion": "Hindu"},
                                            ["marital_statuses"]) == "marital_statuses"


def test_the_guard_does_not_fire_when_a_single_profile_has_the_field(site):
    site[1]["caste"] = "Kamma"
    assert M._must_have_that_matches_nobody({"tsap_id": "ME", "gender": "Groom", "religion": "Hindu"},
                                            ["castes"]) == ""


def test_the_pool_ignores_the_members_own_filters(site):
    # A candidate outside the member's age band still counts: the question is
    # whether the field can ever be satisfied, not who satisfies it today.
    site[1]["age"] = 55
    assert M._candidates_with_field({"tsap_id": "ME", "gender": "Groom", "religion": "Hindu"}, "age") == 2


def test_the_pool_is_opposite_gender_and_same_religion_only(site):
    site.append(_profile("B3", religion="Muslim", caste="Muslim"))
    site.append(_profile("G1", gender="Groom", caste="Kamma"))
    viewer = {"tsap_id": "ME", "gender": "Groom", "religion": "Hindu"}
    assert M._candidates_with_field(viewer, "caste") == 0     # the only caste is on a groom and a Muslim


def test_the_save_route_answers_409_with_the_field_named(site):
    source = open(__import__("pathlib").Path(M.__file__)).read()
    import ast
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name == "save_partner_preferences")
    node.decorator_list = []
    user = {"tsap_id": "ME", "religion": "Hindu", "gender": "Groom"}
    scope = {
        "datetime": __import__("datetime").datetime, "Request": object,
        "HTTPException": HTTPException, "_find_user": lambda ident: user,
        "require_owner": lambda *a: None,
        "_require_session_before_lookup": lambda *a, **k: None,
        "DBSTORE": __import__("types").SimpleNamespace(save=lambda *a, **k: True, snapshot=lambda *a: {}),
        "DB_USERS": site, "DB_INTERESTS": [], "DB_PAYMENTS": [], "DB_OTPS": {},
        "VERIFIED_PHONES": set(), "DB_VIEWS": [], "DB_SAVES": [], "DB_DIGEST": [],
        "DB_REPORTS": [], "DB_BLOCKS": [],
        "_evaluate_partner_preferences_match": lambda user, prefs, c: (False, {}),
        "safe_user": lambda u: dict(u),
        "_must_have_that_matches_nobody": M._must_have_that_matches_nobody,
        "_MF": __import__("match_fit"),
        "_match_fit_enabled": lambda: False,
    }
    scope['_preference_choice_effects'] = lambda user, prefs: []
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(M.__file__), "exec"), scope)
    endpoint = scope["save_partner_preferences"]
    with pytest.raises(HTTPException) as caught:
        endpoint({"tsap_id": "ME", "must_have": ["castes"], "castes": ["Kamma"]}, None)
    assert caught.value.status_code == 409
    assert caught.value.detail["code"] == "must_have_castes_matches_nobody"
    assert caught.value.detail["field"] == "castes"


def test_both_eligibility_paths_treat_a_missing_community_the_same_way():
    """Two implementations decide eligibility, and they must move together.

    1. match_fit._gate (the Best fit path): a missing community passes the gate,
       but when community is a must-have it is reported as hidden-because-not-
       listed, which is why the save route refuses that combination.
    2. main._evaluate_partner_preferences_match (the older matches routes at
       ~4876, ~5045 and ~5078): a missing community passes silently, with no
       report.

    Same lenient outcome, different reporting. Pin both, so whoever changes one
    sees the other in the same test. A missing value is missing data, not a
    different answer, and hiding people for it is how a small site shows nobody.
    """
    import match_fit as MF

    viewer = {"tsap_id": "ME", "gender": "Groom", "religion": "Hindu"}
    prefs = {"age_min": 24, "age_max": 32, "castes": ["Kamma"], "caste_no_bar": False,
             "marital_statuses": ["Never Married"], "districts": ["Hyderabad"]}
    silent = {"tsap_id": "B1", "gender": "Bride", "religion": "Hindu", "age": 27,
              "caste": "", "district": "Hyderabad", "marital_status": "Pelli Kaledu"}
    other = dict(silent, tsap_id="B2", caste="Reddy")

    # 1. the Best fit gate
    fit = MF.evaluate_fit(prefs, silent, viewer_religion="Hindu", confirmed=["districts"])
    assert fit["eligible"] is True
    reported = MF.evaluate_fit(prefs, silent, viewer_religion="Hindu", confirmed=["districts"],
                               must_have=["castes"])
    assert reported["eligible"] is False and reported["hidden_not_listed"] == ["castes"]
    assert MF.evaluate_fit(prefs, other, viewer_religion="Hindu", confirmed=["districts"])["eligible"] is False

    # 2. the older route filter
    assert M._evaluate_partner_preferences_match(viewer, prefs, silent)[0] is True
    assert M._evaluate_partner_preferences_match(viewer, prefs, other)[0] is False

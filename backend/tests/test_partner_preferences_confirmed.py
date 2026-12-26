"""Matching v3 PR2: confirmed-choice and must-have storage on the save route.
Stored only; an old client must not wipe or auto-confirm anything."""
import ast
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException


def _endpoint(religion="Hindu", prefs=None):
    source = Path(__file__).resolve().parents[1] / "main.py"
    node = next(n for n in ast.parse(source.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == "save_partner_preferences")
    node.decorator_list = []
    user = {"tsap_id": "FICTIONAL", "religion": religion}
    if prefs is not None:
        user["partner_preferences"] = prefs
    saves = []
    scope = {"datetime": datetime, "Request": object, "HTTPException": HTTPException,
             "_find_user": lambda ident: user, "require_owner": lambda *a: None,
             "_require_session_before_lookup": lambda *a, **k: None,
             "_match_fit_enabled": lambda: False, "_MF": __import__("match_fit"),
             "DBSTORE": SimpleNamespace(save=lambda *a, **k: saves.append(k) or True,
                                        snapshot=lambda *a: {}),
             "DB_USERS": [], "DB_INTERESTS": [], "DB_PAYMENTS": [], "DB_OTPS": {},
             "VERIFIED_PHONES": set(), "DB_VIEWS": [], "DB_SAVES": [], "DB_DIGEST": [],
             "DB_REPORTS": [], "DB_BLOCKS": [],
             # The must-have guard has its own tests; here it must stay quiet.
             "_must_have_that_matches_nobody": lambda user, keys: "",
             "_evaluate_partner_preferences_match": lambda user, prefs, c: (False, {}),
             "safe_user": lambda u: dict(u)}
    scope['_preference_choice_effects'] = lambda user, prefs: []
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), "exec"), scope)
    return scope["save_partner_preferences"], user, saves


def save(fn, **kw):
    return fn({"tsap_id": "FICTIONAL", **kw}, None)


def test_old_client_payload_stores_empty_lists_and_confirms_nothing():
    fn, user, _ = _endpoint()
    assert save(fn, age_min=25, age_max=30, diet="Vegetarian", districts=["Hyderabad"])["success"]
    p = user["partner_preferences"]
    assert p["confirmed"] == ["districts", "diet", "age"] and p["must_have"] == []


def test_valid_lists_are_stored_deduped_in_order():
    fn, user, _ = _endpoint()
    save(fn, confirmed=["diet", "districts", "diet"], must_have=["age", "castes", "age"])
    p = user["partner_preferences"]
    assert p["confirmed"] == ["diet", "districts"]
    assert p["must_have"] == ["age", "castes"]


def test_absent_lists_keep_what_is_stored():
    fn, user, _ = _endpoint()
    save(fn, confirmed=["diet"], must_have=["marital_statuses"])
    save(fn, age_min=22, age_max=33)             # old client re-posting the form
    p = user["partner_preferences"]
    assert p["confirmed"] == ["diet", "age"] and p["must_have"] == ["marital_statuses"]
    save(fn, confirmed=[], must_have=[])         # explicit clear still works
    assert user["partner_preferences"]["confirmed"] == []


@pytest.mark.parametrize("field,value", [
    ("confirmed", ["nope"]), ("confirmed", "diet"), ("confirmed", [5]), ("confirmed", [None]),
    ("confirmed", {"diet": 1}), ("confirmed", ["diet"] * 40),
    ("must_have", ["districts"]), ("must_have", ["diet"]), ("must_have", ["bogus"]),
    ("must_have", "age"), ("must_have", [["age"]]),
    ("confirmed", None), ("must_have", None),
])
def test_bad_lists_are_400_and_change_nothing(field, value):
    old = {"age_min": 25, "age_max": 35, "confirmed": ["diet"], "must_have": []}
    fn, user, saves = _endpoint(prefs=old)
    with pytest.raises(HTTPException) as exc:
        save(fn, **{field: value})
    assert exc.value.status_code == 400
    assert user["partner_preferences"] is old and saves == []


@pytest.mark.parametrize("religion", ["Muslim", "Christian", "", None])
def test_hindu_only_choices_rejected_for_other_religions(religion):
    fn, user, saves = _endpoint(religion=religion)
    for key in ("stars", "rasis", "gothram_exclude", "dosham"):
        with pytest.raises(HTTPException) as exc:
            save(fn, confirmed=["diet", key])
        assert exc.value.status_code == 400
    assert saves == [] and "partner_preferences" not in user


def test_hindu_only_choices_accepted_for_hindu():
    fn, user, _ = _endpoint(religion="Hindu")
    save(fn, confirmed=["stars", "rasis", "gothram_exclude", "dosham"])
    assert user["partner_preferences"]["confirmed"] == ["stars", "rasis", "gothram_exclude", "dosham"]


def test_religion_change_drops_stored_hindu_only_confirmations():
    fn, user, _ = _endpoint(religion="Hindu")
    save(fn, confirmed=["diet", "stars", "dosham"])
    user["religion"] = "Christian"               # profile edit changed religion
    save(fn, age_min=22, age_max=30)             # any later save, lists absent
    p = user["partner_preferences"]
    assert p["confirmed"] == ["diet", "age"]
    assert "stars" not in p["confirmed"] and "dosham" not in p["confirmed"]


def test_existing_fields_unchanged_by_the_new_keys():
    fn, user, _ = _endpoint()
    save(fn, age_min=27, age_max=31, castes=["Kamma"], diet="Vegetarian", confirmed=["diet"])
    p = user["partner_preferences"]
    assert (p["age_min"], p["age_max"], p["castes"], p["diet"]) == (27, 31, ["Kamma"], "Vegetarian")
    assert user["exp_filters"]["ageMin"] == 27


def test_new_choice_lists_survive_a_save_that_omits_them():
    fn, user, _ = _endpoint()
    save(fn, mother_tongues=["Telugu"], family_types=["Joint"])
    save(fn, age_min=22, age_max=33)             # client that does not know the new fields
    p = user["partner_preferences"]
    assert p["mother_tongues"] == ["Telugu"] and p["family_types"] == ["Joint"]
    save(fn, mother_tongues=[], family_types=[])  # explicit clear still works
    p = user["partner_preferences"]
    assert p["mother_tongues"] == [] and p["family_types"] == []


def test_new_choice_lists_cap_matches_profile_fields_and_reject_non_lists():
    fn, user, _ = _endpoint()
    save(fn, mother_tongues=["x" * 80, " ", "Tamil"] + ["a%d" % i for i in range(20)])
    got = user["partner_preferences"]["mother_tongues"]
    assert got[0] == "x" * 60 and len(got) <= 10 and " " not in got
    with pytest.raises(HTTPException) as exc:
        save(fn, family_types="Joint")
    assert exc.value.status_code == 400


def test_resending_stored_hindu_only_keys_after_religion_change_is_dropped_not_400():
    fn, user, _ = _endpoint(religion="Hindu")
    save(fn, confirmed=["diet", "stars", "dosham"])
    user["religion"] = "Christian"
    save(fn, confirmed=["diet", "stars", "dosham", "mother_tongues"])   # confirm panel re-sends what it loaded
    assert user["partner_preferences"]["confirmed"] == ["diet", "mother_tongues"]
    # a key that was never stored is still rejected
    with pytest.raises(HTTPException) as exc:
        save(fn, confirmed=["diet", "rasis"])
    assert exc.value.status_code == 400

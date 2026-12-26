"""The contract a member's matches list must keep. Written before the fix.

Each test states a promise the site makes to a member who saves preferences.
They are written against the two functions that actually decide what a member
sees:

  * ``main.save_partner_preferences`` - what the member's choices become when
    saved (it writes the flattened ``exp_filters`` copy the ranker reads).
  * ``topmatch.score_match_v2`` / ``topmatch.find_top_matches_v2`` - the facts
    printed on a card, and the order of the list.

Every test here is expected to FAIL on main before the matching v2 work and to
pass after it. The ones that already pass are guards against regressing
behaviour that is correct today; they say so in their docstring.
"""
import ast
import os
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main as M
import topmatch


@pytest.fixture(autouse=True)
def engine_on(monkeypatch):
    """These tests describe matching v2, which is what the flag turns on."""
    monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "1")


def _save(user, payload):
    """Run the real save route against one member, returning the saved member.

    The route is exec'd with the stubs it needs, the way the other preference
    tests in this directory do it, so the test exercises the shipping code
    rather than a copy of it.
    """
    source = Path(M.__file__).read_text()
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name == "save_partner_preferences")
    node.decorator_list = []
    scope = {
        "datetime": datetime, "Request": object, "HTTPException": HTTPException,
        "_find_user": lambda ident: user, "require_owner": lambda *a: None,
        "_require_session_before_lookup": lambda *a, **k: None,
        "DBSTORE": SimpleNamespace(save=lambda *a, **k: True, snapshot=lambda *a: {}),
        "DB_USERS": [user], "DB_INTERESTS": [], "DB_PAYMENTS": [], "DB_OTPS": {},
        "VERIFIED_PHONES": set(), "DB_VIEWS": [], "DB_SAVES": [], "DB_DIGEST": [],
        "DB_REPORTS": [], "DB_BLOCKS": [],
        "_evaluate_partner_preferences_match": lambda u, p, c: (False, {}),
        "safe_user": lambda u: dict(u),
        "_must_have_that_matches_nobody": lambda u, keys: "",
        "_MF": __import__("match_fit"),
        "_match_fit_enabled": lambda: False,
    }
    scope['_preference_choice_effects'] = lambda user, prefs: []
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(M.__file__), "exec"), scope)
    scope["save_partner_preferences"](payload, None)
    return user


def member(tsap_id="ME", **kw):
    base = {"tsap_id": tsap_id, "gender": "Groom", "religion": "Hindu", "age": 29,
            "caste": "Kamma", "marital_status": "Never Married", "district": "Hyderabad",
            "state": "TS", "education": "B.Tech", "job": "Software Engineer",
            "diet": "Vegetarian", "height": "5'8\"", "is_approved": True,
            "created_at": "2026-12-01T00:00:00"}
    base.update(kw)
    return base


def bride(tsap_id, **kw):
    base = member(tsap_id, gender="Bride", age=27, height="5'4\"")
    base.update(kw)
    return base


def community_rows(user, candidate):
    """The community verdict a member would read on the card."""
    comparison = topmatch.score_match_v2(user, candidate)
    return [row for row in comparison["preferences"] if row["key"] == "caste"]


def test_two_communities_both_match():
    """A member who selects Kamma and Kapu must not be told a Kapu profile differs.

    This is the reported bug: the saved copy keeps "Kamma, Kapu" as one string
    and compares it for equality with "Kapu", which is false."""
    user = _save(member(), {"tsap_id": "ME", "castes": ["Kamma", "Kapu"],
                            "age_min": 24, "age_max": 32,
                            "marital_statuses": ["Never Married"]})
    rows = community_rows(user, bride("B1", caste="Kapu"))
    assert rows, "a member with a community choice must get a community verdict"
    assert rows[0]["status"] == "met"


def test_three_communities_all_match():
    """Three selected communities, three verdicts: all met. And all three profiles
    appear in the list the member is shown."""
    user = _save(member(), {"tsap_id": "ME", "castes": ["Kamma", "Kapu", "Reddy"],
                            "age_min": 24, "age_max": 32,
                            "marital_statuses": ["Never Married"]})
    for caste in ("Kamma", "Kapu", "Reddy"):
        rows = community_rows(user, bride("B-" + caste, caste=caste))
        assert rows and rows[0]["status"] == "met", caste
    pool = [bride("B-" + caste, caste=caste) for caste in ("Kamma", "Kapu", "Reddy")]
    shown = {row["profile"]["tsap_id"] for row in topmatch.find_top_matches_v2(user, pool, limit=10)}
    assert shown == {"B-Kamma", "B-Kapu", "B-Reddy"}


def test_one_district_never_annotates_another_district_as_a_match():
    """Guard: this is correct today (the comparison is a substring test on one
    value, which happens to be right). It must stay correct."""
    user = _save(member(), {"tsap_id": "ME", "castes": ["Kamma"], "districts": ["Hyderabad"],
                            "age_min": 24, "age_max": 32,
                            "marital_statuses": ["Never Married"]})
    comparison = topmatch.score_match_v2(user, bride("B1", district="Warangal"))
    rows = [row for row in comparison["preferences"] if row["key"] == "location"]
    assert rows and rows[0]["status"] == "not_met"


def test_a_hindu_member_is_not_shown_another_religion_by_default():
    """Religion is asked first at registration. It must be the default rule in the
    list, not a fact printed on the card."""
    user = _save(member(), {"tsap_id": "ME", "castes": ["Kamma"], "age_min": 24, "age_max": 32,
                            "marital_statuses": ["Never Married"]})
    pool = [bride("H1", caste="Kamma"), bride("M1", caste="Sheikh", religion="Muslim")]
    shown = {row["profile"]["tsap_id"] for row in topmatch.find_top_matches_v2(user, pool, limit=10)}
    assert shown == {"H1"}


def test_a_member_may_widen_religion_deliberately():
    """Guard for the opt-in: when the member asks to see everyone, another
    religion's profile is shown and marked, never silently mixed in."""
    user = _save(member(), {"tsap_id": "ME", "castes": ["Kamma", "Sheikh"],
                            "age_min": 24, "age_max": 32, "show_other_religions": True,
                            "marital_statuses": ["Never Married"]})
    pool = [bride("H1", caste="Kamma"), bride("M1", caste="Sheikh", religion="Muslim")]
    rows = topmatch.find_top_matches_v2(user, pool, limit=10)
    shown = {row["profile"]["tsap_id"]: row for row in rows}
    assert set(shown) == {"H1", "M1"}
    assert shown["M1"].get("other_religion") is True


def test_a_confirmed_education_choice_changes_the_order():
    """A preference a member can set must change what they see, or it is a lie.

    Two eligible profiles, the newer one does not meet the member's education
    choice and the older one does. The one that meets it comes first.

    THREE confirmed choices, not one. This test was written when the engine
    ordered on any single confirmed choice; that was rejected, because a position
    decided by one field reads as a verdict the engine cannot support. The answer
    to "I set one choice and nothing moved" is the count line and the copy."""
    user = _save(member(), {"tsap_id": "ME", "castes": ["Kamma"], "age_min": 24, "age_max": 32,
                            "marital_statuses": ["Never Married"],
                            "educations": ["B.Tech / B.E."],
                            "districts": ["Hyderabad"], "jobs": ["Software / IT Professional"],
                            # three confirmed choices: the count threshold is
                            # three, and a fixture that confirms one never
                            # reaches the ranked path at all.
                            "confirmed": ["educations", "districts", "jobs"]})
    meets = bride("B-meets", education="B.Tech", created_at="2026-11-01T00:00:00")
    misses = bride("B-misses", education="B.A.", created_at="2026-12-15T00:00:00")
    order = [row["profile"]["tsap_id"] for row in topmatch.find_top_matches_v2(user, [misses, meets], limit=10)]
    assert order == ["B-meets", "B-misses"]


def test_the_same_profiles_give_the_same_order_whatever_the_store_order():
    """Guard: deterministic today, and it must stay that way."""
    user = _save(member(), {"tsap_id": "ME", "castes": ["Kamma"], "age_min": 24, "age_max": 32,
                            "marital_statuses": ["Never Married"]})
    pool = [bride("B%02d" % i, caste="Kamma", created_at="2026-12-01T00:00:00") for i in range(6)]
    first = [row["profile"]["tsap_id"] for row in topmatch.find_top_matches_v2(user, pool, limit=10)]
    second = [row["profile"]["tsap_id"] for row in topmatch.find_top_matches_v2(user, list(reversed(pool)), limit=10)]
    assert first == second

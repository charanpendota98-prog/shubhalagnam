"""Matching v3 PR3: opt-in Best fit on /api/matches/partner-preferred, flag OFF by default."""
import ast
import copy
import os
import random
from pathlib import Path

import pytest
from fastapi import HTTPException

import quality as QUALITY
from models import marital_status_matches
from community_catalog import canonical_community

SRC = Path(__file__).resolve().parents[1] / "main.py"
NEEDED = {"get_partner_preferred_matches", "_match_fit_enabled"}


def _build(users, monkeypatch, flag):
    if flag is None:
        monkeypatch.delenv("MANA_VIVAHA_MATCH_FIT_ENABLED", raising=False)
    else:
        monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", flag)
    tree = ast.parse(SRC.read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in NEEDED]
    for n in nodes:
        n.decorator_list = []

    def clamp_int(v, name, lo, hi, default):
        return max(lo, min(hi, int(v)))

    scope = {
        "os": os, "HTTPException": HTTPException, "Request": object, "clamp_int": clamp_int,
        "DB_USERS": users, "QUALITY": QUALITY,
        "_find_user": lambda i: next((u for u in users if u["tsap_id"] == i), None),
        "require_owner": lambda *a: None,
        # The route opens with the session prologue. The real helper returns on a
        # None request and every call below passes None, so this stub is equivalent
        # here rather than merely tolerated.
        "_require_session_before_lookup": lambda *a, **k: None,
        # eligibility is main.py's own function (covered elsewhere); here: not self
        "_evaluate_partner_preferences_match":
            lambda u, p, c: (c["tsap_id"] != u["tsap_id"], [{"key": "x", "status": "met"}]),
        "_generate_default_preferences": lambda u: {"age_min": 18, "age_max": 60},
        # The route now asks for the age band corrected to the member's age
        # today. This harness is about ordering and the include-hidden switch,
        # so it stubs the correction to "the stored band" - the pre-band-change
        # behaviour - and the band itself is tested where it lives.
        "_matching_preferences": lambda u: (u.get("partner_preferences") or {}),
        "safe_user": lambda c: {k: v for k, v in c.items() if k not in ("password_hash",)},
        # The eligibility function compares marital status by meaning, so the
        # harness scope has to carry that helper as well as the module names.
        "marital_status_matches": marital_status_matches,
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SRC), "exec"), scope)
    return scope["get_partner_preferred_matches"]


def member(i, **kw):
    base = {"tsap_id": "M%03d" % i, "religion": "Hindu", "age": 27, "caste": "Kamma",
            "marital_status": "Never Married", "district": "Hyderabad", "state": "TS",
            "education": "B.Tech", "job": "Software", "diet": "Vegetarian",
            "created_at": "2026-12-%02dT00:00:00" % (1 + i % 28), "password_hash": "x"}
    base.update(kw)
    return base


def viewer(**prefs):
    return {"tsap_id": "ME", "religion": "Hindu", "gender": "male", "partner_preferences": prefs}


def call(fn, **kw):
    return fn("ME", None, **kw)


PREFS = {"age_min": 24, "age_max": 30, "castes": ["Kamma"], "marital_statuses": ["Never Married"],
         "districts": ["Hyderabad"], "educations": ["B.Tech"], "diet": "Vegetarian",
         "confirmed": ["districts", "educations", "diet"], "must_have": []}


def pool(n=30, seed=3):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        out.append(member(i, district=rnd.choice(["Hyderabad", "Warangal", ""]),
                          diet=rnd.choice(["Vegetarian", "Non-Vegetarian", ""]),
                          education=rnd.choice(["B.Tech", "MBA", ""]),
                          religion=rnd.choice(["Hindu", "Hindu", "Muslim"])))
    return out


@pytest.mark.parametrize("flag", [None, "0", "false", ""])
def test_flag_off_best_fit_param_changes_nothing(monkeypatch, flag):
    users = [viewer(**PREFS)] + pool()
    fn = _build(users, monkeypatch, flag)
    base = call(fn)
    assert call(fn, sort="best_fit") == base
    assert "hidden_not_listed" not in base and "fit" not in base["matches"][0]
    assert base["ranking_basis"] == "creation_time_after_explicit_hard_filters"


def test_default_response_identical_with_flag_on_or_off(monkeypatch):
    users = [viewer(**PREFS)] + pool()
    off = call(_build(users, monkeypatch, None))
    on = call(_build(users, monkeypatch, "1"))
    assert on == off
    for sort in ("", "newest", "BEST", None):
        assert call(_build(users, monkeypatch, "1"), sort=sort or "") == off


def test_best_fit_orders_by_count_and_reports_fit(monkeypatch):
    users = [viewer(**PREFS)] + pool()
    fn = _build(users, monkeypatch, "1")
    res = call(fn, sort="best_fit")
    assert res["ranking_basis"] == "fit_count_then_percent_then_completeness_then_recency"
    counts = [m["fit"]["matched"] for m in res["matches"]]
    assert counts == sorted(counts, reverse=True) and counts[0] == 3
    assert all(m["fit"]["show_count"] and m["fit"]["checked"] == 3 for m in res["matches"])
    assert res["compatibility_score_calculated"] is False
    # same religion only
    assert {m["religion"] for m in res["matches"]} == {"Hindu"}
    assert res["total_matches"] == len(res["matches"])


def test_unconfirmed_best_fit_keeps_newest_order(monkeypatch):
    p = dict(PREFS, confirmed=[])
    users = [viewer(**p)] + pool()
    fn = _build(users, monkeypatch, "1")
    res = call(fn, sort="best_fit")
    default = call(fn)
    same_religion = [m for m in default["matches"] if m["religion"] == "Hindu"]
    # Same profiles, still newest first. Two profiles can share a created_at to
    # the second (bulk-imported rows do), so the order is the documented total
    # order: created_at descending, then profile id descending. A set assertion
    # would pass for any order at all, and order is part of what a list endpoint
    # promises, so the whole sequence is compared against that rule.
    assert {m["tsap_id"] for m in res["matches"]} == {m["tsap_id"] for m in same_religion}
    # The expected sequence is built from the FIXTURE, not from the response. A
    # check that sorts the response and compares it to the response proves only
    # that the list is sorted by the rule; it cannot tell whether the route
    # returned the right rows or whether the rule itself moved. Here the order
    # comes from the same input the route was given: the member's own faith,
    # newest first, ties broken on profile id descending.
    order_rule = lambda m: (str(m.get("created_at") or ""), str(m["tsap_id"]))
    expected = [u["tsap_id"] for u in
                sorted((u for u in users if u["tsap_id"] != "ME" and u["religion"] == "Hindu"),
                       key=order_rule, reverse=True)]
    assert [m["tsap_id"] for m in res["matches"]] == expected
    assert res["ranking_basis"] == "creation_time_after_explicit_hard_filters"
    assert not any(m["fit"]["show_count"] for m in res["matches"])


def test_starting_values_do_not_count_without_confirmation(monkeypatch):
    users = [viewer(**dict(PREFS, confirmed=["diet"]))] + pool()
    res = call(_build(users, monkeypatch, "1"), sort="best_fit")
    assert all(m["fit"]["checked"] == 1 for m in res["matches"])


def test_must_have_hides_unlisted_with_counter(monkeypatch):
    users = [viewer(**dict(PREFS, must_have=["castes"]))] + [member(1), member(2, caste=""), member(3, caste="")]
    res = call(_build(users, monkeypatch, "1"), sort="best_fit")
    assert [m["tsap_id"] for m in res["matches"]] == ["M001"]
    assert res["hidden_not_listed"] == {"castes": 2}


def test_hindu_only_fit_checks_never_appear_for_a_muslim_viewer(monkeypatch):
    p = dict(PREFS, confirmed=["diet", "stars", "dosham"], stars=["Rohini"], dosham="No")
    v = viewer(**p)
    v["religion"] = "Muslim"
    users = [v] + [member(i, religion="Muslim", star="Rohini", dosham="No") for i in range(5)]
    res = call(_build(users, monkeypatch, "1"), sort="best_fit")
    assert len(res["matches"]) == 5
    for m in res["matches"]:
        assert {c["key"] for c in m["fit"]["checks"]} == {"diet"}


def test_candidates_and_viewer_are_not_mutated(monkeypatch):
    users = [viewer(**PREFS)] + pool()
    before = copy.deepcopy(users)
    call(_build(users, monkeypatch, "1"), sort="best_fit")
    assert users == before


def test_phone_verification_does_not_influence_best_fit_order(monkeypatch):
    """Arena #304 finding 1: verified status must not break a fit tie via completeness."""
    prefs = dict(PREFS)
    users = [viewer(**prefs),
             member(1, phone_verified=True, created_at="2026-12-01T00:00:00"),
             member(2, phone_verified=False, created_at="2026-12-20T00:00:00")]
    res = call(_build(users, monkeypatch, "1"), sort="best_fit")
    assert [m["tsap_id"] for m in res["matches"]] == ["M002", "M001"]  # newest first on a tie


def test_ranking_completeness_ignores_verification():
    a = {"full_name": "A", "phone_verified": True}
    b = {"full_name": "A", "phone_verified": False}
    assert QUALITY.ranking_completeness_percent(a) == QUALITY.ranking_completeness_percent(b)
    assert QUALITY.ranking_completeness_percent({}) == 0


def test_falsy_scalar_pref_means_no_choice_like_default_path():
    """Arena #304 finding 2: stored castes=0 must not hard-gate-fail everyone."""
    import match_fit as MF
    for raw in (0, False, "", None, 0.0):
        assert MF._values({"castes": raw}, "castes") == []
    assert MF._values({"castes": "Kamma"}, "castes") == ["Kamma"]


def _unlisted_users():
    return [viewer(**dict(PREFS, must_have=["castes"]))] + [
        member(1), member(2, caste=""), member(3, caste="", created_at="2026-12-20T00:00:00")]


def test_include_hidden_off_by_default_changes_nothing(monkeypatch):
    fn = _build(_unlisted_users(), monkeypatch, "1")
    base = call(fn, sort="best_fit")
    assert call(fn, sort="best_fit", include_hidden=False) == base
    assert [m["tsap_id"] for m in base["matches"]] == ["M001"]
    assert base["hidden_not_listed"] == {"castes": 2}


def test_include_hidden_adds_unlisted_after_eligible_and_marks_them(monkeypatch):
    fn = _build(_unlisted_users(), monkeypatch, "1")
    res = call(fn, sort="best_fit", include_hidden=True)
    ids = [m["tsap_id"] for m in res["matches"]]
    assert ids == ["M001", "M003", "M002"]          # eligible first, then unlisted newest-first
    assert "unlisted" not in res["matches"][0]["fit"]
    assert res["matches"][1]["fit"]["unlisted"] == ["castes"]
    assert res["matches"][2]["fit"]["unlisted"] == ["castes"]
    assert not res["matches"][1]["fit"]["show_count"]
    assert res["total_matches"] == 3
    assert res["hidden_not_listed"] == {"castes": 2}   # counter stays truthful


def test_include_hidden_needs_flag_and_best_fit(monkeypatch):
    users = _unlisted_users()
    off = _build(users, monkeypatch, None)
    assert call(off, sort="best_fit", include_hidden=True) == call(off)
    on = _build(users, monkeypatch, "1")
    assert call(on, include_hidden=True) == call(on)   # no best_fit: legacy list


def test_include_hidden_never_adds_hard_gate_failures_or_other_religions(monkeypatch):
    users = [viewer(**dict(PREFS, must_have=["castes"]))] + [
        member(1, caste="", age=45), member(2, caste="", religion="Muslim"), member(3, caste="")]
    res = call(_build(users, monkeypatch, "1"), sort="best_fit", include_hidden=True)
    assert [m["tsap_id"] for m in res["matches"]] == ["M003"]


# --- reachability: run the REAL eligibility function (no stub) -----------------
REAL_NEEDED = NEEDED | {"_evaluate_partner_preferences_match", "_has_overlap", "_clean_str"}


def _build_real(users, monkeypatch):
    import typing
    import safety
    monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "1")
    tree = ast.parse(SRC.read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in REAL_NEEDED]
    assert {n.name for n in nodes} == REAL_NEEDED
    for n in nodes:
        n.decorator_list = []

    def clamp_int(v, name, lo, hi, default):
        return max(lo, min(hi, int(v)))

    scope = {
        "os": os, "HTTPException": HTTPException, "Request": object, "clamp_int": clamp_int,
        "DB_USERS": users, "QUALITY": QUALITY, "safety": safety, "DB_BLOCKS": [],
        "List": typing.List, "Dict": typing.Dict, "Any": typing.Any,
        "_find_user": lambda i: next((u for u in users if u["tsap_id"] == i), None),
        "require_owner": lambda *a: None,
        # The route opens with the session prologue. The real helper returns on a
        # None request and every call below passes None, so this stub is equivalent
        # here rather than merely tolerated.
        "_require_session_before_lookup": lambda *a, **k: None,
        "_generate_default_preferences": lambda u: {"age_min": 18, "age_max": 60},
        # the age band corrected to today; stubbed to the stored band here, since
        # this harness is about eligibility and include-hidden
        "_matching_preferences": lambda u: (u.get("partner_preferences") or {}),
        "safe_user": lambda c: {k: v for k, v in c.items() if k not in ("password_hash",)},
        # The eligibility function compares marital status by meaning, so the
        # harness scope carries that helper as well as the module names.
        "marital_status_matches": marital_status_matches,
        # _has_overlap resolves a retired spelling to the label that survives before it
        # compares, so this scope needs the catalogue's lookup. The real function, not a
        # stub: stubbing it would make the reachability test pass while the retired-spelling
        # behaviour it exists to exercise was never run.
        "canonical_community": canonical_community,
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SRC), "exec"), scope)
    return scope["get_partner_preferred_matches"]


def test_include_hidden_is_reachable_through_the_real_eligibility_function(monkeypatch):
    v = viewer(**dict(PREFS, must_have=["castes"]))
    v["gender"] = "male"
    users = [v] + [
        member(1, gender="female"),
        member(2, gender="female", caste=""),                   # unlisted community: passes real filters
        member(3, gender="female", caste="Reddy"),              # lists a different community: hard filter
        member(4, gender="female", caste="", age=45),           # unlisted but outside age: hard filter
        member(5, gender="male", caste=""),                     # same gender: filtered upstream
        member(6, gender="female", caste="", religion="Muslim"),  # other religion
    ]
    fn = _build_real(users, monkeypatch)
    plain = call(fn, sort="best_fit")
    assert [m["tsap_id"] for m in plain["matches"]] == ["M001"]
    assert plain["hidden_not_listed"] == {"castes": 1}          # only M002; age, religion, gender are not "unlisted"
    res = call(fn, sort="best_fit", include_hidden=True)
    assert [m["tsap_id"] for m in res["matches"]] == ["M001", "M002"]
    assert res["matches"][1]["fit"]["unlisted"] == ["castes"]
    assert "unlisted" not in res["matches"][0]["fit"]
    assert res["hidden_not_listed"] == {"castes": 1}
    # limit still applies to the combined list
    assert [m["tsap_id"] for m in call(fn, sort="best_fit", include_hidden=True, limit=1)["matches"]] == ["M001"]

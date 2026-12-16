"""Proof for the Ashtakoota contract (P1-1).

The product offers one astrology calculation, and the risk it carries is that a
number out of 36 reads as a verdict however the caption is worded. So the
contract is tested rather than described: the label says what it is and is not in
both languages, every koota carries the inputs it used and the rule it applied,
the total is the sum of the rows and is reported out of the points actually
computed, it is Hindu only, it needs both stars and rasis, and a reviewed
jathakam wins over it.

The retired star-only calculators in astro.py and porutham.py must stay
fail-closed; that is asserted here too, so reviving one by accident fails.

Run: pytest test_ashtakoot_contract.py -q
"""

import re

import pytest
from fastapi.testclient import TestClient

import ashtakoot as ASHT
import astro as AST
import main as app_main

BRIDE = {"religion": "Hindu", "star": "Rohini", "rasi": "Vrishabha"}
GROOM = {"religion": "Hindu", "star": "Mrigasira", "rasi": "Vrishabha"}

VERDICT_WORDS = ("perfect", "best match", "guaranteed", "will marry", "soulmate",
                 "destined", "verdict", "ఖచ్చిత", "ఉత్తమ", "హామీ", "తీర్పు")

# The label has to say what the number is NOT, so the words a verdict would use
# appear inside its own denials: "not a jathakam, and it is not an astrologer's
# verdict". A plain substring check cannot tell that disclaimer from a claim, so
# a verdict word is judged by the clause it sits in: it is allowed only where the
# same clause denies it. This is stricter than banning the words outright, which
# would pass a label that never mentioned a verdict at all.
NEGATIONS = ("not ", "n't", "no ", "never ", "cannot ", "cannot", "కాదు", "లేదు", "వర్తించదు")

# Every one of these must be present, in its own language. Drop one and the test
# fails: the label would then be free to assert a verdict.
REQUIRED_NEGATIONS = (
    ("label_en", "not a jathakam"),
    ("label_en", "not an astrologer's verdict"),
    ("label_te", "జాతకం కాదు"),
    ("label_te", "జ్యోతిష్యుల తీర్పు కాదు"),
)


def _clauses(text):
    """Split into the smallest statements a reader hears as separate claims."""
    parts = re.split(r"[.!?।]+|,|;| and | but | మరియు ", text or "")
    return [part.strip() for part in parts if part and part.strip()]


def _asserted_verdicts(text):
    """Verdict words being claimed rather than denied, with the clause they are in."""
    asserted = []
    for clause in _clauses(text):
        low = clause.lower()
        if not any(word in low for word in VERDICT_WORDS):
            continue
        if any(negation in low for negation in NEGATIONS):
            continue
        for word in VERDICT_WORDS:
            if word in low:
                asserted.append((word, clause))
    return asserted


def _label(result):
    return (result.get("label_en") or "") + (result.get("label_te") or "")


def test_the_label_says_what_it_is_and_is_not_in_both_languages():
    result = ASHT.ashtakoot(BRIDE, GROOM)
    assert result["available"] is True
    # Each denial must be there in its own language, word for word. A label that
    # simply never mentions a verdict fails here, which the old substring check
    # would have let through.
    for field, phrase in REQUIRED_NEGATIONS:
        assert phrase in result[field], f"{field} lost its denial: {phrase!r}"
    assert "%" not in _label(result)
    # A verdict word may only appear inside a clause that denies it.
    for field in ("label_en", "label_te"):
        asserted = _asserted_verdicts(result[field])
        assert not asserted, f"{field} asserts a verdict: {asserted}"


def test_the_label_guard_rejects_a_claim_and_excuses_a_denial():
    # Guards the guard: the clause test must tell these two apart.
    denied = "It is not a jathakam, and it is not an astrologer's verdict."
    assert _asserted_verdicts(denied) == []
    claimed = "It is not a jathakam. This is the best match for you."
    assert _asserted_verdicts(claimed) == [("best match", "This is the best match for you")]
    telugu_claimed = "ఇది జాతకం కాదు. ఇది ఉత్తమ సంబంధం."
    assert _asserted_verdicts(telugu_claimed) == [("ఉత్తమ", "ఇది ఉత్తమ సంబంధం")]
    # A label that never mentions a verdict is not evidence of anything.
    assert _asserted_verdicts("A traditional calculation.") == []
    assert "not an astrologer's verdict" not in "A traditional calculation."


def test_every_koota_shows_its_working_and_the_total_is_the_sum_of_the_rows():
    result = ASHT.ashtakoot(BRIDE, GROOM)
    rows = result["rows"]
    assert [row["key"] for row in rows] == [
        "varna", "vashya", "tara", "yoni", "graha_maitri", "gana", "bhakoot", "nadi",
    ]
    for row in rows:
        assert row["inputs_en"] and row["inputs_te"], f"{row['key']} does not show its inputs"
        assert row["rule_en"] and row["rule_te"], f"{row['key']} does not show its rule"
        assert isinstance(row["points"], (int, float)) and row["max"] > 0
        assert 0 <= row["points"] <= row["max"]
    assert result["total"] == sum(row["points"] for row in rows)
    assert result["computed_out_of"] == sum(row["max"] for row in rows)
    assert result["computed_out_of"] == 36
    assert result["omitted"] == []


def test_the_arithmetic_on_a_known_pair():
    """Rohini/Mrigasira on the same rasi: the same rasi is a 1/1 bhakoot, not a
    2/12 one, which is the mistake a naive 13-minus-distance rule makes."""
    result = ASHT.ashtakoot(BRIDE, GROOM)
    points = {row["key"]: row["points"] for row in result["rows"]}
    assert points == {
        "varna": 1, "vashya": 2, "tara": 3.0, "yoni": 4,
        "graha_maitri": 5, "gana": 3, "bhakoot": 7, "nadi": 8,
    }
    assert result["total"] == 33


def test_a_six_eight_rasi_pair_scores_zero_on_bhakoot():
    result = ASHT.ashtakoot(
        {"religion": "Hindu", "star": "Ashwini", "rasi": "Mesha"},
        {"religion": "Hindu", "star": "Hasta", "rasi": "Kanya"},
    )
    points = {row["key"]: row["points"] for row in result["rows"]}
    assert points["bhakoot"] == 0


def test_it_is_hindu_only():
    result = ASHT.ashtakoot({"religion": "Muslim", "star": "Rohini", "rasi": "Vrishabha"}, GROOM)
    assert result["available"] is False
    assert result["status"] == "not_hindu_pair"
    assert result["rows"] == [] and result["total"] is None
    assert "Muslim" not in result["reason_en"], "the refusal must not single out a religion"


def test_it_needs_both_stars_and_both_rasis():
    assert ASHT.ashtakoot({"religion": "Hindu", "star": "Rohini"}, GROOM)["status"] == "missing_inputs"
    assert ASHT.ashtakoot({"religion": "Hindu", "rasi": "Mesha"}, GROOM)["status"] == "missing_inputs"


def test_a_reviewed_jathakam_wins_and_produces_no_numbers():
    result = ASHT.ashtakoot(BRIDE, GROOM, reviewed_jathakam=True)
    assert result["status"] == "deferred_to_reviewed_jathakam"
    assert result["total"] is None and result["rows"] == []


def test_the_retired_calculators_stay_fail_closed():
    assert AST.guna_milan("Rohini", "Vrishabha", "Mrigasira", "Vrishabha")["available"] is False
    import porutham as P
    assert P.compute_porutham(BRIDE, GROOM)["available"] is False


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(app_main, "dev_mode", lambda: False)
    bride = dict(BRIDE, tsap_id="MV000201", full_name="Bride", gender="Female",
                 is_active=True, is_approved=True, status="active", is_banned=False)
    groom = dict(GROOM, tsap_id="MV000202", full_name="Groom", gender="Male",
                 is_active=True, is_approved=True, status="active", is_banned=False)
    monkeypatch.setattr(app_main, "_find_user", lambda tsap_id: {"MV000201": dict(bride), "MV000202": dict(groom)}.get(str(tsap_id).strip().upper()))
    monkeypatch.setattr(app_main, "_is_approved_profile", lambda profile: True)
    monkeypatch.setattr(app_main, "_is_synthetic_profile", lambda user: False)
    monkeypatch.setattr(AST, "jathakam_status", lambda tsap_id: {"state": "unavailable"})
    return TestClient(app_main.app)


def test_the_route_returns_the_calculation_for_a_hindu_pair(client):
    r = client.get("/api/porutham", params={"bride": "MV000201", "groom": "MV000202"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    assert body["ashtakoot"]["total"] == 33
    assert len(body["ashtakoot"]["rows"]) == 8


def test_the_route_defers_when_a_reviewed_jathakam_exists(client, monkeypatch):
    monkeypatch.setattr(AST, "jathakam_status", lambda tsap_id: {"state": "review_recorded"})
    r = client.get("/api/porutham", params={"bride": "MV000201", "groom": "MV000202"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is False
    assert body["ashtakoot"]["status"] == "deferred_to_reviewed_jathakam"


def test_the_route_keeps_the_fail_closed_contract_for_a_non_hindu_pair(client, monkeypatch):
    monkeypatch.setattr(app_main, "_find_user", lambda tsap_id: {
        "MV000201": dict(BRIDE, tsap_id="MV000201", religion="Muslim", is_active=True, is_approved=True, status="active", is_banned=False),
        "MV000202": dict(GROOM, tsap_id="MV000202", is_active=True, is_approved=True, status="active", is_banned=False),
    }.get(str(tsap_id).strip().upper()))
    r = client.get("/api/porutham", params={"bride": "MV000201", "groom": "MV000202"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is False
    assert body["ashtakoot"]["status"] == "not_hindu_pair"


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))

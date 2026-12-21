"""A fuller profile must not outrank a better-fitting one.

The order used to tie-break on `completeness`, so two profiles that matched the
same number of the member's choices were separated by how much of the form each
one had filled in. On a matrimony site that is a fairness defect rather than a
ranking preference: the member is told these two are equally good for them, and
then shown the longer one first.

The expected order here is built from the fixture, never from the response, so
the test can fail when the rule itself moves.
"""
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import match_fit as MF  # noqa: E402


def bride(tsap_id, created_at, completeness, district="Hyderabad",
          education="B.Tech / B.E.", job="Software / IT Professional"):
    return {"tsap_id": tsap_id, "religion": "Hindu", "gender": "Bride", "age": 27,
            "district": district, "education": education, "job": job,
            "completeness": completeness, "created_at": created_at}


VIEWER = {"tsap_id": "ME", "religion": "Hindu", "gender": "Groom", "age": 29,
          "district": "Hyderabad"}
# Three confirmed choices, because the count is what puts the list on the ranked
# path at all: below three the engine deliberately returns newest first, and a
# test that never reaches the ranking cannot prove anything about it.
PREFS = {"age_min": 24, "age_max": 32, "castes": [], "caste_no_bar": True,
         "districts": ["Hyderabad"], "educations": ["B.Tech / B.E."],
         "jobs": ["Software / IT Professional"],
         "confirmed": ["districts", "educations", "jobs"], "must_have": []}


def order(pool):
    out = MF.order_candidates(PREFS, pool, viewer_religion="Hindu", viewer=VIEWER,
                              confirmed=PREFS["confirmed"], must_have=[], best_fit=True)
    return [item["candidate"]["tsap_id"] for item in out["items"]]


def test_equal_matched_count_is_broken_by_recency_not_by_completeness():
    # Both match district and education. One is a complete, old profile; the
    # other is a thin, new one. Same fit, so newest first - the thin profile wins.
    pool = [bride("FULL_OLD", "2026-12-01T10:00:00", 100),
            bride("THIN_NEW", "2026-12-10T10:00:00", 10)]
    expected = ["THIN_NEW", "FULL_OLD"]          # from the fixture, not the response
    assert order(pool) == expected


def test_a_better_fit_still_beats_a_fuller_profile():
    # THIN_NEW matches both choices; FULL_OLD matches district only. The fit
    # decides, and completeness does not get a vote.
    pool = [bride("FULL_OLD", "2026-12-01T10:00:00", 100, job="Teacher"),
            bride("THIN_NEW", "2026-12-10T10:00:00", 10)]
    expected = ["THIN_NEW", "FULL_OLD"]
    assert order(pool) == expected


def test_below_the_count_threshold_nothing_is_ranked():
    # One confirmed choice is below MIN_CONFIRMED_FOR_COUNT, so the list is
    # newest first rather than a partial judgement dressed as a ranking.
    prefs = dict(PREFS, confirmed=["districts"])
    pool = [bride("FULL_OLD", "2026-12-01T10:00:00", 100),
            bride("THIN_NEW", "2026-12-10T10:00:00", 10)]
    out = MF.order_candidates(prefs, pool, viewer_religion="Hindu", viewer=VIEWER,
                              confirmed=["districts"], must_have=[], best_fit=True)
    assert [i["candidate"]["tsap_id"] for i in out["items"]] == ["THIN_NEW", "FULL_OLD"]

"""Matching v1 proof fixture: run the real fit engine over synthetic candidates.

This is the evidence behind the PR captures. It builds eight synthetic Hindu
brides (no real member data), runs backend/match_fit.order_candidates twice -
newest-first and best-fit - and writes the two /api/matches/partner-preferred
response bodies the browser will be shown. Nothing here touches the app, the
database or the live site.

Run from the repository root:
    python3 qa/matching-v1/fixture.py /tmp/mv-fixture
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

import match_fit as MF  # noqa: E402

VIEWER = {"tsap_id": "SYN-ME", "full_name": "Synthetic Viewer", "gender": "Groom",
          "religion": "Hindu", "age": 29, "caste": "Kamma"}

PREFS = {
    "age_min": 24, "age_max": 32,
    "height_min": "5'0\"", "height_max": "5'8\"",
    "castes": ["Kamma"], "caste_no_bar": False,
    "marital_statuses": ["Never Married"],
    "educations": ["B.Tech / B.E.", "M.Tech / M.E."],
    "jobs": ["Software / IT Professional"],
    "districts": ["Hyderabad", "Ranga Reddy"],
    "mother_tongues": ["Telugu"],
    "family_types": ["Nuclear"],
    "diet": "Vegetarian",
    "min_salary": "₹5 - 7 Lakhs / year",
    "states": ["TS", "AP"], "states_explicit": False,
    # What the member confirmed in the panel: eight choices, above the three the
    # engine needs before it shows a count.
    "confirmed": ["educations", "jobs", "districts", "mother_tongues",
                  "family_types", "diet", "height", "min_salary"],
    # One must-have, so the proof also shows what "include these" adds.
    "must_have": ["castes"],
}

# created_at runs newest -> oldest, so newest-first is the reverse of best fit.
CANDIDATES = [
    {"tsap_id": "SYN-01", "full_name": "Synthetic One", "gender": "Bride", "religion": "Hindu",
     "age": 27, "caste": "Kamma", "marital_status": "Pelli Kaledu",
     "education": "B.Tech / B.E.", "job": "Software / IT Professional",
     "district": "Hyderabad", "state": "TS", "mother_tongue": "Telugu", "family_type": "Nuclear",
     "diet": "Vegetarian", "height": "5'4\"", "salary": "₹5 - 7 Lakhs / year",
     "created_at": "2026-12-09T10:00:00", "completeness": 82},
    {"tsap_id": "SYN-02", "full_name": "Synthetic Two", "gender": "Bride", "religion": "Hindu",
     "age": 26, "caste": "Kamma", "marital_status": "Pelli Kaledu",
     "education": "M.Tech / M.E.", "job": "Software / IT Professional",
     "district": "Ranga Reddy", "state": "TS", "mother_tongue": "Telugu", "family_type": "Joint",
     "diet": "Non-Vegetarian", "height": "5'2\"", "salary": "₹5 - 7 Lakhs / year",
     "created_at": "2026-12-08T10:00:00", "completeness": 76},
    {"tsap_id": "SYN-03", "full_name": "Synthetic Three", "gender": "Bride", "religion": "Hindu",
     "age": 28, "caste": "Kamma", "marital_status": "Never Married",
     "education": "B.Tech / B.E.", "job": "Banking / Finance",
     "district": "Hyderabad", "state": "TS", "mother_tongue": "Telugu", "family_type": "Nuclear",
     "diet": "Vegetarian", "height": "5'5\"", "salary": "₹5 - 7 Lakhs / year",
     "created_at": "2026-12-07T10:00:00", "completeness": 91},
    {"tsap_id": "SYN-04", "full_name": "Synthetic Four", "gender": "Bride", "religion": "Hindu",
     "age": 25, "caste": "Kamma", "marital_status": "Pelli Kaledu",
     "education": "B.Tech / B.E.", "job": "", "district": "",
     "state": "TS", "mother_tongue": "", "family_type": "",
     "diet": "", "height": "", "salary": "",
     "created_at": "2026-12-06T10:00:00", "completeness": 48},
    {"tsap_id": "SYN-05", "full_name": "Synthetic Five", "gender": "Bride", "religion": "Hindu",
     "age": 27, "caste": "Kamma", "marital_status": "Pelli Kaledu",
     "education": "Degree / Post Graduate", "job": "Teacher / Lecturer",
     "district": "Warangal", "state": "TS", "mother_tongue": "Hindi", "family_type": "Joint",
     "diet": "Non-Vegetarian", "height": "5'6\"", "salary": "₹3 - 5 Lakhs / year",
     "created_at": "2026-12-05T10:00:00", "completeness": 70},
    {"tsap_id": "SYN-06", "full_name": "Synthetic Six", "gender": "Bride", "religion": "Hindu",
     "age": 29, "caste": "Kamma", "marital_status": "Pelli Kaledu",
     "education": "B.Tech / B.E.", "job": "Software / IT Professional",
     "district": "Hyderabad", "state": "TS", "mother_tongue": "Telugu", "family_type": "Nuclear",
     "diet": "Vegetarian", "height": "5'3\"", "salary": "₹5 - 7 Lakhs / year",
     "created_at": "2026-12-04T10:00:00", "completeness": 64},
    {"tsap_id": "SYN-07", "full_name": "Synthetic Seven", "gender": "Bride", "religion": "Hindu",
     "age": 24, "caste": "Kamma", "marital_status": "Pelli Kaledu",
     "education": "B.Tech / B.E.", "job": "Software / IT Professional",
     "district": "Hyderabad", "state": "TS", "mother_tongue": "Telugu", "family_type": "Nuclear",
     "diet": "Vegetarian", "height": "5'1\"", "salary": "₹7 - 10 Lakhs / year",
     "created_at": "2026-12-03T10:00:00", "completeness": 88},
    {"tsap_id": "SYN-08", "full_name": "Synthetic Eight", "gender": "Bride", "religion": "Hindu",
     "age": 27, "caste": "Kamma", "marital_status": "Pelli Kaledu",
     "education": "B.Tech / B.E.", "job": "Software / IT Professional",
     "district": "Hyderabad", "state": "TS", "mother_tongue": "Telugu", "family_type": "Nuclear",
     "diet": "Vegetarian", "height": "5'4\"", "salary": "₹5 - 7 Lakhs / year",
     "created_at": "2026-12-02T10:00:00", "completeness": 95},
    # Left the must-have (community) blank: hidden by the must-have gate, and only
    # listed when the member turns on "include these".
    {"tsap_id": "SYN-09", "full_name": "Synthetic Nine", "gender": "Bride", "religion": "Hindu",
     "age": 27, "caste": "", "marital_status": "Pelli Kaledu",
     "education": "B.Tech / B.E.", "job": "Software / IT Professional",
     "district": "Hyderabad", "state": "TS", "mother_tongue": "Telugu", "family_type": "Nuclear",
     "diet": "Vegetarian", "height": "5'4\"", "salary": "₹5 - 7 Lakhs / year",
     "created_at": "2026-12-01T10:00:00", "completeness": 58},
]


def _row(candidate, fit):
    row = {
        "tsap_id": candidate["tsap_id"],
        "full_name": candidate["full_name"],
        "age": candidate["age"],
        "caste": candidate["caste"],
        "district": candidate["district"],
        "fit": {"matched": fit["matched"], "checked": fit["checked"], "unknown": fit["unknown"],
                "show_count": fit["show_count"], "percent": fit["pct"], "checks": fit["checks"]},
    }
    if fit["hidden_not_listed"]:
        row["fit"]["unlisted"] = list(fit["hidden_not_listed"])
    return row


def response(best_fit, include_hidden=False, confirmed=None):
    ordered = MF.order_candidates(PREFS, CANDIDATES, viewer_religion="Hindu",
                                 confirmed=PREFS["confirmed"] if confirmed is None else confirmed,
                                 must_have=PREFS["must_have"],
                                 best_fit=best_fit, include_hidden=include_hidden)
    counted = bool(ordered["items"] and ordered["items"][0]["fit"]["show_count"])
    return {
        "success": True,
        "tsap_id": VIEWER["tsap_id"],
        "total_matches": len(ordered["items"]),
        "matches": [_row(item["candidate"], item["fit"]) for item in ordered["items"]],
        "hidden_not_listed": ordered["hidden_not_listed"],
        "ranking_basis": ("fit_count_then_percent_then_completeness_then_recency" if counted
                          else "creation_time_after_explicit_hard_filters"),
        "compatibility_score_calculated": False,
    }


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    files = {
        "prefs.json": {"success": True, "tsap_id": VIEWER["tsap_id"], "preferences": PREFS},
        "profile.json": {"success": True, "profile": VIEWER, "completeness_score": 90, "missing_fields": []},
        "newest.json": response(False),
        "best_fit.json": response(True),
        "include.json": response(True, include_hidden=True),
        # A member who confirmed only two choices: below the engine's three, so
        # there is no count at all and the card says what would show one. The
        # preference body is cut the same way, so the panel's "N choices
        # confirmed" and the engine's answer describe the same member.
        "prefs_low.json": {"success": True, "tsap_id": VIEWER["tsap_id"],
                           "preferences": dict(PREFS, confirmed=PREFS["confirmed"][:2])},
        "low_confirmed.json": response(True, confirmed=PREFS["confirmed"][:2]),
    }
    for name, body in files.items():
        with open(os.path.join(out_dir, name), "w") as handle:
            json.dump(body, handle, ensure_ascii=False, indent=2)
    print("newest order:  ", [row["tsap_id"] for row in files["newest.json"]["matches"]])
    print("best fit order:", [row["tsap_id"] for row in files["best_fit.json"]["matches"]])
    print("counts:        ", [(row["tsap_id"], row["fit"]["matched"], row["fit"]["checked"])
                              for row in files["best_fit.json"]["matches"]])
    print("hidden:        ", files["best_fit.json"]["hidden_not_listed"])
    print("with include:  ", [row["tsap_id"] for row in files["include.json"]["matches"]])
    print("two confirmed: ", [(row["tsap_id"], row["fit"]["show_count"])
                              for row in files["low_confirmed.json"]["matches"]])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/mv-fixture")

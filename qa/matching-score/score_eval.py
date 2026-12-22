"""Gold corpus and scorer for the compatibility score (score-v1).

WHY THIS EXISTS
Until now the only way to judge a matching change was qa/matching-v2, which scores
a synthetic population against a judge written by the same agent that wrote the
engine. That notices change; it cannot say what correct is. This file is the other
instrument: a small, versioned set of pairs where the better order is stated up
front, with the reason, so a change can be scored against something that is not
itself.

WHERE THE TRUTH COMES FROM - the split matters more than the total
Every case says which kind it is:

  derived  The order follows a rule that exists outside this project and can be
           cited. The ashtakoot case is the only true one here: the koota points
           are a published, deterministic system, and this repo implements them in
           backend/jathakam_score.py. An order that follows the published rules is
           not an opinion and needs no human to bless it.

  judged   The order is a preference. The reason is written down so it can be
           argued with, but the standing to settle Telugu matrimony norms belongs
           to Cherry, not to an agent. Every "judged" case below is therefore an
           AGENT-PROPOSED judgement awaiting his confirmation, and the report must
           say so rather than presenting the number as ground truth.

A gold set authored by the same intelligence that wrote the scorer will tend to
confirm that intelligence. The reason field is the mitigation, not independence.

WHAT IT CANNOT DO YET
There is no behavioural signal to learn from: the store has 21 members, 1 approved,
and no interests sent. So the corpus is deliberately small and hand-stated, and the
scorer works without any engagement data. When real accept/decline pairs exist they
belong here as a third kind, "observed", with the source recorded.

Run from the repository root:
    python3 qa/matching-score/score_eval.py
    python3 qa/matching-score/score_eval.py --json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import match_score as MS  # noqa: E402

CORPUS_VERSION = "gold-v1"
AS_OF = datetime(2026, 12, 21, tzinfo=timezone.utc)

VIEWER = {
    "tsap_id": "GOLD-V", "gender": "Groom", "religion": "Hindu", "age": 29, "height": "5.8",
    "caste": "Reddy", "education": "B.Tech", "district": "Hyderabad", "state": "TS",
    "marital_status": "Never married", "star": "Rohini", "rasi": "Vrishabha",
    "created_at": "2026-12-01T00:00:00",
    "partner_preferences": {
        "confirmed": ["age", "castes", "educations", "districts", "height", "marital_statuses"],
        "age_min": 24, "age_max": 30, "castes": ["Reddy"], "educations": ["B.Tech"],
        "districts": ["Hyderabad"], "height_min": "5.0", "height_max": "5.9",
        "marital_statuses": ["Never married"],
    },
}

BRIDE = {
    "tsap_id": "GOLD-A", "gender": "Bride", "religion": "Hindu", "age": 26, "height": "5.4",
    "caste": "Reddy", "education": "B.Tech", "district": "Hyderabad", "state": "TS",
    "marital_status": "Never married", "star": "Uttara", "rasi": "Simha",
    "created_at": "2026-12-10T00:00:00",
}

MUTUAL = {
    "confirmed": ["age", "castes", "educations", "districts", "marital_statuses"],
    "age_min": 27, "age_max": 33, "castes": ["Reddy"], "educations": ["B.Tech"],
    "districts": ["Hyderabad"], "marital_statuses": ["Never married"],
}


def cand(ident: str, **over: Any) -> Dict[str, Any]:
    row = dict(BRIDE)
    row["tsap_id"] = ident
    row.update(over)
    return row


def case(cid: str, kind: str, why: str, candidates: List[Dict[str, Any]], better: List[str], **extra: Any):
    data = {"id": cid, "kind": kind, "why": why, "candidates": candidates, "better": better}
    data.update(extra)
    return data


CASES: List[Dict[str, Any]] = [
    case(
        "d-ashtakoot", "derived",
        "Two pairs identical on every stated preference and on behaviour differ only in "
        "birth star and Moon sign. Ashtakoota gives GOLD-A 26 of the 29 computable points "
        "(varna 1, tara 3, yoni 4, gana 6, bhakoot 7, nadi 8) and GOLD-B 14.5. The order "
        "follows the published scoring, not a preference.",
        [cand("GOLD-A", star="Uttara", rasi="Simha"), cand("GOLD-B", star="Ashwini", rasi="Mesha")],
        ["GOLD-A", "GOLD-B"],
        rule="Ashtakoota points from star and rasi (published system; backend/jathakam_score.py).",
    ),
    case(
        "d-religion-expectation", "derived",
        "RULE CHANGED (2026-12-21, v1 -> v2). v1 said a Muslim pair and a Hindu pair with "
        "identical stated facts must tie, because jathakam applies only to the Hindu pair and an "
        "inapplicable part is worth its expectation. That claim was WRONG, not the score: the "
        "Hindu comparator's own koota score is 0.603, above the 0.591 expectation, so it wins by "
        "4 basis points on a real jathakam advantage. v2 states what is actually defensible: an "
        "inapplicable part is worth the expectation, so a Muslim pair is never penalised FOR THE "
        "ABSENCE, but a Hindu pair whose own koota score is above the expectation may still rank "
        "above it. The ordering below is the v2 expectation; the component test in "
        "backend/test_match_score.py is what pins the absence itself.",
        [cand("GOLD-A", religion="Muslim", caste="Sheikh", created_at="2026-12-10T00:00:00"),
         cand("GOLD-B", religion="Hindu", star="Ashwini", rasi="Mesha", created_at="2026-12-05T00:00:00")],
        ["GOLD-B", "GOLD-A"],
        rule="Religion first: a Hindu-only field is never scored for a member of another faith; "
             "an inapplicable part is worth its expectation, so the absence itself never costs a pair.",
        rule_changed="v1 said the two must tie; that was wrong because the Hindu pair's own koota "
                     "score is above the expectation. The expectation was corrected, not the score.",
        viewer_over={"partner_preferences": {**VIEWER["partner_preferences"], "castes": ["Reddy", "Sheikh"]}},
    ),
    case(
        "j-reciprocity", "judged",
        "Both brides meet the viewer's stated choices. GOLD-B's own choices exclude the viewer "
        "(she asks for 22-25, he is 29), so a list that shows her at the top shows him to "
        "someone who would filter him out.",
        [cand("GOLD-A", partner_preferences=MUTUAL),
         cand("GOLD-B", created_at="2026-12-15T00:00:00",
              partner_preferences={**MUTUAL, "age_min": 22, "age_max": 25})],
        ["GOLD-A", "GOLD-B"],
        rule="A pair whose other member's own stated choices exclude the viewer ranks below one "
             "where both sides' choices are met. (AGENT-BUILT, awaiting Cherry)",
    ),
    case(
        "j-must-have", "judged",
        "The viewer marked marital status as a must-have. GOLD-B is divorced and two weeks "
        "newer; GOLD-A is never married. The must-have sorts first, and GOLD-B stays visible.",
        [cand("GOLD-A", created_at="2026-12-02T00:00:00"),
         cand("GOLD-B", marital_status="Divorced", created_at="2026-12-18T00:00:00")],
        ["GOLD-A", "GOLD-B"],
        rule="A profile that misses a choice the viewer marked as required ranks below one that "
             "meets it, and still appears in the list. (AGENT-BUILT, awaiting Cherry)",
        viewer_over={"partner_preferences": {**VIEWER["partner_preferences"], "must_have": ["marital_statuses"]}},
    ),
    case(
        "j-missing-data", "judged",
        "GOLD-A lists all six fields and meets five. GOLD-B lists two and meets two. A list "
        "that ranks GOLD-B first teaches members to leave fields blank, so an unlisted field "
        "counts as half a match rather than as a free pass.",
        [cand("GOLD-A", education="MBA"),
         cand("GOLD-B", caste="", education="", height="", marital_status="", created_at="2026-12-15T00:00:00")],
        ["GOLD-A", "GOLD-B"],
        rule="A profile that has not listed a field never outranks one that listed it and "
             "matched. (AGENT-BUILT, awaiting Cherry)",
    ),
    case(
        "j-behaviour", "judged",
        "Identical profiles, but an interest between the viewer and GOLD-A was accepted. That "
        "is the strongest signal the pair itself has produced and it should rank above a "
        "stranger, while GOLD-B stays in the list.",
        [cand("GOLD-A"), cand("GOLD-B", created_at="2026-12-15T00:00:00")],
        ["GOLD-A", "GOLD-B"],
        rule="Two otherwise identical profiles are ordered by what the pair has actually done: "
             "an accepted request ranks above none. (AGENT-BUILT, awaiting Cherry)",
        signals={"GOLD-A": [("interest_accepted", "2026-12-19T10:00:00"), ("viewed", "2026-12-19T09:00:00")]},
    ),
    case(
        "j-recency-tiebreak", "judged",
        "Two profiles identical in every scored input. The newer one comes first, which is the "
        "site's existing habit and keeps a new member from arriving at the bottom of every list.",
        [cand("GOLD-A", created_at="2026-12-05T00:00:00"), cand("GOLD-B", created_at="2026-12-18T00:00:00")],
        ["GOLD-B", "GOLD-A"],
    ),
    case(
        "j-no-preferences-plausibility", "judged",
        "Was the KNOWN FAILURE of the six-pair run, left red until the plausibility gate existed. A viewer who has confirmed "
        "no preferences - which on this site is 20 of 21 members - gets a candidate who is 15 years "
        "older, of another community, less educated, in a distant district and divorced ranked "
        "ABOVE a same-community, similar-age, local, never-married one, because the preference "
        "part is neutral for both and the birth star decides. Cause: when the viewer has stated "
        "nothing, the only differentiating signal left is jathakam (0.3) and behaviour (0.2), and "
        "neither has any notion of an obvious mismatch. Fixed by the plausibility band: age and "
        "place, from the viewer's own record, applied as a gate before scoring. Not by touching a "
        "weight - the weights are unchanged from the run that failed this case.",
        [cand("GOOD", age=27, caste="Reddy", education="B.Tech", district="Hyderabad",
              marital_status="Never married", star="Ashwini", rasi="Mesha", created_at="2026-12-02T00:00:00"),
         cand("BAD", age=44, caste="Kamma", education="10th", district="Adilabad",
              marital_status="Divorced", star="Uttara", rasi="Simha", created_at="2026-12-20T00:00:00")],
        ["GOOD"],
        rule="With no stated preferences, an obviously poor fit never outranks an obviously good "
             "one. (AGENT-BUILT, awaiting Cherry)",
        absent=["BAD"],
        viewer_over={"partner_preferences": {"confirmed": []}},
    ),
    case(
        "j-band-absent-not-lower", "judged",
        "The same seventh pair, asserting the shape of the fix rather than the order: BAD is ABSENT "
        "from the default list, not merely ranked lower. A lower rank still shows the member a "
        "44-year-old divorced stranger from another district on page one. With ?band=wide both "
        "appear and the score orders them - so the widening control has something to reveal.",
        [cand("GOOD", age=27, caste="Reddy", education="B.Tech", district="Hyderabad",
              marital_status="Never married", star="Ashwini", rasi="Mesha", created_at="2026-12-02T00:00:00"),
         cand("BAD", age=44, caste="Kamma", education="10th", district="Adilabad",
              marital_status="Divorced", star="Uttara", rasi="Simha", created_at="2026-12-20T00:00:00")],
        ["GOOD"],
        rule="A candidate outside the plausibility band does not appear in the default list at all; "
             "the member is told which band is applied and can widen it. (AGENT-BUILT, awaiting Cherry)",
        absent=["BAD"],
        viewer_over={"partner_preferences": {"confirmed": []}},
    ),
]


def _viewer_for(c: Dict[str, Any]) -> Dict[str, Any]:
    viewer = dict(VIEWER)
    viewer.update(c.get("viewer_over") or {})
    return viewer


def order_newest(candidates: List[Dict[str, Any]]) -> List[str]:
    return [row["tsap_id"] for row in sorted(candidates, key=lambda r: str(r.get("created_at") or ""), reverse=True)]


def order_score(c: Dict[str, Any]) -> List[Dict[str, Any]]:
    """What the member actually gets: the plausibility gate first, then the score.

    The gate lives in the routes; applying it here too keeps the corpus honest
    about the pipeline rather than scoring candidates the member never sees.
    """
    viewer = _viewer_for(c)
    band = MS.plausibility_band(viewer)
    signals = c.get("signals") or {}
    scored = []
    for row in c["candidates"]:
        if not MS.within_band(row, band):
            continue
        visible = row.get("birth_mode") != "per_viewer"
        score = MS.score_pair(viewer, row, as_of=AS_OF, signals=signals.get(row["tsap_id"], ()),
                              birth_visible=visible)
        scored.append((score, row))
    scored.sort(key=lambda item: MS.sort_key(item[0], item[1]))
    return [{"id": row["tsap_id"], "score": score} for score, row in scored]


def deciding_part(score: Dict[str, Any]) -> str:
    parts = sorted(score.get("components") or [], key=lambda p: -int(p.get("contribution_bp") or 0))
    if not parts:
        return "nothing"
    top = parts[0]
    return "%s (%d bp of %d)" % (top.get("name"), int(top.get("contribution_bp") or 0), int(score.get("total_bp") or 0))


def run() -> Dict[str, Any]:
    results = []
    for c in CASES:
        scored = order_score(c)
        score_order = [row["id"] for row in scored]
        newest_order = order_newest(c["candidates"])
        results.append({
            "id": c["id"],
            "kind": c["kind"],
            "why": c["why"],
            "better": c["better"],
            "score_order": score_order,
            "newest_order": newest_order,
            "score_agrees": score_order == c["better"],
            "absent_ok": all(x not in score_order for x in (c.get("absent") or [])),
            "absent": c.get("absent") or [],
            "newest_agrees": newest_order == c["better"],
            "totals": {row["id"]: int(row["score"]["total_bp"]) for row in scored},
            "components": {row["id"]: {part.get("name"): int(part.get("contribution_bp") or 0)
                                       for part in (row["score"].get("components") or [])}
                           for row in scored},
            "rule_changed": c.get("rule_changed", ""),
            "deciding": {row["id"]: deciding_part(row["score"]) for row in scored},
            "rule": c.get("rule", ""),
        })
    return {
        "corpus_version": CORPUS_VERSION,
        "score_version": MS.VERSION,
        "as_of": AS_OF.date().isoformat(),
        "cases": results,
        "derived": sum(1 for r in results if r["kind"] == "derived"),
        "judged": sum(1 for r in results if r["kind"] == "judged"),
        "score_agrees": sum(1 for r in results if r["score_agrees"]),
        "newest_agrees": sum(1 for r in results if r["newest_agrees"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()
    report = run()
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    print("Gold corpus %s against %s\n" % (report["corpus_version"], report["score_version"]))
    for r in report["cases"]:
        mark = "ok " if r["score_agrees"] else "NO "
        print("%s%s [%s]" % (mark, r["id"], r["kind"]))
        print("    better       %s" % " > ".join(r["better"]))
        print("    score-v1     %s   totals %s" % (" > ".join(r["score_order"]), r["totals"]))
        print("    newest-first %s%s" % (" > ".join(r["newest_order"]),
                                          "" if not r["newest_agrees"] else "   (agrees by accident)"))
        if not r["score_agrees"]:
            print("    WHY IT FAILED: %s" % r["why"])
        print()
    print("SIX PAIRS, RULE FIRST\n")
    for r in report["cases"][:6]:
        print("  %s [%s]" % (r["id"], r["kind"]))
        print("    rule       %s" % (r.get("rule") or r["why"].split(".")[0] + "."))
        if r.get("rule_changed"):
            print("    CHANGED    %s" % r["rule_changed"])
        print("    expected   %s" % " > ".join(r["better"]))
        print("    score-v1   %s   %s" % (" > ".join(r["score_order"]), "PASS" if r["score_agrees"] else "FAIL"))
        for cid, parts in r["components"].items():
            print("      %s %s total %d" % (cid, parts, r["totals"][cid]))
        print()
    print("derived %d, judged %d (all judged cases are agent-proposed, awaiting Cherry)"
          % (report["derived"], report["judged"]))
    print("score-v1 agrees on %d/%d; newest-first agrees on %d/%d"
          % (report["score_agrees"], len(report["cases"]), report["newest_agrees"], len(report["cases"])))
    return 0 if report["score_agrees"] == len(report["cases"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())

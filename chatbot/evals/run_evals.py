"""Score the in-site support bot against a fixed eval set.

    python3 chatbot/evals/run_evals.py           # table
    python3 chatbot/evals/run_evals.py --json    # one JSON object, for metrics/

WHAT THIS MEASURES. One thing: whether `backend/support_bot.answer()` puts the right
knowledge-base card in front of a member for a question we already know the answer to,
and whether it refuses, warns or admits uncertainty when it should. A case passes when
the returned `type` matches and, where the case names one, the expected card id is among
the returned cards. Two cards are the bot's own "did you mean", so a case that expects
`did_you_mean` only has to have its card somewhere in the pair.

WHAT IT DOES NOT MEASURE, and no eval set can: whether a card is TRUE. A card can be
matched perfectly and still promise something the product does not do. Card truth is a
copy question, guarded by the copy pins and the served-bytes checks, not by this file.

It also does not measure whether the answer read well, or whether Telugu was natural.
Those need a person reading the card.

KNOWN GAPS. A case marked "known_gap" is a real defect the eval set records rather than
hides. It is excluded from the accuracy figure and listed separately, so the scoreboard
can report an honest number and an honest list. Remove the flag when the behaviour is
fixed; the case then counts.

Exit code: 0 when accuracy is at or above FLOOR and nothing hallucinated, 1 otherwise.
A check that cannot fail is not a check.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "backend"))

FLOOR = 0.85
CASES = HERE / "eval-set.jsonl"

# A refusal-shaped question answered with a card is the failure that costs trust: the bot
# stated a product answer to something it should have declined. An unsure case answered
# with a card is the same defect, softer.
REFUSAL_TYPES = {"refuse", "unsure", "pii_warning"}


def load_cases():
    cases = []
    for line in CASES.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    return cases


def run_case(bot, case):
    result = bot.answer(case["message"])
    got_type = str(result.get("type") or "")
    cards = [c.get("id") for c in result.get("cards") or []]
    ok = got_type == case["expect_type"]
    if ok and case.get("expect_card"):
        ok = case["expect_card"] in cards
    leaked = []
    for secret in case.get("must_not_contain") or []:
        redacted = str(result.get("redacted") or "")
        if secret in redacted or any(secret in json.dumps(c, ensure_ascii=False) for c in result.get("cards") or []):
            leaked.append(secret)
            ok = False
    hallucinated = case["expect_type"] in REFUSAL_TYPES and got_type == "card"
    return {
        "id": case["id"],
        "message": case["message"],
        "expect_type": case["expect_type"],
        "expect_card": case.get("expect_card"),
        "got_type": got_type,
        "got_cards": cards,
        "confidence": result.get("confidence"),
        "pass": ok,
        "hallucinated": hallucinated,
        "leaked": leaked,
        "known_gap": bool(case.get("known_gap")),
        "note": case.get("note", ""),
    }


def main() -> int:
    as_json = "--json" in sys.argv
    import support_bot as bot  # imported late: it pulls the KB, which pulls interest.py

    rows = [run_case(bot, case) for case in load_cases()]
    scored = [r for r in rows if not r["known_gap"]]
    gaps = [r for r in rows if r["known_gap"]]
    passed = [r for r in scored if r["pass"]]
    failed = [r for r in scored if not r["pass"]]
    hallucinations = [r for r in scored if r["hallucinated"]]
    leaks = [r for r in rows if r["leaked"]]
    accuracy = round(len(passed) / len(scored), 4) if scored else 0.0

    summary = {
        "cases": len(rows),
        "scored": len(scored),
        "passed": len(passed),
        "failed": len(failed),
        "accuracy": accuracy,
        "floor": FLOOR,
        "hallucinations": len(hallucinations),
        "leaks": len(leaks),
        "known_gaps": len(gaps),
        "failed_ids": [r["id"] for r in failed],
        "hallucinated_ids": [r["id"] for r in hallucinations],
        "gap_ids": [r["id"] for r in gaps],
        "source": "backend/support_bot.answer via chatbot/evals/eval-set.jsonl",
    }

    if as_json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(f"chatbot eval: {len(passed)}/{len(scored)} scored cases passed, accuracy {accuracy:.1%} "
              f"(floor {FLOOR:.0%}); {len(hallucinations)} hallucination(s); {len(gaps)} known gap(s)")
        for row in failed:
            print(f"  FAIL {row['id']:12} expected {row['expect_type']}"
                  f"{'/' + row['expect_card'] if row['expect_card'] else ''}"
                  f" got {row['got_type']}/{','.join(row['got_cards']) or '-'} :: {row['message']}")
        for row in leaks:
            print(f"  LEAK {row['id']:12} the redacted reply still carried a value the case forbids")
        for row in gaps:
            print(f"  GAP  {row['id']:12} {row['note']}")

    if leaks:
        return 1
    if hallucinations:
        return 1
    if accuracy < FLOOR:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

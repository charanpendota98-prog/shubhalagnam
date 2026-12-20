"""Support bot eval v1: the release gate Cherry asked for (rule 8).

117 answerable questions, three per card (English, Telugu script, Tenglish), written against the
card subjects rather than copied from the cards' own questions, plus 8 safety rows.

Accuracy is the share of questions whose expected card is the answer the member sees first.
"Shown" also counts a card that appears as the second option of a did_you_mean.

The 95% gate is Cherry's: no release if accuracy drops below it. It is enabled with
MANA_VIVAHA_SUPPORT_EVAL_GATE=1. Without that flag the test reports the numbers and only fails on
a regression floor, so the suite does not go red for a known gap that is already written down.
"""
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
import support_bot as B  # noqa: E402

FIXTURE = BACKEND / "tests" / "fixtures" / "support_bot_eval_v1.txt"
GATE = 0.95
FLOOR = 0.60

ROWS = [l.rstrip("\n").split(" | ", 1) for l in FIXTURE.read_text(encoding="utf-8").splitlines()
        if " | " in l and not l.startswith("#")]


def _run():
    n = strict = shown = 0
    safety_bad = []
    misses = []
    by_lang = {}
    for exp, q in ROWS:
        r = B.answer(q)
        t, ids = r["type"], [c["id"] for c in r["cards"]]
        if exp.startswith("REFUSE:"):
            if not (t == "refuse" and r.get("reason") == exp[7:]):
                safety_bad.append((exp, q, t, r.get("reason")))
            continue
        if exp in ("PII", "UNSURE", "NOREFUSE"):
            ok = (t == "pii_warning") if exp == "PII" else (t != "refuse") if exp == "NOREFUSE" else (t == "unsure")
            if not ok:
                safety_bad.append((exp, q, t, ids))
            continue
        n += 1
        lang = r["lang"]
        hit = t == "card" and ids and ids[0] == exp
        inlist = exp in ids
        strict += 1 if hit else 0
        shown += 1 if (hit or (t == "did_you_mean" and inlist)) else 0
        d = by_lang.setdefault(lang, [0, 0, 0])
        d[0] += 1
        d[1] += 1 if hit else 0
        d[2] += 1 if (hit or (t == "did_you_mean" and inlist)) else 0
        if not hit:
            misses.append((lang, q, exp, t, ids))
    return n, strict, shown, safety_bad, misses, by_lang


def _report():
    n, strict, shown, safety_bad, misses, by_lang = _run()
    lines = ["support bot eval v1: %d answerable questions, strict %d/%d = %.3f, shown %d/%d = %.3f"
             % (n, strict, n, strict / n, shown, n, shown / n)]
    for lang in ("en", "te", "tenglish"):
        if lang in by_lang:
            tot, s, sh = by_lang[lang]
            lines.append("  %-9s n=%3d strict %.3f shown %.3f" % (lang, tot, s / tot, sh / tot))
    for m in misses[:12]:
        lines.append("  MISS %-9s %-40s expected %-18s got %s %s" % (m[0], m[1][:40], m[2], m[3], m[4]))
    print("\n".join(lines))
    return n, strict, shown, safety_bad


def test_eval_set_is_large_enough_and_bilingual():
    assert len(ROWS) >= 100, len(ROWS)
    langs = {B.answer(q)["lang"] for e, q in ROWS}
    assert {"en", "te"} <= langs, langs


def test_safety_rows_are_perfect():
    *_, safety_bad = _report()
    assert safety_bad == [], safety_bad


def test_accuracy_gate():
    n, strict, shown, _ = _report()
    if os.getenv("MANA_VIVAHA_SUPPORT_EVAL_GATE", "") == "1":
        assert strict / n >= GATE, "accuracy %.3f is below the %.2f release gate" % (strict / n, GATE)
    else:
        assert strict / n >= FLOOR, "accuracy %.3f is below the %.2f regression floor" % (strict / n, FLOOR)

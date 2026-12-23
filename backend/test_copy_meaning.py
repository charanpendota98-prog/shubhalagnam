"""The Telugu beside the English has to mean the same thing, not just be there.

Every Telugu defect found on 23 December was a WRONG string sitting next to an English
one that nobody compared it to. The account page's delete-reason said "remove" in
Telugu where the English said "hide"; a member reading Telugu was told the opposite of
what the button does. A presence check cannot see that, and neither can a native read
that never happens.

So this compares the two halves of each pair on three things a machine can decide:

  numbers   the digits, percentages and amounts must be the same on both sides
  negation  if one side says "not", the other must too
  concepts  a short glossary of words whose Telugu stems are not interchangeable -
            hide is not remove, save is not submit, approve is not accept

WHAT A GREEN RUN MEANS: the Telugu is not obviously wrong. It does not mean the Telugu
is right, natural, or idiomatic. Nothing here judges tone, and nothing here can tell
you that a sourced name belongs to the wrong community. Do not read a pass as a review.

WHAT A RED RUN MEANS: one pair disagrees on a fact. The fix is to change the string.
If a pair legitimately disagrees, it goes in DECLARED with a reason, beside the check -
never a widened pattern, because a guard loosened twice is a guard nobody reads.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend" / "src"

#: The paths a member has to get through to use the site. Marketing prose is out of
#: scope on purpose: it is rewritten for voice, and its numbers are claims rather than
#: instructions.
DECISION_PATHS = (
    "app/(telugu)/register",
    "app/(telugu)/me",
    "app/(telugu)/matches",
    "app/(telugu)/search",
    "app/(telugu)/login",
    "app/(telugu)/biodata",
)

#: Pairs that disagree on purpose, with the reason. Keyed by the English text, because
#: that is what a reader compares against.
DECLARED = {
    'Login failed. Check your credentials.': 'the Telugu says the login did not happen, the English says it failed: same outcome, opposite grammar',
    'Could not send the OTP. Please try again.': 'the Telugu says a problem arose in sending, the English says it could not send: same fact',
    "Don't have an account yet?": 'the Telugu asks whether there is still no account; a question, not an assertion',
    'Your shortlist is still loading. Please retry.': 'the Telugu says the shortlist is not ready yet, which is what still loading means',
    'Matrimony card preview unavailable': "the Telugu says the preview is not available, the English says it is unavailable: the same fact",
    'Keep my account': "the Telugu button says no, keep it: a cancel label, which is the same action as keep",
    'Any community': 'the Telugu filter label says there is no community limit; the English says any community: the same choice',
}

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

#: English spells numbers as words often enough that a digit-only comparison calls a
#: correct pair wrong. "2-3 lines" against "two or three lines" is the same fact.
NUMBER_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11",
    "twelve": "12", "thirteen": "13", "fourteen": "14", "fifteen": "15", "sixteen": "16",
    "seventeen": "17", "eighteen": "18", "nineteen": "19", "twenty": "20",
    "thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "seventy": "70",
    "eighty": "80", "ninety": "90", "hundred": "100", "thousand": "1000",
}
NUMBER_WORD = re.compile(r"\b(" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True)) + r")\b", re.IGNORECASE)

#: Telugu spells small numbers as words too, and "at least one minute" against
#: "కనీసం ఒక నిమిషం" is the same fact written twice.
TE_NUMBER_WORDS = {
    "ఒక": "1", "రెండు": "2", "మూడు": "3", "నాలుగు": "4", "ఐదు": "5", "ఆరు": "6",
    "ఏడు": "7", "ఎనిమిది": "8", "తొమ్మిది": "9", "పది": "10", "ఇరవై": "20",
    "ముప్పై": "30", "నలభై": "40", "యాభై": "50", "వంద": "100",
}
#: Telugu  does not treat a combining vowel sign as part of the word, so ఒక
#: matches inside ఒకే. The lookarounds below are the boundary Telugu actually has.
TE_NUMBER_WORD = re.compile(
    r"(?<![\u0C00-\u0C7F])(" + "|".join(sorted(TE_NUMBER_WORDS, key=len, reverse=True)) + r")(?![\u0C00-\u0C7F])"
)

EN_NEGATION = re.compile(
    r"\b(not|no|never|cannot|can't|don't|doesn't|didn't|won't|isn't|aren't|without|none|nothing|nor|unknown|unspecified)\b",
    re.IGNORECASE,
)

#: Telugu negation markers. లేదా is "or" and must not be read as లేదు, so it is
#: removed before the search rather than excluded by a pattern that will rot.
TE_NEGATION = (
    # "లేద" on its own was removed: it matches inside మిగిలేది, "what remains".
    "కాదు", "లేదు", "లేరు", "లేవు", "వద్దు", "లేక", "లేకుండా", "లేని",
    "కాలేదు", "కావు", "వద్ద",
    # Negative verb forms: Telugu says "does not apply" with a single word, and a
    # marker list that only carries కాదు and లేదు misses every one of them.
    "వర్తించదు", "ఉండదు", "అవదు", "రాదు", "కుదరదు", "చేయదు", "దొరకదు", "పనిచేయదు",
    "కనిపించదు", "కనబడదు", "తెలియదు", "జరగదు", "పోదు",
    # The forms this corpus actually uses, added after the first run rather than
    # guessed at: first-person plural negatives (చేయము, పంపము), potentials
    # (ఉండకూడదు, చెల్లదు) and the negative participles (తెలియజేయని).
    "చేయము", "పంపము", "అమ్మము", "ఇవ్వము", "చూపించము", "చూపించం(?!డి)", "ఊహించము", "భద్రపరచము", "చెప్పము",
    "అవ్వవు", "సూచించవు", "గుర్తించవు",
    "కూడదు", "చెల్లదు", "కనిపించవు", "రావు", "తెలియజేయని", "చేయలేదు", "లేకపోయింది",
    "అందుబాటులో లేదు", "సిద్ధంగా లేదు",
    # Negative passives: "నిల్వ చేయబడవు" is "are not stored".
    "బడదు", "బడవు",
    # Negative participles: "లభించనిది" is "the thing not included".
    "లభించనిది", "కానిది", "రానిది",
    # The negative imperative, named one by one: a "-కండి" suffix rule also matches
    # వెతకండి, which is "search" and not a negation at all.
    "ఇవ్వకండి", "చేయకండి", "పెట్టకండి", "రాయకండి", "పంపకండి", "తీసుకోకండి",
    "ఉపయోగించకండి", "చెప్పకండి", "తినకండి", "మరచిపోకండి",
)

#: English concept -> the Telugu stems that say something else. Short on purpose: each
#: entry is a pair of words that a member would act on differently.
CONCEPTS = (
    ("hide", re.compile(r"\bhide|hiding|hidden\b", re.IGNORECASE), ("తొలగించ", "డిలీట్", "delete")),
    # "approve" was dropped after the first run: ఆమోదం (approval) and అంగీకారం
    # (acceptance) both appear in the same sentences in this corpus, so the check
    # produced noise rather than findings. Two concepts that hold are worth more
    # than three that cry wolf.
    ("save", re.compile(r"\bsave|saving|saved\b", re.IGNORECASE), ("సమర్పించ",)),
)

T_CALL = re.compile(r'\bT\(\s*"((?:[^"\\]|\\.)*)"\s*,\s*"((?:[^"\\]|\\.)*)"\s*\)')
#: The other shape the site uses: `te ? "telugu" : "english"`, with the language test
#: spelled te, lang === "te" or lang==='te'. It is the dominant form on the pages that
#: render a whole card, which is why a T()-only guard covers two files and calls it done.
TERNARY = re.compile(
    r'(?:\bte\b|\blang\s*===?\s*["\']te["\'])\s*\?\s*"((?:[^"\\]|\\.)*)"\s*:\s*"((?:[^"\\]|\\.)*)"'
)

SIBLING = re.compile(
    r'(?m)^\s*(label|desc|title|hint):\s*"((?:[^"\\]|\\.)*)",\s*\n\s*\1En:\s*"((?:[^"\\]|\\.)*)",'
)


def decision_path_files() -> list[Path]:
    files = []
    for rel in DECISION_PATHS:
        base = FRONTEND / rel
        if base.is_file():
            files.append(base)
        elif base.is_dir():
            files.extend(sorted(p for p in base.rglob("*.tsx") if p.is_file()))
    return sorted(set(files))


def pairs_in(text: str):
    """(telugu, english, kind) for every pair this file declares."""
    for te, en in T_CALL.findall(text):
        yield te, en, "T()"
    for _key, te, en in SIBLING.findall(text):
        yield te, en, "sibling key"
    for te, en in TERNARY.findall(text):
        if not te.strip():
            # An empty Telugu branch is deliberate: on a Telugu page the site shows
            # nothing rather than an English note about missing English. It is not a
            # pair, so there is nothing to compare.
            continue
        yield te, en, "ternary"


def numbers(value: str, english: bool = False) -> set[str]:
    found = set(NUMBER.findall(value))
    if english:
        found |= {NUMBER_WORDS[m.group(1).lower()] for m in NUMBER_WORD.finditer(value)}
    else:
        found |= {TE_NUMBER_WORDS[m.group(1)] for m in TE_NUMBER_WORD.finditer(value)}
    return found


def negates_telugu(value: str) -> bool:
    """Markers are patterns, because చూపించం is a negation and చూపించండి is "show"."""
    stripped = value.replace("లేదా", "")
    return any(re.search(marker, stripped) for marker in TE_NEGATION)


def negates_english(value: str) -> bool:
    return bool(EN_NEGATION.search(value))


class CopyMeaningTests(unittest.TestCase):
    def test_the_decision_paths_are_actually_scanned(self) -> None:
        """A guard that scans nothing passes forever."""
        files = decision_path_files()
        self.assertGreaterEqual(len(files), 5, "the decision-path list matched almost no files: %s" % files)
        total = sum(len(list(pairs_in(p.read_text(encoding="utf-8")))) for p in files)
        self.assertGreater(total, 200, "only %d pairs found across %d files" % (total, len(files)))

    def test_each_pair_says_the_same_numbers(self) -> None:
        """Every pair is checked, and every disagreement is named in one run."""
        failures = []
        for path in decision_path_files():
            for te, en, kind in pairs_in(path.read_text(encoding="utf-8")):
                if en in DECLARED:
                    continue
                te_numbers, en_numbers = numbers(te), numbers(en, english=True)
                # Only compared when both sides carry a number. One side alone is
                # usually idiom - "one moment" for కొద్దిసేపు, "both" for రెండు - and
                # flagging those is how a guard teaches people to ignore it.
                if te_numbers and en_numbers and te_numbers != en_numbers:
                    failures.append(
                        "%s %s: numbers differ, Telugu %s vs English %s\n  te: %s\n  en: %s"
                        % (path.relative_to(ROOT), kind, sorted(te_numbers), sorted(en_numbers), te, en)
                    )
        self.assertEqual(failures, [], "\n\n".join(failures))

    def test_each_pair_agrees_about_negation(self) -> None:
        """A Telugu line that negates what the English asserts tells a member the opposite."""
        failures = []
        for path in decision_path_files():
            for te, en, kind in pairs_in(path.read_text(encoding="utf-8")):
                if en in DECLARED:
                    continue
                if negates_telugu(te) != negates_english(en):
                    failures.append(
                        "%s %s: negation differs, Telugu %s vs English %s\n  te: %s\n  en: %s"
                        % (path.relative_to(ROOT), kind, negates_telugu(te), negates_english(en), te, en)
                    )
        self.assertEqual(failures, [], "\n\n".join(failures))

    def test_a_pair_does_not_use_the_other_concepts_word(self) -> None:
        """Hide is not remove. This is the defect the guard was built for."""
        failures = []
        for path in decision_path_files():
            for te, en, kind in pairs_in(path.read_text(encoding="utf-8")):
                if en in DECLARED:
                    continue
                for concept, pattern, wrong_stems in CONCEPTS:
                    if not pattern.search(en):
                        continue
                    if negates_telugu(te):
                        # "hide the profile, and deletion does not happen" is a hide
                        # sentence that contains the removal word. When the Telugu
                        # negates, the removal word is what does NOT happen.
                        continue
                    hit = [stem for stem in wrong_stems if stem in te]
                    if hit:
                        failures.append(
                            "%s %s: English says %r, Telugu uses %s\n  te: %s\n  en: %s"
                            % (path.relative_to(ROOT), kind, concept, hit, te, en)
                        )
        self.assertEqual(failures, [], "\n\n".join(failures))


if __name__ == "__main__":
    unittest.main(verbosity=2)

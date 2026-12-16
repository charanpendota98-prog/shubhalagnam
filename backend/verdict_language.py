"""One place that decides whether a label claims a verdict.

The product offers exactly one astrology calculation, and the risk it carries is
that a number out of 36 reads as a verdict however the caption is worded. Two
guards existed for that: the contract test in test_ashtakoot_contract.py, which
judged a verdict word by the clause it sits in, and a check in test_wave13_full.py,
which banned the words outright. The second one broke the moment the label started
denying a verdict in so many words ("not an astrologer's verdict"), because a plain
substring check cannot tell a denial from a claim. Two guards with one blind spot,
and fixing one left the other wrong.

So the judgement lives here, once. Both tests call it, and a guard in
test_wave13_full.py fails if a third test file starts carrying its own copy of the
word list, which is how the second one drifted in the first place.

Nothing here is imported by the application: it is test logic, kept next to the
tests it serves and out of the request path.
"""

import re

# Words that read as a verdict on a marriage, in the languages the site speaks.
VERDICT_WORDS = ("perfect", "best match", "guaranteed", "will marry", "soulmate",
                 "destined", "verdict", "ఖచ్చిత", "ఉత్తమ", "హామీ", "తీర్పు")

# A word is a claim only when the clause it sits in does not deny it. These are
# the denials the label is allowed to use; anything else reads as an assertion.
NEGATIONS = ("not ", "n't", "no ", "never ", "cannot ", "కాదు", "లేదు", "వర్తించదు")

# Every one of these must be present, in its own language. Drop one and the guard
# fails: the label would then be free to assert a verdict, or to say nothing at
# all about what it is not.
REQUIRED_NEGATIONS = (
    ("label_en", "not a jathakam"),
    ("label_en", "not an astrologer's verdict"),
    ("label_te", "జాతకం కాదు"),
    ("label_te", "జ్యోతిష్యుల తీర్పు కాదు"),
)


def clauses(text):
    """Split into the smallest statements a reader hears as separate claims."""
    parts = re.split(r"[.!?।]+|,|;| and | but | మరియు ", text or "")
    return [part.strip() for part in parts if part and part.strip()]


def asserted_verdicts(text):
    """Verdict words being claimed rather than denied, with the clause they are in."""
    asserted = []
    for clause in clauses(text):
        low = clause.lower()
        if not any(word in low for word in VERDICT_WORDS):
            continue
        if any(negation in low for negation in NEGATIONS):
            continue
        for word in VERDICT_WORDS:
            if word in low:
                asserted.append((word, clause))
    return asserted


def label_of(result):
    """The two label strings a calculation result carries, joined."""
    return (result.get("label_en") or "") + (result.get("label_te") or "")


def assert_label_is_not_a_verdict(result):
    """Raise AssertionError with the offending clause when a label claims a verdict."""
    asserted = asserted_verdicts(label_of(result))
    if asserted:
        word, clause = asserted[0]
        raise AssertionError(f"the label claims a verdict with {word!r} in {clause!r}")
    for field, phrase in REQUIRED_NEGATIONS:
        if phrase not in (result.get(field) or ""):
            raise AssertionError(f"{field} no longer says {phrase!r}")
    return True


def guards_reimplementing_verdict_words(root="."):
    """Test files that define their own tuple or list of verdict words.

    A guard that keeps its own copy of the word list cannot inherit a fix made
    here, which is how the second guard drifted from the first. This looks for a
    tuple or list literal holding three or more verdict words, so prose in a
    comment or a sentence in a test does not count, and only a real re-implementation
    does.
    """
    import pathlib

    offenders = []
    for path in sorted((pathlib.Path(root) / "backend").glob("test_*.py")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for index, line in enumerate(lines):
            match = re.match(r"\s*[A-Za-z_][A-Za-z0-9_]*\s*=\s*[([{]", line)
            if not match:
                continue
            block = [line]
            for follow in lines[index + 1:index + 12]:
                block.append(follow)
                if re.search(r"[)\]}]\s*$", follow.strip()):
                    break
            literal = " ".join(block)
            hits = sum(1 for word in VERDICT_WORDS if word in literal)
            if hits >= 3:
                offenders.append(f"{path}:{index + 1}")
                break
    return offenders

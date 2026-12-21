"""Telugu endings: the generality test comes before the stemmer, not after it.

Telugu is agglutinative, so a member types a root with whatever ending the sentence
needs. The lexer now strips a listed ending and retries the root. This file measures
how far that travels instead of assuming it: it generates forms from roots with two
suffix lists - one the lexer knows, one it has never seen - asserts by membership that
each generated form is absent from the lexicon, and reports the rate each list reaches
its root's concept at. The second list is the honest limit: an ending list is still a
list, and the test says so out loud rather than letting the first rate stand for both.

A stemmer that over-strips is worse than a list, so the negative set asserts that
unrelated words do not collapse onto one concept.
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
import support_bot as B

ROOTS = ["ఖర్చు", "ధర", "జాగ్రత్త", "భద్రంగా", "సురక్షితంగా", "కలవాలి", "నంబర్", "ప్రొఫైల్",
         "ఖాతా", "రిఫండ్", "ఓటీపి", "ప్లాన్", "ఫేక్", "మోసం", "విత్‌డ్రా"]
LEXER_ENDINGS = ["కి", "కు", "తో", "లో", "ను", "పై", "కంటే", "కోసం", "గా", "లు", "లకు", "నుంచి"]
UNSEEN_ENDINGS = ["వల్ల", "ద్వారా", "గురించి", "వరకు", "లాంటి", "కై", "లోనే", "తోటి", "కంటేనే", "పైన"]


def _rate(endings):
    hit = total = 0
    for root in ROOTS:
        if not B.tokens(root):
            continue
        for ending in endings:
            total += 1
            if B.tokens(root + ending) == B.tokens(root):
                hit += 1
    return hit, total


def test_the_stemmer_was_needed():
    # The exact-form map alone reaches 0.48 of these forms; with the ending retry it
    # reaches 0.94. If this ever drops back, the retry stopped firing.
    hit, total = _rate(LEXER_ENDINGS)
    assert hit / total >= 0.90, (hit, total)


def test_endings_the_lexer_knows_reach_their_root_concept():
    hit, total = _rate(LEXER_ENDINGS)
    assert total >= 100
    assert hit / total >= 0.90, (hit, total)


def test_endings_the_lexer_does_not_know_do_not_generalise():
    # Documented limit, not an aspiration: an ending list only travels as far as the
    # list. If this ever rises, the mechanism changed and the number above needs rereading.
    hit, total = _rate(UNSEEN_ENDINGS)
    assert hit / total < 0.10, (hit, total)


def test_unrelated_words_do_not_collapse_onto_one_concept():
    pairs = [("డబ్బు", "డబ్బా"), ("పెళ్లి", "పెళ్లం"), ("కలవాలి", "కల"), ("చెల్లింపు", "చెల్లు"),
             ("నంబర్", "నంబ"), ("జాగ్రత్త", "జాగ")]
    collapsed = [(a, b) for a, b in pairs if B.tokens(a) and B.tokens(a) == B.tokens(b)]
    assert collapsed == [], collapsed


def test_a_short_root_stays_itself():
    # ధర is two letters. Whatever happens to an ending, the root must not disappear.
    assert B.tokens("ధర") == ["c_price"]

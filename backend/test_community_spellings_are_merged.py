"""One community offered under two spellings, and the save that would reject a member's own value.

FIVE LABELS ARE ONE COMMUNITY PRINTED TWICE: Moghal/Mughal, Shaik/Sheikh, Sayyad/Syed,
Labbi/Labbai, and Noorbasha/Dudekula - the last being a second NAME rather than a spelling,
which is why it carries its own reason in the catalogue rather than being folded in silently.

Three readers have to resolve them, and this file pins all three:
  1. the catalogue knows which label survives, and why;
  2. the compatibility overlap compares on the surviving label, so a preference written
     Shaik matches a profile written Sheikh - WITHOUT widening anything else;
  3. both save routes accept a retired label, because a profile created before the merge
     can hold one and a 400 on its next save would be worse than the duplicate was.

THE THIRD IS THE ONE THAT MATTERS AND THE ONE EASIEST TO LOSE. A change written from the
catalogue alone drops it, because the catalogue looks finished once the duplicates are gone
and nothing there mentions validation. So it is asserted by name, in the source, as well as
by behaviour where the framework allows.

pytest function, deliberately: run as a script this file executes nothing and exits 0.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import community_catalog as CC
import match_fit as MF

BACKEND = os.path.dirname(os.path.abspath(__file__))
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


def test_the_catalogue_names_the_surviving_label_for_every_retired_spelling():
    expected = {
        "Moghal": "Mughal",
        "Shaik": "Sheikh",
        "Sayyad": "Syed",
        "Labbi": "Labbai",
        "Noorbasha": "Dudekula",
    }
    for retired, surviving in expected.items():
        check(f"{retired} resolves to {surviving}", CC.canonical_retired(retired) == surviving,
              CC.canonical_retired(retired))
    check("a live label is unchanged", CC.canonical_retired("Sheikh") == "Sheikh")


def test_a_retired_label_is_not_offered_but_is_accepted_on_save():
    offered = CC.subcastes_for("Muslim", "Dudekula")
    retired = CC.retired_subcastes_for("Muslim", "Dudekula")
    check("Noorbasha is no longer offered under Dudekula", "Noorbasha" not in offered, str(offered))
    check("Noorbasha is accepted under Dudekula", "Noorbasha" in retired, str(retired))
    check("retired labels belong to their own parent only",
          CC.retired_subcastes_for("Muslim", "Sheikh") == ["Shaik"],
          str(CC.retired_subcastes_for("Muslim", "Sheikh")))
    check("no retired sub-castes for a Hindu community",
          CC.retired_subcastes_for("Hindu", "Reddy") == [])


def test_the_overlap_compares_on_the_surviving_label():
    for retired, surviving in (("Shaik", "Sheikh"), ("Sheikh", "Shaik"), ("Moghal", "Mughal"),
                               ("Labbai", "Labbi"), ("Noorbasha", "Dudekula")):
        check(f"{retired} matches {surviving}", MF.community_overlap(retired, [surviving]))
    # AND NOTHING ELSE MOVES. These two are the standing rule: a spelling variant matches,
    # a narrower community does not match a wider one, in either direction.
    check("Yadav still matches Yadava", MF.community_overlap("Yadav", ["Yadava"]))
    check("Arya Vysya does NOT match Vysya", not MF.community_overlap("Arya Vysya", ["Vysya"]))
    check("Vysya does NOT match Arya Vysya", not MF.community_overlap("Vysya", ["Arya Vysya"]))


def test_both_save_routes_accept_a_retired_sub_caste():
    source = open(os.path.join(BACKEND, "main.py"), encoding="utf-8").read()
    occurrences = len(re.findall(r"community_subcastes_for\(religion, caste\)\s*\n\s*\+ retired_subcastes_for\(religion, caste\)", source))
    check("both save routes concatenate offered + retired", occurrences == 2, str(occurrences))
    check("the retired list is imported, not re-implemented",
          "from community_catalog import retired_subcastes_for" in source)


def test_all_checks_passed():
    failed = [name for name, ok in checks if not ok]
    assert not failed, "failed: " + "; ".join(failed)

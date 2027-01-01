"""The community rule, in one place, with the two failures it used to have.

The gate decides a community match by OVERLAP over a list; the why-sheet explained it by
comparing a single value from a different field. Two consequences, both measured on the
code before this test existed:

  * a member who chose two communities was told the candidate's community DIFFERS for a
    candidate the gate had admitted on one of her own choices - the sheet read the
    singular key, which a list makes empty, and fell back to the legacy free-text field;
  * the overlap itself matched by substring in both directions, so "Arya Vysya" matched a
    preference of "Vysya" and "Vysya" matched a preference of "Arya Vysya". A narrower
    community is not a spelling variant of a wider one, and treating it as one widens who
    a member sees without her saying so.

Run directly with ``python test_community_overlap_rule.py``.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "community-overlap-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import match_fit  # noqa: E402
import main  # noqa: E402
import topmatch  # noqa: E402


class TheCommunityRule(unittest.TestCase):
    def test_a_spelling_variant_is_the_same_community(self):
        self.assertTrue(match_fit.community_overlap("Yadav", ["Yadava"]))
        self.assertTrue(match_fit.community_overlap("Yadava", ["Yadav"]))

    def test_a_narrower_community_is_not_a_variant_of_a_wider_one(self):
        self.assertFalse(match_fit.community_overlap("Arya Vysya", ["Vysya"]))
        self.assertFalse(match_fit.community_overlap("Vysya", ["Arya Vysya"]))

    def test_a_narrower_community_inside_a_list_does_not_match_the_wider_entry(self):
        self.assertFalse(match_fit.community_overlap("Arya Vysya", ["Reddy", "Vysya"]))
        # ... but the entry that IS hers still matches.
        self.assertTrue(match_fit.community_overlap("Arya Vysya", ["Reddy", "Arya Vysya"]))

    def test_an_identical_community_matches(self):
        self.assertTrue(match_fit.community_overlap("Vysya", ["Vysya"]))
        self.assertTrue(match_fit.community_overlap("Reddy", ["Reddy", "Kamma"]))

    def test_a_community_she_did_not_choose_does_not_match(self):
        self.assertFalse(match_fit.community_overlap("Vysya", ["Reddy", "Kamma"]))

    def test_nothing_stated_is_not_a_refusal(self):
        self.assertTrue(match_fit.community_overlap("Vysya", []))
        self.assertTrue(match_fit.community_overlap("", ["Vysya"]))
        self.assertTrue(match_fit.community_overlap("Vysya", ["Any"]))
        self.assertTrue(match_fit.community_overlap("Vysya", ["no bar"]))

    def test_the_gate_uses_the_same_rule(self):
        # main._has_overlap is the gate's helper; it must not carry a second copy.
        self.assertFalse(main._has_overlap("Arya Vysya", ["Vysya"]))
        self.assertTrue(main._has_overlap("Yadav", ["Yadava"]))
        self.assertTrue(main._has_overlap("Reddy", ["Reddy", "Kamma"]))


class TheWhySheet(unittest.TestCase):
    """The sheet must say the truth about the match the gate made."""

    def sheet(self, prefs, candidate, user_extra=None):
        user = {"tsap_id": "MVCX00001", "caste": "Vysya", "exp_caste": "Vysya"}
        user.update(user_extra or {})
        user["exp_filters"] = prefs
        rows = topmatch._preference_comparisons(user, candidate)
        return {row["key"]: row for row in rows}.get("caste")

    def test_two_communities_are_both_matches(self):
        prefs = {"castes": ["Reddy", "Kamma"]}
        for community in ("Reddy", "Kamma"):
            row = self.sheet(prefs, {"caste": community})
            self.assertIsNotNone(row, "the sheet has a community row for a stated preference")
            self.assertEqual(row["status"], "met", f"{community} is one of the two she chose")

    def test_a_community_she_did_not_choose_differs(self):
        row = self.sheet({"castes": ["Reddy", "Kamma"]}, {"caste": "Vysya"})
        self.assertEqual(row["status"], "not_met")

    def test_the_legacy_single_value_still_reads(self):
        # A member whose preferences predate the list keeps the old field.
        row = self.sheet({}, {"caste": "Vysya"}, {"exp_caste": "Vysya"})
        self.assertEqual(row["status"], "met")

    def test_a_spelling_variant_reads_as_a_match(self):
        row = self.sheet({"castes": ["Yadava"]}, {"caste": "Yadav"})
        self.assertEqual(row["status"], "met")


if __name__ == "__main__":
    unittest.main(verbosity=2)

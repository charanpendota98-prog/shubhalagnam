"""A record with no tsap_id has no member to ask about, so nothing may be quoted.

The wrapper resolves birth visibility from the two records' ids. When either id was
missing it returned an empty hidden set, which means NO stripping: the raw scorer
composed "Profiles list different birth star values: X and Y" for two records it
could not check. Every route passes records from _find_user, which carry an id, so
this was reachable through the one surface where a caller supplies the dicts itself
and through any future caller that forgets the id.

The fixture allowance is now a line in a test rather than a property of a missing
field: idless_comparisons_allowed().
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import profile_grants as G
import topmatch as TM


def birth_keys():
    return set(G.BIRTH_DETAIL_KEYS)


class NoIdHidesEverything(unittest.TestCase):
    def test_both_records_without_an_id_hide_every_birth_key(self):
        self.assertEqual(TM._birth_keys_hidden({"star": "Ashwini"}, {"star": "Bharani"}),
                         birth_keys())

    def test_one_missing_id_is_enough(self):
        self.assertEqual(
            TM._birth_keys_hidden({"tsap_id": "MV-ID-ONE"}, {"star": "Bharani"}),
            birth_keys())
        self.assertEqual(
            TM._birth_keys_hidden({"star": "Ashwini"}, {"tsap_id": "MV-ID-TWO"}),
            birth_keys())

    def test_the_prose_does_not_quote_a_star_it_could_not_check(self):
        result = TM.score_match_v2({"star": "Ashwini", "district": "Hyderabad"},
                                   {"star": "Bharani", "district": "Hyderabad"})
        text = " ".join(result.get("observations", []) + result.get("differences", []))
        self.assertNotIn("Ashwini", text)
        self.assertNotIn("Bharani", text)
        # The rest of the comparison still works: hiding is about birth keys, not about
        # refusing to compare two records that have no id.
        self.assertIn("Hyderabad", text)


class TheFixturePathIsExplicit(unittest.TestCase):
    def test_the_escape_is_opt_in_and_only_inside_the_block(self):
        before = TM._birth_keys_hidden({}, {})
        with TM.idless_comparisons_allowed():
            inside = TM._birth_keys_hidden({}, {})
        after = TM._birth_keys_hidden({}, {})
        self.assertEqual(before, birth_keys())
        self.assertEqual(inside, frozenset())
        self.assertEqual(after, birth_keys())

    def test_a_fixture_can_still_read_the_prose_it_asked_for(self):
        with TM.idless_comparisons_allowed():
            result = TM.score_match_v2({"star": "Ashwini"}, {"star": "Bharani"})
        text = " ".join(result.get("observations", []) + result.get("differences", []))
        self.assertIn("Ashwini", text)


class RealRecordsAreUnaffected(unittest.TestCase):
    def test_two_members_in_the_default_public_mode_still_compare(self):
        a = {"tsap_id": "MV-ID-PUBLIC-A", "star": "Ashwini"}
        b = {"tsap_id": "MV-ID-PUBLIC-B", "star": "Bharani"}
        self.assertEqual(TM._birth_keys_hidden(a, b), frozenset())
        result = TM.score_match_v2(a, b)
        text = " ".join(result.get("observations", []) + result.get("differences", []))
        self.assertIn("Ashwini", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)

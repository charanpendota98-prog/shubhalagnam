"""The engine path must inherit the distinctions the legacy path already makes.

match_fit.choice_rows was built after these rules were learned on the older
comparison path and never inherited them, so on the engine path a stored form
default compared as a member's choice, a blank candidate field and a stated but
unreadable value produced the same sentence, and a range was worded as a list.
Each test here names the distinction and the behaviour that is right.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import match_fit as MF
import topmatch as TM

BASE_CAND = {"religion": "Hindu", "age": 27, "caste": "Kamma", "marital_status": "Never Married",
             "district": "Hyderabad", "state": "TS", "education": "B.Tech",
             "job": "Software Engineer", "diet": "Vegetarian", "height": "5'6\"", "salary": "50000"}


def cand(**kw):
    base = dict(BASE_CAND)
    base.update(kw)
    return base


def rows(prefs, candidate, religion="Hindu"):
    user = {"religion": religion, "partner_preferences": prefs}
    return TM._engine_preference_rows(user, candidate)


def keys(prefs, candidate):
    return [r["engine_key"] for r in rows(prefs, candidate)]


class TestStatesDefaultIsNotAChoice(unittest.TestCase):
    """partner_preferences["states"] defaults to ["TS","AP"] for every member;
    states_explicit says whether the member answered. A default must not compare."""

    def test_stored_default_earns_no_states_row(self):
        prefs = {"states": ["TS", "AP"], "districts": ["Hyderabad"], "states_explicit": False}
        self.assertNotIn("states", keys(prefs, cand()))

    def test_explicit_choice_still_compares(self):
        prefs = {"states": ["TS"], "states_explicit": True}
        got = rows(prefs, cand(state="AP"))
        states = [r for r in got if r["engine_key"] == "states"]
        self.assertEqual(len(states), 1)
        self.assertEqual(states[0]["status"], "not_met")


class TestBlankIsNotAnUnreadableValue(unittest.TestCase):
    def test_blank_candidate_field_earns_no_sentence(self):
        prefs = {"districts": ["Hyderabad"]}
        self.assertEqual(rows(prefs, cand(district="")), [])

    def test_stated_value_still_gets_a_sentence(self):
        prefs = {"districts": ["Hyderabad"]}
        got = rows(prefs, cand(district="Kurnool"))
        self.assertEqual(len(got), 1)
        self.assertNotIn("has not listed", got[0]["note"])

    def test_unreadable_income_is_worded_as_the_range(self):
        prefs = {"min_salary": "50000"}
        got = rows(prefs, cand(salary="40000-60000"))
        self.assertEqual(len(got), 1)
        self.assertIn("crosses", got[0]["note"])
        self.assertNotIn("has not listed", got[0]["note"])


class TestTheCardCountsSentences(unittest.TestCase):
    """checked is what the engine looked at; shown is how many of those produced
    a sentence. The card line reads shown, so it cannot claim a comparison the
    sheet does not print."""

    def test_a_blank_field_is_checked_but_not_shown(self):
        prefs = {"districts": ["Hyderabad"], "diet": "Vegetarian"}
        r = MF.evaluate_fit(prefs, cand(district=""), viewer_religion="Hindu",
                            confirmed=["districts", "diet"])
        self.assertEqual((r["checked"], r["shown"]), (2, 1))

    def test_a_stated_field_is_both(self):
        prefs = {"districts": ["Hyderabad"]}
        r = MF.evaluate_fit(prefs, cand(), viewer_religion="Hindu", confirmed=["districts"])
        self.assertEqual((r["checked"], r["shown"]), (1, 1))

    def test_an_unreadable_value_is_shown_because_it_gets_a_sentence(self):
        prefs = {"min_salary": "50000"}
        r = MF.evaluate_fit(prefs, cand(salary="40000-60000"), viewer_religion="Hindu",
                            confirmed=["min_salary"])
        self.assertEqual((r["checked"], r["shown"]), (1, 1))


class TestARangeIsWordedAsARange(unittest.TestCase):
    def test_height_outside_the_range_is_not_a_list_miss(self):
        prefs = {"height_min": "5'0\"", "height_max": "5'4\""}
        got = rows(prefs, cand(height="5'6\""))
        self.assertEqual(len(got), 1)
        self.assertIn("outside", got[0]["note"])
        self.assertNotIn("one of your", got[0]["note"])

    def test_height_inside_the_range(self):
        prefs = {"height_min": "5'0\"", "height_max": "5'8\""}
        got = rows(prefs, cand(height="5'6\""))
        self.assertEqual(len(got), 1)
        self.assertIn("within", got[0]["note"])


if __name__ == "__main__":
    unittest.main()

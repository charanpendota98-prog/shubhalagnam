"""Matching engine v4: what the ranking does, not that the functions run.

Each test here states a behaviour a member can feel: several acceptable values
per choice, must-have versus nice-to-have, one faith's fields never scored for
another faith, and the same order every time for the same profiles.
"""
import itertools
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import match_fit as MF


def cand(**kw):
    base = {"tsap_id": "C1", "religion": "Hindu", "age": 27, "caste": "Kamma",
            "marital_status": "Never Married", "district": "Hyderabad", "state": "TS",
            "education": "B.Tech", "job": "Software Engineer", "diet": "Vegetarian",
            "height": "5'6\"", "created_at": "2026-12-01T00:00:00", "completeness": 80}
    base.update(kw)
    return base


def prefs(**kw):
    base = {"age_min": 24, "age_max": 32, "castes": ["Kamma", "Reddy"],
            "marital_statuses": ["Never Married"], "districts": ["Hyderabad", "Warangal"],
            "educations": ["B.Tech / B.E.", "M.Tech / M.E."], "diet": "Vegetarian"}
    base.update(kw)
    return base


ALL = ["districts", "educations", "diet"]


class TestMultiSelect(unittest.TestCase):
    """A member may accept several values for one choice; any one of them counts."""

    def test_any_one_of_the_accepted_values_matches(self):
        for district in ("Hyderabad", "Warangal"):
            r = MF.evaluate_fit(prefs(), cand(district=district), viewer_religion="Hindu",
                                confirmed=["districts"])
            self.assertEqual(r["checks"][0]["status"], "met", district)
        r = MF.evaluate_fit(prefs(), cand(district="Karimnagar"), viewer_religion="Hindu",
                            confirmed=["districts"])
        self.assertEqual(r["checks"][0]["status"], "differs")

    def test_several_values_do_not_inflate_the_count(self):
        """One choice is one point, however many values the member accepts."""
        wide = MF.evaluate_fit(prefs(districts=["Hyderabad", "Warangal", "Karimnagar", "Nizamabad"]),
                               cand(district="Hyderabad"), viewer_religion="Hindu",
                               confirmed=["districts"])
        narrow = MF.evaluate_fit(prefs(districts=["Hyderabad"]), cand(district="Hyderabad"),
                                 viewer_religion="Hindu", confirmed=["districts"])
        self.assertEqual((wide["matched"], wide["checked"]), (narrow["matched"], narrow["checked"]))
        self.assertEqual(wide["checked"], 1)

    def test_the_community_gate_accepts_any_listed_community(self):
        for caste in ("Kamma", "Reddy"):
            self.assertTrue(MF.evaluate_fit(prefs(), cand(caste=caste),
                                            viewer_religion="Hindu")["eligible"], caste)
        self.assertFalse(MF.evaluate_fit(prefs(), cand(caste="Kapu"),
                                         viewer_religion="Hindu")["eligible"])


class TestMustHaveVersusNiceToHave(unittest.TestCase):
    def test_a_nice_to_have_miss_is_unknown_and_never_hides(self):
        r = MF.evaluate_fit(prefs(), cand(district=""), viewer_religion="Hindu",
                            confirmed=["districts"])
        self.assertTrue(r["eligible"])
        self.assertEqual(r["checks"][0]["status"], "unknown")
        self.assertEqual(r["hidden_not_listed"], [])

    def test_a_must_have_miss_hides_and_is_counted(self):
        r = MF.evaluate_fit(prefs(), cand(caste=""), viewer_religion="Hindu",
                            confirmed=ALL, must_have=["castes"])
        self.assertFalse(r["eligible"])
        self.assertEqual(r["hidden_not_listed"], ["castes"])
        self.assertEqual(r["reason"], "castes")

    def test_a_must_have_never_becomes_a_point(self):
        """Marking a field must-have must not add to the count: gates are not points."""
        plain = MF.evaluate_fit(prefs(), cand(), viewer_religion="Hindu", confirmed=ALL)
        musted = MF.evaluate_fit(prefs(), cand(), viewer_religion="Hindu", confirmed=ALL,
                                 must_have=["castes"])
        self.assertEqual((plain["matched"], plain["checked"]), (musted["matched"], musted["checked"]))

    def test_a_must_have_that_fails_a_hard_gate_is_not_reported_as_unlisted(self):
        r = MF.evaluate_fit(prefs(), cand(caste="", age=45), viewer_religion="Hindu",
                            confirmed=ALL, must_have=["castes"])
        self.assertFalse(r["eligible"])
        self.assertEqual(r["hidden_not_listed"], [])
        self.assertEqual(r["reason"], "age")


class TestFaithScoping(unittest.TestCase):
    """A member of one faith is never scored on another faith's fields."""

    def test_hindu_fields_are_invisible_to_a_muslim_viewer(self):
        p = prefs(confirmed=["stars", "rasis", "dosham", "gothram_exclude", "diet"],
                  stars=["Rohini"], rasis=["Vrishabha"], dosham="No", gothram_exclude=True)
        r = MF.evaluate_fit(p, cand(religion="Muslim", caste="Sheikh", star="Rohini",
                                    dosham="No"), viewer_religion="Muslim",
                            confirmed=p["confirmed"])
        self.assertEqual({c["key"] for c in r["checks"]}, {"diet"})

    def test_sects_belong_to_muslim_members_only(self):
        self.assertIn("sects", MF.keys_for("Muslim"))
        self.assertNotIn("sects", MF.keys_for("Hindu"))
        self.assertNotIn("sects", MF.keys_for("Christian"))
        p = prefs(confirmed=["sects"], sects=["Sunni"])
        muslim = MF.evaluate_fit(p, cand(religion="Muslim", caste="Sheikh", sect="Sunni"),
                                 viewer_religion="Muslim", confirmed=["sects"])
        self.assertEqual(muslim["checks"][0]["status"], "met")
        hindu = MF.evaluate_fit(p, cand(religion="Hindu", sect="Sunni"),
                                viewer_religion="Hindu", confirmed=["sects"])
        self.assertTrue(hindu["eligible"])
        self.assertEqual(hindu["checks"], [])        # a Muslim field, never counted for a Hindu

    def test_a_muslim_member_keeps_the_biradari_and_the_sect_apart(self):
        p = prefs(castes=["Sheikh", "Qureshi"], confirmed=["sects"], sects=["Sunni"])
        r = MF.evaluate_fit(p, cand(religion="Muslim", caste="Qureshi", sect="Shia"),
                            viewer_religion="Muslim", confirmed=["sects"])
        self.assertTrue(r["eligible"])               # biradari accepted
        self.assertEqual(r["checks"][0]["status"], "differs")   # sect not accepted

    def test_sub_caste_is_hindu_only_and_denomination_is_the_christian_community(self):
        self.assertIn("sub_castes", MF.keys_for("Hindu"))
        self.assertNotIn("sub_castes", MF.keys_for("Christian"))
        self.assertEqual(MF.community_label("Christian"), "denomination")
        self.assertEqual(MF.community_label("Muslim"), "biradari")
        self.assertEqual(MF.community_label("Hindu"), "caste")
        p = prefs(castes=["CSI"], confirmed=["sub_castes"], sub_castes=["Vaidiki"])
        r = MF.evaluate_fit(p, cand(religion="Christian", caste="CSI", sub_caste="Vaidiki"),
                            viewer_religion="Christian", confirmed=["sub_castes"])
        self.assertTrue(r["eligible"])
        self.assertEqual(r["checks"], [])            # a Hindu field, not counted for a Christian

    def test_an_unstated_religion_borrows_no_faiths_rule(self):
        self.assertFalse(MF.field_applies("stars", ""))
        self.assertFalse(MF.field_applies("sects", ""))
        self.assertTrue(MF.field_applies("districts", ""))

    def test_another_faiths_community_choice_is_reported_and_never_empties_the_page(self):
        """A Hindu label in a Muslim member's preferences can never match anyone.

        Honouring it would show nobody, and the member would not know why. The
        engine reports it and leaves it out of the gate."""
        p = prefs(castes=["Kamma", "Reddy"], confirmed=["districts"])
        r = MF.evaluate_fit(p, cand(religion="Muslim", caste="Sheikh"),
                            viewer_religion="Muslim")
        self.assertTrue(r["eligible"])
        self.assertEqual(sorted(r["stale_community_choices"]), ["Kamma", "Reddy"])
        self.assertEqual(MF.foreign_community_choices({"castes": ["Sheikh"]}, "Muslim"), [])
        # a self-described label that is in no list is never called foreign
        self.assertEqual(MF.foreign_community_choices({"castes": ["Kamma (Telangana)"]}, "Muslim"), [])

    def test_community_vocabulary_comes_from_the_same_list_registration_offers(self):
        """The engine must offer exactly what registration offers, per faith.

        It must NOT be asserted that the lists share no label. Main's Christian
        list carries caste backgrounds on purpose (Telugu Christians often keep
        one: "Kamma", "Madiga", "Mala" are in matchpro's Christian list), so
        label disjointness is not the property. What is faith-scoped is the
        FIELD - star, rasi, gothram, dosham, sect - never the community label.
        """
        import matchpro as MP
        for faith in ("Hindu", "Muslim", "Christian"):
            self.assertEqual(MF.community_vocab(faith), list(MP.castes_for(faith)["castes"]), faith)
        self.assertIn("Sheikh", MF.community_vocab("Muslim"))  # sanity: list is real
        self.assertIn("Converted Christian", MF.community_vocab("Christian"))


class TestRankingBehaviour(unittest.TestCase):
    def pool(self, n=40, seed=7):
        rnd = random.Random(seed)
        out = []
        for i in range(n):
            out.append(cand(
                tsap_id="C%03d" % i,
                district=rnd.choice(["Hyderabad", "Warangal", "Karimnagar", ""]),
                education=rnd.choice(["B.Tech", "M.Tech", "MBA", ""]),
                diet=rnd.choice(["Vegetarian", "Non-Vegetarian", ""]),
                created_at="2026-12-%02dT00:00:00" % (1 + i % 28),
                completeness=rnd.choice([20, 60, 90]),
            ))
        return out

    def order(self, rows):
        return [item["candidate"]["tsap_id"] for item in
                MF.order_candidates(prefs(), rows, viewer_religion="Hindu",
                                    confirmed=ALL, best_fit=True)["items"]]

    def test_the_order_is_the_same_however_the_store_holds_the_rows(self):
        rows = self.pool()
        expected = self.order(rows)
        rnd = random.Random(11)
        for _ in range(5):
            shuffled = list(rows)
            rnd.shuffle(shuffled)
            self.assertEqual(self.order(shuffled), expected)

    def test_two_runs_over_the_same_input_are_identical(self):
        rows = self.pool()
        self.assertEqual(self.order(rows), self.order(list(rows)))

    def test_count_first_then_percent_then_completeness(self):
        """A profile matching 2 of 3 outranks one matching 1 of 3, whatever else it hides."""
        two_of_three = cand(tsap_id="A", district="Hyderabad", education="MBA", diet="",
                            created_at="2026-11-01T00:00:00", completeness=10)
        one_of_three = cand(tsap_id="B", district="Karimnagar", education="B.Sc", diet="Non-Vegetarian",
                            created_at="2026-12-20T00:00:00", completeness=100)
        ordered = self.order([one_of_three, two_of_three])
        self.assertEqual(ordered, ["A", "B"])

    def test_a_tie_on_every_scored_field_falls_back_to_recency_then_id(self):
        older = cand(tsap_id="Z9", created_at="2026-12-01T00:00:00")
        newer = cand(tsap_id="A1", created_at="2026-12-05T00:00:00")
        self.assertEqual(self.order([older, newer]), ["A1", "Z9"])
        same_day = cand(tsap_id="A2", created_at="2026-12-05T00:00:00")
        self.assertEqual(self.order([same_day, newer]), ["A2", "A1"])

    def test_the_reason_carries_the_values_the_verdict_was_read_from(self):
        r = MF.evaluate_fit(prefs(districts=["Hyderabad", "Warangal"]),
                            cand(district="Karimnagar"), viewer_religion="Hindu",
                            confirmed=["districts"])
        self.assertEqual(r["checks"][0], {"key": "districts", "status": "differs",
                                          "chose": ["Hyderabad", "Warangal"],
                                          "listed": "Karimnagar"})

    def test_gothram_exclusion_reads_my_own_gothram_from_my_profile(self):
        p = prefs(confirmed=["gothram_exclude"], gothram_exclude=True)
        same = MF.evaluate_fit(p, cand(gothram="Kashyapa"), viewer_religion="Hindu",
                               viewer={"gothram": "Kashyapa"}, confirmed=["gothram_exclude"])
        other = MF.evaluate_fit(p, cand(gothram="Bharadwaja"), viewer_religion="Hindu",
                                viewer={"gothram": "Kashyapa"}, confirmed=["gothram_exclude"])
        self.assertEqual(same["checks"][0]["status"], "differs")
        self.assertEqual(other["checks"][0]["status"], "met")

    def test_no_member_can_be_ranked_by_their_own_private_choices(self):
        """Two identical candidates differ only in what THEY want; the order must not move."""
        a = cand(tsap_id="A", created_at="2026-12-01T00:00:00")
        b = cand(tsap_id="B", created_at="2026-12-01T00:00:00")
        b["partner_preferences"] = {"castes": ["Reddy"], "confirmed": ["castes"], "must_have": ["castes"]}
        self.assertEqual(self.order([a, b]), self.order([b, a]))


if __name__ == "__main__":
    unittest.main()


class TestMemberControlsReligion(unittest.TestCase):
    """The member decides whether they see other faiths; the default is their own.

    Every serious site in this category asks religion as a preference with the
    default on, not as an operator flag. This is that rule in the engine: absent
    means own faith only, an explicit true opens the list, and another faith's
    profile never outranks one of the member's own.
    """

    def test_absent_means_own_faith_only(self):
        r = MF.evaluate_fit(prefs(), cand(religion="Muslim", caste="Sheikh"),
                            viewer_religion="Hindu")
        self.assertFalse(r["eligible"])
        self.assertEqual(r["reason"], "religion")

    def test_an_explicit_opt_in_shows_another_faith_and_marks_it(self):
        p = prefs(show_other_religions=True, castes=["Kamma", "Sheikh"])
        r = MF.evaluate_fit(p, cand(religion="Muslim", caste="Sheikh"), viewer_religion="Hindu",
                            confirmed=["districts"])
        self.assertTrue(r["eligible"])
        self.assertTrue(r["other_religion"])
        self.assertEqual(r["checks"][0]["status"], "met")

    def test_a_cross_faith_pair_is_never_scored_on_one_faiths_fields(self):
        p = prefs(show_other_religions=True, castes=["Kamma", "Sheikh"],
                  confirmed=["stars", "dosham", "sects", "districts"],
                  stars=["Rohini"], dosham="No", sects=["Sunni"])
        r = MF.evaluate_fit(p, cand(religion="Muslim", caste="Sheikh", star="Rohini",
                                    dosham="No", sect="Sunni", district="Hyderabad"),
                            viewer_religion="Hindu", confirmed=p["confirmed"])
        self.assertEqual({c["key"] for c in r["checks"]}, {"districts"})

    def test_own_faith_always_outranks_another_faith_however_it_scores(self):
        p = prefs(show_other_religions=True, castes=["Kamma", "Sheikh"])
        own = cand(tsap_id="OWN", district="Karimnagar", education="B.Sc", diet="Non-Vegetarian",
                   created_at="2026-11-01T00:00:00", completeness=5)
        other = cand(tsap_id="OTHER", religion="Muslim", caste="Sheikh", district="Hyderabad",
                     education="B.Tech", diet="Vegetarian",
                     created_at="2026-12-20T00:00:00", completeness=100)
        ordered = MF.order_candidates(p, [other, own], viewer_religion="Hindu",
                                      confirmed=ALL, best_fit=True)
        self.assertEqual([i["candidate"]["tsap_id"] for i in ordered["items"]], ["OWN", "OTHER"])

    def test_an_unstated_religion_is_still_never_shown(self):
        p = prefs(show_other_religions=True)
        r = MF.evaluate_fit(p, cand(religion=""), viewer_religion="Hindu")
        self.assertFalse(r["eligible"])

"""Matching spec v3 section 5/8/10: the pure fit engine (PR 1, unwired)."""
import itertools
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import match_fit as MF
import models as MODELS

REL = ("Hindu", "Muslim", "Christian")
HINDU_ONLY_CHECKS = {"stars", "rasis", "gothram_exclude", "dosham"}


def cand(**kw):
    base = {"religion": "Hindu", "age": 27, "caste": "Kamma", "marital_status": "Never Married",
            "district": "Hyderabad", "state": "TS", "education": "B.Tech", "job": "Software Engineer",
            "diet": "Vegetarian", "height": "5'6\"", "created_at": "2026-12-01T00:00:00",
            "completeness": 80}
    base.update(kw)
    return base


# states_explicit is part of the fixture, not decoration: partner_preferences
# stores ["TS", "AP"] for every member as a form default, and the flag is what
# says this member answered the question. Without it the states choice is the
# site's default and must not compare, which is the behaviour the engine path
# now shares with the older one.
PREFS = {"age_min": 24, "age_max": 30, "castes": ["Kamma"], "marital_statuses": ["Never Married"],
         "districts": ["Hyderabad"], "educations": ["B.Tech"], "jobs": ["Software / IT Professional"],
         "diet": "Vegetarian", "states": ["TS"], "states_explicit": True}
ALL = ["districts", "educations", "jobs", "diet", "states"]


class TestFit(unittest.TestCase):
    def ev(self, c, confirmed=ALL, prefs=PREFS, religion="Hindu", must=()):
        return MF.evaluate_fit(prefs, c, viewer_religion=religion, confirmed=confirmed, must_have=must)

    def test_counts_confirmed_choices_only(self):
        r = self.ev(cand())
        self.assertEqual((r["matched"], r["checked"], r["unknown"]), (5, 5, 0))
        self.assertTrue(r["show_count"])
        self.assertEqual(r["pct"], 100)

    def test_starting_values_do_not_count(self):
        r = self.ev(cand(), confirmed=[])
        self.assertEqual((r["checked"], r["matched"]), (0, 0))
        self.assertFalse(r["show_count"])
        r = self.ev(cand(), confirmed=["diet"])
        self.assertEqual(r["checked"], 1)

    def test_any_clears_a_choice(self):
        p = dict(PREFS, districts=["Any", "Hyderabad"], diet="Any")
        r = self.ev(cand(), prefs=p)
        self.assertNotIn("districts", [c["key"] for c in r["checks"]])
        self.assertNotIn("diet", [c["key"] for c in r["checks"]])

    def test_unknown_and_differs(self):
        r = self.ev(cand(district="", diet="Non-Vegetarian"))
        st = {c["key"]: c["status"] for c in r["checks"]}
        self.assertEqual(st["districts"], "unknown")
        self.assertEqual(st["diet"], "differs")
        self.assertEqual((r["matched"], r["differs"], r["unknown"], r["checked"]), (3, 1, 1, 5))

    def test_a_candidate_without_a_community_still_passes_a_community_filter(self):
        """An unlisted field is unknown, not a mismatch, and this must stay that way.

        Every member now records a community, so a strict rule would remove
        nothing today. It would remove every NEW profile from every member who
        picks a community, for as long as the new member takes to fill the form
        in. A missing value is missing data, not a different answer, and hiding
        people for it is how a small site ends up showing nobody.
        """
        r = self.ev(cand(caste=""))
        self.assertTrue(r["eligible"])
        # ...while a candidate who DOES list another community is filtered out.
        self.assertFalse(self.ev(cand(caste="Reddy"))["eligible"])

    def test_hiding_details_cannot_raise_rank(self):
        full = cand(created_at="2026-11-01T00:00:00")
        hider = cand(district="", education="", job="", diet="", state="",
                     created_at="2026-12-04T00:00:00", completeness=10)
        out = MF.order_candidates(PREFS, [hider, full], viewer_religion="Hindu",
                                  confirmed=ALL, best_fit=True)
        self.assertIs(out["items"][0]["candidate"], full)

    def test_order_count_then_pct_then_completeness_then_recency(self):
        a = cand(created_at="2026-01-01T00:00:00", completeness=50)
        b = cand(created_at="2026-01-02T00:00:00", completeness=90)   # same fit, more complete
        c = cand(created_at="2026-01-03T00:00:00", completeness=90)   # same, newer
        d = cand(diet="Non-Vegetarian", created_at="2026-12-31T00:00:00", completeness=100)
        out = MF.order_candidates(PREFS, [d, a, b, c], viewer_religion="Hindu",
                                  confirmed=ALL, best_fit=True)
        self.assertEqual([i["candidate"] for i in out["items"]], [c, b, a, d])

    def test_one_confirmed_choice_does_not_rank_and_three_do(self):
        """The threshold is three, and it governs the ORDER, not only the label.

        This test previously asserted that a single confirmed choice reordered the
        list while the "N of M" label waited for three. That was rejected: a
        position decided by one field reads as a verdict the engine cannot
        support. So with one choice the order is newest first and nothing claims
        a count; with three the choice moves the profile."""
        meets = cand(created_at="2026-01-01T00:00:00")
        misses = cand(district="Warangal", created_at="2026-02-01T00:00:00")
        one = MF.order_candidates(PREFS, [misses, meets], viewer_religion="Hindu",
                                  confirmed=["districts"], best_fit=True)
        self.assertEqual([i["candidate"] for i in one["items"]], [misses, meets])
        self.assertFalse(one["items"][0]["fit"]["show_count"])
        three = MF.order_candidates(PREFS, [misses, meets], viewer_religion="Hindu",
                                    confirmed=["districts", "diet", "educations"], best_fit=True)
        self.assertEqual([i["candidate"] for i in three["items"]], [meets, misses])
        self.assertTrue(three["items"][0]["fit"]["show_count"])

    def test_default_is_newest_even_with_best_fit_available(self):
        old = cand(created_at="2026-01-01T00:00:00")
        new = cand(district="Warangal", diet="Non-Vegetarian", created_at="2026-02-01T00:00:00")
        out = MF.order_candidates(PREFS, [old, new], viewer_religion="Hindu", confirmed=ALL)
        self.assertEqual([i["candidate"] for i in out["items"]], [new, old])

    def test_strict_gates_keep_todays_rule(self):
        self.assertFalse(self.ev(cand(age=40))["eligible"])
        self.assertFalse(self.ev(cand(caste="Reddy"))["eligible"])
        self.assertFalse(self.ev(cand(marital_status="Divorced"))["eligible"])
        # unlisted values still pass when not must-have (today's behaviour)
        self.assertTrue(self.ev(cand(age=None, caste="", marital_status=""))["eligible"])
        # the no-bar switch keeps its meaning
        self.assertTrue(self.ev(cand(caste="Reddy"), prefs=dict(PREFS, caste_no_bar=True))["eligible"])

    def test_must_have_hides_unlisted_and_counts_it(self):
        out = MF.order_candidates(PREFS, [cand(caste=""), cand(), cand(marital_status="")],
                                  viewer_religion="Hindu", confirmed=ALL,
                                  must_have=["castes", "marital_statuses"])
        self.assertEqual(len(out["items"]), 1)
        self.assertEqual(out["hidden_not_listed"], {"castes": 1, "marital_statuses": 1})

    def test_hard_gate_failure_is_not_counted_as_hidden_not_listed(self):
        # outside the age range AND community unlisted: hidden anyway, so the
        # "include unlisted" switch could not show it; the counter must not claim it
        out = MF.order_candidates(PREFS, [cand(age=40, caste="")], viewer_religion="Hindu",
                                  confirmed=ALL, must_have=["castes"])
        self.assertEqual(out["items"], [])
        self.assertEqual(out["hidden_not_listed"], {})

    def test_gothram_exclude_any_clears_the_choice(self):
        for v in ("Any", "any", "ఏదైనా", "", "false", False, None):
            p = dict(PREFS, gothram_exclude=v, own_gothram="Kashyapa")
            r = self.ev(cand(gothram="Kashyapa"), prefs=p, confirmed=["gothram_exclude"])
            self.assertEqual(r["checks"], [], v)
        p = dict(PREFS, gothram_exclude=True, own_gothram="Kashyapa")
        self.assertEqual(len(self.ev(cand(gothram="Kashyapa"), prefs=p,
                                     confirmed=["gothram_exclude"])["checks"]), 1)

    def test_only_three_fields_can_be_must_have(self):
        r = self.ev(cand(district=""), must=["districts", "diet"])
        self.assertTrue(r["eligible"])

    def test_same_religion_only_every_pair(self):
        for v, c in itertools.product(REL, REL):
            r = self.ev(cand(religion=c), religion=v)
            self.assertEqual(r["eligible"], v == c, (v, c))
        self.assertFalse(self.ev(cand(religion=""), religion="Hindu")["eligible"])
        self.assertFalse(self.ev(cand(), religion="")["eligible"])

    def test_hindu_only_fields_never_read_for_non_hindu(self):
        p = dict(PREFS, stars=["Rohini"], rasis=["Mesha"], dosham="No", gothram_exclude=True,
                 own_gothram="Kashyapa")
        conf = ALL + ["stars", "rasis", "dosham", "gothram_exclude"]
        hindu_c = cand(star="Rohini", rasi="Mesha", dosham="No", gothram="Bharadwaja")
        r = self.ev(hindu_c, prefs=p, confirmed=conf)
        self.assertEqual({c["key"] for c in r["checks"]} & HINDU_ONLY_CHECKS, HINDU_ONLY_CHECKS)
        for rel in ("Muslim", "Christian"):
            mc = cand(religion=rel, star="Rohini", rasi="Mesha", dosham="No", gothram="X")
            r = self.ev(mc, prefs=p, confirmed=conf, religion=rel)
            self.assertTrue(r["eligible"])
            self.assertEqual({c["key"] for c in r["checks"]} & HINDU_ONLY_CHECKS, set(), rel)
            self.assertNotIn("Rohini", repr(r))
            self.assertNotIn("gothram", repr(r).lower())

    def test_same_gothram_excluded(self):
        p = dict(PREFS, gothram_exclude=True, own_gothram="Kashyapa")
        r = self.ev(cand(gothram="Kasyapa"), prefs=p, confirmed=["gothram_exclude"])
        self.assertEqual(r["checks"][0]["status"], "met")   # spelling variants are not equal: fixed lists later
        r = self.ev(cand(gothram="Kashyapa"), prefs=p, confirmed=["gothram_exclude"])
        self.assertEqual(r["checks"][0]["status"], "differs")

    def test_other_persons_preferences_verification_payment_are_not_used(self):
        base = self.ev(cand())
        tweaked = self.ev(cand(partner_preferences={"districts": ["Hyderabad"]}, verified=True,
                               is_paid=True, premium=True, plan="gold"))
        self.assertEqual(base, tweaked)
        a = cand(created_at="2026-01-01T00:00:00")
        b = cand(created_at="2026-01-01T00:00:00", verified=True, is_paid=True)
        out = MF.order_candidates(PREFS, [a, b], viewer_religion="Hindu", confirmed=ALL, best_fit=True)
        self.assertEqual([i["candidate"] for i in out["items"]], [a, b])   # stable, no boost

    def test_garbage_inputs_are_safe(self):
        for bad in (None, "x", 5, [], {"age": "abc"}):
            MF.evaluate_fit(bad, bad, viewer_religion="Hindu", confirmed=ALL)
        r = self.ev(cand(age="abc", height="??"), prefs=dict(PREFS, height_min="5'0\""),
                    confirmed=ALL + ["height"])
        self.assertTrue(r["eligible"])

    def test_matches_a_plain_reference_on_random_data(self):
        rnd = random.Random(7)
        dists = ["Hyderabad", "Warangal", "Guntur", ""]
        diets = ["Vegetarian", "Non-Vegetarian", ""]
        for _ in range(300):
            c = cand(district=rnd.choice(dists), diet=rnd.choice(diets),
                     education=rnd.choice(["B.Tech", "MBA", ""]))
            conf = rnd.sample(ALL, rnd.randint(0, len(ALL)))
            r = self.ev(c, confirmed=conf)
            m = d = u = 0
            for key, field, want in (("districts", "district", ["Hyderabad"]),
                                     ("jobs", "job", ["Software Engineer"]), ("states", "state", ["TS"])):
                if key not in conf:
                    continue
                v = c.get(field)
                if not v:
                    u += 1
                elif v in want:
                    m += 1
                else:
                    d += 1
            # Education is a ladder by design: a higher qualification meets a
            # lower preference, so the reference states that rule rather than
            # string equality.
            if "educations" in conf:
                v = c.get("education")
                if not v:
                    u += 1
                elif MODELS.education_level(v) >= MODELS.education_level("B.Tech"):
                    m += 1
                else:
                    d += 1
            if "diet" in conf:
                v = c.get("diet")
                if not v:
                    u += 1
                elif v == "Vegetarian":
                    m += 1
                else:
                    d += 1
            self.assertEqual((r["matched"], r["differs"], r["unknown"]), (m, d, u))
            self.assertEqual(r["show_count"], len(conf) >= 3)



class TestNewFields(unittest.TestCase):
    P = dict(PREFS, mother_tongues=["Telugu"], family_types=["Joint"])

    def ev(self, c, confirmed):
        return MF.evaluate_fit(self.P, c, viewer_religion="Hindu", confirmed=confirmed)

    def test_met_differs_unknown(self):
        r = self.ev(cand(mother_tongue="telugu", family_type="Nuclear"), ["mother_tongues", "family_types"])
        self.assertEqual({c["key"]: c["status"] for c in r["checks"]},
                         {"mother_tongues": "met", "family_types": "differs"})
        r = self.ev(cand(), ["mother_tongues"])
        self.assertEqual([{k: c[k] for k in ("key", "status")} for c in r["checks"]],
                         [{"key": "mother_tongues", "status": "unknown"}])
        # The projection above is about the verdict, so it ignores the payload on
        # purpose. The payload is pinned here instead: a check carries exactly
        # these keys, so a field nobody meant to add fails this test rather than
        # riding along inside a dict the assertion never looked at.
        # "blank" rides along on a row whose candidate value is empty, because
        # that is the fact the wording needs to tell an unanswered field from an
        # answered one it could not compare. A stated row does not carry it.
        self.assertEqual([set(c) for c in r["checks"]],
                         [{"key", "status", "chose", "listed", "blank"}])

    def test_unconfirmed_never_counts_and_never_gates(self):
        r = self.ev(cand(mother_tongue="Tamil"), [])
        self.assertTrue(r["eligible"])
        self.assertEqual(r["checked"], 0)

    def test_hidden_details_cannot_raise_rank(self):
        a = self.ev(cand(mother_tongue="Tamil"), ["mother_tongues"])
        b = self.ev(cand(), ["mother_tongues"])
        self.assertLessEqual(b["matched"], a["matched"] + 0)


if __name__ == "__main__":
    unittest.main()

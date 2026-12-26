"""A saved choice that excludes nobody is named, not left silent.

GET/POST /api/profile/preferences now carry choice_effects: for each CONFIRMED choice
the member has actually set, how many profiles in the pool that one choice removes, and
``inactive`` when that number is zero. From the member's side a choice that removes
nobody is indistinguishable from a choice the site ignored, which is the whole point of
the line.

What this file pins:
  * a choice that removes profiles reports how many, and is not marked inactive;
  * a choice that removes nobody is marked inactive - and is still a legitimate choice,
    so nothing else about the response changes;
  * a confirmed key with no usable value is not a choice and is not listed;
  * a member with no confirmed choices gets an empty list, not a list of everything;
  * the effect objects carry no score, no percentage and no advice.

Run directly with ``python test_preference_choice_effects.py``.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "choice-effects-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("preference-choice-effects")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

VIEWER = "MVCE00001"
CANDIDATES = ["MVCE00002", "MVCE00003", "MVCE00004"]


def member(tsap_id, gender, **extra):
    row = {
        "tsap_id": tsap_id,
        "phone": "96000" + tsap_id[-5:],
        "full_name": "Synthetic " + tsap_id,
        "gender": gender,
        "status": "approved",
        "is_approved": True,
        "is_active": True,
        "religion": "Hindu",
        "email": tsap_id.lower() + "@example.invalid",
        "caste": "Kamma",
        "district": "Hyderabad",
        "state": "TS",
        "marital_status": "Never married",
        "education": "B.Tech",
        "height": "5.10",
        "age": 30,
        "dob": "1996-01-01",
        "created_at": "2026-12-01T00:00:00",
    }
    row.update(extra)
    return row


def seed(prefs):
    viewer = member(VIEWER, "Bride", age=26, dob="2000-01-01", created_at="2026-11-30T00:00:00")
    if prefs is not None:
        viewer["partner_preferences"] = prefs
    main.DB_USERS[:] = [viewer] + [member(ident, "Groom") for ident in CANDIDATES]


# Every candidate is a Kamma B.Tech groom of 30, so:
#   age 18-19 removes all three, castes ["Reddy"] removes all three,
#   educations ["B.Tech"] removes nobody.
PREFS = {
    "confirmed": ["age", "castes", "educations"],
    "age_min": 18, "age_max": 19,
    "castes": ["Reddy"], "caste_no_bar": False,
    "educations": ["B.Tech"],
}


def effects():
    response = client.get("/api/profile/preferences?tsap_id=" + VIEWER,
                          headers={"X-Tsap-Token": main.sign_token(VIEWER)})
    body = response.json()
    return response, {item["key"]: item for item in body.get("choice_effects") or []}, body


class ChoiceEffects(unittest.TestCase):
    def setUp(self):
        seed(PREFS)

    def test_a_choice_that_removes_profiles_says_how_many(self):
        _response, by_key, _body = effects()
        self.assertEqual(by_key["age"]["excludes"], 3)
        self.assertFalse(by_key["age"]["inactive"])
        self.assertEqual(by_key["castes"]["excludes"], 3)
        self.assertFalse(by_key["castes"]["inactive"])

    def test_a_choice_that_removes_nobody_is_named_and_left_alone(self):
        _response, by_key, body = effects()
        self.assertEqual(by_key["educations"]["excludes"], 0)
        self.assertTrue(by_key["educations"]["inactive"])
        # Naming it changes nothing else: the member's stored choice is untouched.
        self.assertEqual(body["preferences"]["educations"], ["B.Tech"])
        self.assertEqual(body["preferences"]["confirmed"], PREFS["confirmed"])

    def test_a_confirmed_key_with_no_value_is_not_a_choice(self):
        seed(dict(PREFS, confirmed=PREFS["confirmed"] + ["jobs"], jobs=[]))
        _response, by_key, _body = effects()
        self.assertNotIn("jobs", by_key)

    def test_no_confirmed_choices_means_no_list(self):
        seed({"confirmed": [], "age_min": 18, "age_max": 19, "castes": ["Reddy"]})
        response, _by_key, body = effects()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body.get("choice_effects"), [])

    def test_the_effect_carries_no_score_and_no_advice(self):
        _response, by_key, _body = effects()
        for item in by_key.values():
            self.assertEqual(set(item.keys()), {"key", "excludes", "inactive"})
            self.assertIsInstance(item["excludes"], int)
            self.assertIsInstance(item["inactive"], bool)

    def test_the_member_is_never_counted_in_her_own_pool(self):
        # If she were, every choice would count one extra removal (herself).
        _response, by_key, _body = effects()
        self.assertLessEqual(by_key["age"]["excludes"], len(CANDIDATES))


class TheThreeCommunityStates(unittest.TestCase):
    """A default must not answer the community question, and the member is told which
    state she is in.

    "No bar" and "never answered" both send an empty community filter, so the page
    cannot tell them apart from the list; it has to be told. The state is derived from
    the two fields that already exist, so nothing stored changes.
    """

    def state_for(self, prefs):
        seed(prefs)
        _response, _by_key, body = effects()
        return body.get("community_state")

    def test_a_set_community_choice_reads_as_filtered(self):
        self.assertEqual(self.state_for(dict(PREFS)), "filtered")

    def test_a_chosen_no_bar_reads_as_no_bar(self):
        self.assertEqual(self.state_for({"castes": [], "caste_no_bar": True}), "no_bar")

    def test_an_unanswered_community_question_reads_as_not_answered(self):
        # Empty castes with the flag off is what a save that never mentioned the
        # community field produces. It used to be indistinguishable from "no bar".
        self.assertEqual(self.state_for({"castes": [], "caste_no_bar": False}), "not_answered")

    def test_the_default_does_not_answer_the_community_question(self):
        # THE REGRESSION GUARD. Put `"caste_no_bar": False if castes else True` back in
        # _generate_default_preferences and this fails: a member with no caste on her
        # profile would once again be declared "no bar" without ever being asked, which
        # is the state that made every registered member's answer unknowable.
        no_caste = member("MVDEF00001", "Bride", caste="", age=26, dob="2000-01-01")
        generated = main._generate_default_preferences(no_caste)
        self.assertIs(generated["caste_no_bar"], False)
        # And a member who DOES have a caste is not declared a bar either.
        with_caste = member("MVDEF00002", "Bride", caste="Kamma", age=26, dob="2000-01-01")
        self.assertIs(main._generate_default_preferences(with_caste)["caste_no_bar"], False)


if __name__ == "__main__":
    unittest.main(verbosity=2)

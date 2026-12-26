"""Pressing Save is a confirmation.

`confirmed` was written only when the payload carried it, and the one preferences editor
a member can reach (/me) never sent it. So a member saved choices, the page showed a
match count built from a gate evaluator that does not read `confirmed`, and the ranking -
which counts only confirmed choices - used none of them.

Now a key this request actually set, and that ended up with a usable value, is the
member's choice. What must NOT change: the server-generated defaults stay unconfirmed,
a cleared value stops being confirmed, and an explicit `confirmed` in the payload still
wins outright so the confirm panel keeps its own meaning.

Run directly with ``python test_save_confirms_choices.py``.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "save-confirms-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("save-confirms-choices")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

VIEWER = "MVSC00001"


def member(tsap_id, gender="Bride", **extra):
    row = {
        "tsap_id": tsap_id, "phone": "97000" + tsap_id[-5:], "full_name": "Synthetic " + tsap_id,
        "gender": gender, "status": "approved", "is_approved": True, "is_active": True,
        "religion": "Hindu", "email": tsap_id.lower() + "@example.invalid",
        "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "marital_status": "Never married", "education": "B.Tech", "height": "5.10",
        "age": 26, "dob": "2000-01-01", "created_at": "2026-11-30T00:00:00",
    }
    row.update(extra)
    return row


def seed():
    main.DB_USERS[:] = [member(VIEWER), member("MVSC00002", "Groom", age=30, dob="1996-01-01")]


def headers():
    return {"X-Tsap-Token": main.sign_token(VIEWER)}


def save(payload):
    body = {"tsap_id": VIEWER}
    body.update(payload)
    return client.post("/api/profile/preferences", json=body, headers=headers()).json()


class SaveConfirmsTheChoicesItSets(unittest.TestCase):
    def setUp(self):
        seed()

    def test_a_saved_choice_is_confirmed_without_being_asked(self):
        data = save({"age_min": 27, "age_max": 33, "castes": ["Reddy"], "educations": ["B.Tech"]})
        confirmed = data["preferences"]["confirmed"]
        for key in ("age", "castes", "educations"):
            self.assertIn(key, confirmed)
        # A key this save did not set stays unconfirmed.
        self.assertNotIn("jobs", confirmed)

    def test_the_generated_defaults_stay_unconfirmed(self):
        body = client.get("/api/profile/preferences?tsap_id=" + VIEWER, headers=headers()).json()
        self.assertEqual(body["preferences"].get("confirmed") or [], [])

    def test_an_explicit_confirmed_list_still_wins(self):
        data = save({"age_min": 27, "age_max": 33, "castes": ["Reddy"],
                     "educations": ["B.Tech"], "confirmed": ["age"]})
        self.assertEqual(data["preferences"]["confirmed"], ["age"])

    def test_a_cleared_choice_stops_being_confirmed(self):
        save({"age_min": 27, "age_max": 33, "castes": ["Reddy"]})
        data = save({"castes": []})
        self.assertNotIn("castes", data["preferences"]["confirmed"])
        self.assertIn("age", data["preferences"]["confirmed"])

    def test_the_saved_choices_are_the_ones_the_measurement_reads(self):
        data = save({"age_min": 27, "age_max": 33, "castes": ["Reddy"], "educations": ["B.Tech"]})
        keys = {item["key"] for item in data.get("choice_effects") or []}
        self.assertEqual(keys, {"age", "castes", "educations"})

    def test_a_second_save_does_not_lose_the_first(self):
        save({"age_min": 27, "age_max": 33})
        data = save({"castes": ["Reddy"]})
        confirmed = data["preferences"]["confirmed"]
        self.assertIn("age", confirmed)
        self.assertIn("castes", confirmed)


if __name__ == "__main__":
    unittest.main(verbosity=2)

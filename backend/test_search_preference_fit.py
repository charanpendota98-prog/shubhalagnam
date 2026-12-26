"""The member's own saved choices, counted on every row of /api/search.

/matches loads /api/search. Until this, the route never read partner_preferences at
all, so a member who confirmed choices was shown a list her choices had never touched
and the page never said so. Each row now carries a fit summary computed from her own
confirmed choices - no order changes and nobody is hidden.

The rules this file pins:
  * a profile that meets every choice says so;
  * a profile that states nothing for a choice is "not listed", never "does not match"
    (a blank field is unknown, not a refusal);
  * a profile outside her age band shows the age as differing AND STILL APPEARS, which
    is the product rule: visibility, not exclusion;
  * a member with no confirmed choices gets no summary at all, not "0 of 0".

Run directly with ``python test_search_preference_fit.py``.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "preference-fit-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("search-preference-fit")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

VIEWER = "MVSPF00001"
MEETS_ALL = "MVSPF00002"
STATES_NOTHING = "MVSPF00003"
OUTSIDE_BAND = "MVSPF00004"

PAGE_QUERY = "age_min=18&age_max=60&sort=new&limit=24&offset=0&matches_view=1"

PREFS = {
    "confirmed": ["age", "castes", "educations"],
    "age_min": 27, "age_max": 33,
    "castes": ["Reddy"], "caste_no_bar": False,
    "educations": ["B.Tech"],
}


def member(tsap_id, gender, **extra):
    row = {
        "tsap_id": tsap_id,
        "phone": "95000" + tsap_id[-5:],
        "full_name": "Synthetic " + tsap_id,
        "gender": gender,
        "status": "approved",
        "is_approved": True,
        "is_active": True,
        "religion": "Hindu",
        "email": tsap_id.lower() + "@example.invalid",
        "caste": "Reddy",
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


def seed(viewer_prefs=PREFS):
    viewer = member(VIEWER, "Bride", age=26, dob="2000-01-01", created_at="2026-11-30T00:00:00")
    if viewer_prefs is not None:
        viewer["partner_preferences"] = viewer_prefs
    main.DB_USERS[:] = [
        viewer,
        member(MEETS_ALL, "Groom", created_at="2026-12-01T00:00:00"),
        member(STATES_NOTHING, "Groom", education="", created_at="2026-12-02T00:00:00"),
        member(OUTSIDE_BAND, "Groom", age=40, dob="1986-01-01", created_at="2026-12-03T00:00:00"),
    ]


def fit_of(rows, tsap_id):
    """The row's fit summary, with a message that names the defect when it is absent."""
    row = rows.get(tsap_id)
    assert row is not None, f"{tsap_id} is missing from the list entirely"
    assert "fit" in row, f"{tsap_id} carries no fit summary - the preference read did not run"
    return row["fit"]


def search():
    response = client.get("/api/search?" + PAGE_QUERY, headers={"X-Tsap-Token": main.sign_token(VIEWER)})
    body = response.json()
    rows = {row.get("tsap_id"): row for row in body.get("results") or []}
    return response, rows, body


class PreferenceFitOnEveryRow(unittest.TestCase):
    def setUp(self):
        seed()

    def test_every_row_carries_the_count_of_the_members_own_choices(self):
        _response, rows, body = search()
        self.assertEqual(body["total"], 3)
        fit = fit_of(rows, MEETS_ALL)
        self.assertEqual((fit["matched"], fit["checked"], fit["unknown"], fit["differs"]), (3, 3, 0, 0))
        self.assertTrue(fit["show_count"])

    def test_a_blank_field_is_not_listed_and_never_a_mismatch(self):
        _response, rows, _body = search()
        fit = fit_of(rows, STATES_NOTHING)
        self.assertEqual((fit["matched"], fit["checked"], fit["unknown"]), (2, 3, 1))
        education = next(check for check in fit["checks"] if check["key"] == "educations")
        self.assertEqual(education["status"], "unknown")
        self.assertNotEqual(education["status"], "differs")

    def test_a_profile_outside_the_band_shows_the_age_and_still_appears(self):
        """The product rule: visibility, not exclusion. If this passes because the
        profile was hidden, the rule has broken - hence the explicit presence check."""
        _response, rows, body = search()
        self.assertIn(OUTSIDE_BAND, rows, "a profile outside her age band must still be listed")
        fit = fit_of(rows, OUTSIDE_BAND)
        age = next(check for check in fit["checks"] if check["key"] == "age")
        self.assertEqual(age["status"], "differs")
        self.assertEqual((fit["matched"], fit["differs"], fit["checked"]), (2, 1, 3))
        self.assertEqual(body["total"], 3)

    def test_no_order_changes_because_of_the_fit(self):
        """Recency order is C3, C2, C1; fit order would be C1 first. The list keeps
        the order it had, which is what "no order changes" means."""
        _response, _rows, body = search()
        self.assertEqual([row.get("tsap_id") for row in body["results"]],
                         [OUTSIDE_BAND, STATES_NOTHING, MEETS_ALL])

    def test_a_member_with_no_confirmed_choices_gets_no_summary(self):
        seed({"confirmed": [], "age_min": 27, "age_max": 33})
        _response, rows, _body = search()
        self.assertTrue(rows)
        self.assertTrue(all("fit" not in row for row in rows.values()))

    def test_under_three_confirmed_choices_carries_the_count_but_does_not_show_it(self):
        seed({"confirmed": ["age", "castes"], "age_min": 27, "age_max": 33,
              "castes": ["Reddy"], "caste_no_bar": False})
        _response, rows, _body = search()
        fit = fit_of(rows, MEETS_ALL)
        self.assertEqual(fit["matched"], 2)
        self.assertFalse(fit["show_count"], "under three confirmed choices the card line stays off")

    def test_the_summary_never_leaks_the_candidates_own_choices(self):
        _response, rows, _body = search()
        for row in rows.values():
            fit = row.get("fit") or {}
            for check in fit.get("checks") or []:
                self.assertNotIn("their_choice", check)


if __name__ == "__main__":
    unittest.main(verbosity=2)

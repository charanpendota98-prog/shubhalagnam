"""Diet search filter: /api/search narrowing, saved-search keys, alert matching.

Covers the diet crossflow completion slice:
- /api/search?diet= narrows to members whose self-declared diet matches;
- multi-value (comma) selections match any listed value, case-insensitively;
- members who never set a diet stay unknown and never match a selection;
- saved searches keep the diet key (normalize_filters) and the saved-search
  alert matcher (matches_filters) plus the digest matcher apply it.

Run directly with ``python test_diet_search_filter.py``.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "diet-search-filter-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("diet-search-filter")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import phase2_store  # noqa: E402
import quality  # noqa: E402
from hardening import sign_token  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

# /api/search gives signed-out callers a teaser with no member identity (see
# test_search_surface_privacy.py), so the diet narrowing is exercised the way a
# member actually searches: signed in, with the viewer's own token.
VIEWER_HEADERS = {"X-Tsap-Token": sign_token({"tsap_id": "MVDSF00001"})}


def member(tsap_id, gender="Groom", **extra):
    base = {
        "tsap_id": tsap_id, "full_name": f"Member {tsap_id}", "gender": gender,
        "phone": f"9{tsap_id[-9:]}", "age": 30, "height": "5'8\"",
        "marital_status": "Pelli Kaledu", "religion": "Hindu", "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "education": "B.Tech", "job": "Software",
        "status": "active", "approved": True, "is_approved": True,
        "photo_status": "approved", "photo_url": "", "created_at": "2026-01-01T00:00:00",
        "mother_tongue": "Telugu", "family_type": "Nuclear", "gothram": "Kashyapa",
    }
    base.update(extra)
    return base


main.DB_USERS.extend([
    member("MVDSF00001", "Bride"),  # viewer
    member("MVDSF00010", diet="Vegetarian"),
    member("MVDSF00011", diet="Non-Vegetarian"),
    member("MVDSF00012"),  # unset diet stays unknown
    member("MVDSF00013", diet=" vegetarian "),  # stored untrimmed still matches
])

USERS = {u["tsap_id"]: u for u in main.DB_USERS}


def ids(response):
    assert response.status_code == 200, response.text
    return {row["tsap_id"] for row in response.json()["results"] if row["tsap_id"].startswith("MVDSF0001")}


def search(query: str):
    return client.get("/api/search?" + query, headers=VIEWER_HEADERS)


class DietSearchFilter(unittest.TestCase):
    def test_single_value_narrows(self):
        self.assertEqual(ids(search("gender=groom&diet=Vegetarian")), {"MVDSF00010", "MVDSF00013"})
        self.assertEqual(ids(search("gender=groom&diet=Non-Vegetarian")), {"MVDSF00011"})

    def test_multi_value_matches_any(self):
        self.assertEqual(
            ids(search("gender=groom&diet=Vegetarian,Non-Vegetarian")),
            {"MVDSF00010", "MVDSF00011", "MVDSF00013"},
        )

    def test_unset_diet_never_matches(self):
        got = ids(search("gender=groom&diet=Vegetarian,Non-Vegetarian"))
        self.assertNotIn("MVDSF00012", got)

    def test_no_filter_returns_all(self):
        got = ids(search("gender=groom"))
        self.assertEqual(got, {"MVDSF00010", "MVDSF00011", "MVDSF00012", "MVDSF00013"})

    def test_signed_out_search_returns_no_rows_and_no_existence_signal(self):
        """A stranger gets the same answer whether the filter matches many or none.

        This used to assert that a signed-out search returned teaser rows with no
        identity fields. The rows themselves were the leak: a page of them, paged a
        hundred at a time, walked the approved set, and the endpoint is now one
        integer for a stranger. So the property asserted is the one that matters: no
        rows and no member data, for a filter that would match several members and
        for one that matches nobody alike. The count still differs between the two,
        and that is the deliberate trade recorded beside the route - a visitor has to
        be able to learn that there is something behind the door - so it is asserted
        as the only difference rather than forbidden.
        """
        matches_many = client.get("/api/search?gender=groom&diet=Vegetarian")
        matches_none = client.get("/api/search?gender=groom&diet=Vegetarian&district=NoSuchDistrict")
        self.assertEqual(matches_many.status_code, 200, matches_many.text[:200])
        self.assertEqual(matches_none.status_code, matches_many.status_code)
        body = matches_many.json()
        self.assertIs(body.get("teaser"), True)
        self.assertIs(body.get("signin_required"), True)
        self.assertEqual(body.get("results"), [])
        self.assertEqual(body.get("count"), 0)
        other = matches_none.json()
        self.assertEqual(other.get("results"), [])
        self.assertEqual(other.get("count"), 0)
        # Everything except the count is identical; the count is the one number the
        # route exists to give a stranger, so it is expected to differ.
        differing = {key for key in body if body.get(key) != other.get(key)}
        self.assertTrue(differing <= {"total"}, f"the anonymous answer differs beyond the count: {differing}")
        self.assertGreater(body.get("total", 0), other.get("total", 0))
        for secret in ("MVDSF00010", "MVDSF00011", "MVDSF00012", "MVDSF00013"):
            self.assertNotIn(secret, matches_many.text)

    def test_overlong_diet_rejected(self):
        response = search("gender=groom&diet=" + "x" * 501)
        self.assertIn(response.status_code, (400, 422), response.text)


class DietSavedSearch(unittest.TestCase):
    def test_normalize_filters_keeps_diet(self):
        filters = quality.normalize_filters({"diet": "Vegetarian,Non-Vegetarian"})
        self.assertEqual(filters["diet"], "Vegetarian,Non-Vegetarian")
        self.assertEqual(quality.normalize_filters({"diet": ""}), {})

    def test_matches_filters_applies_diet(self):
        veg = {"diet": "Vegetarian"}
        self.assertTrue(quality.matches_filters(USERS["MVDSF00010"], veg))
        self.assertFalse(quality.matches_filters(USERS["MVDSF00011"], veg))
        # Unset diet stays unknown: never matches a selection.
        self.assertFalse(quality.matches_filters(USERS["MVDSF00012"], veg))
        self.assertTrue(quality.matches_filters(USERS["MVDSF00012"], {}))

    def test_digest_applies_diet(self):
        viewer = USERS["MVDSF00001"]
        # The digest only considers approved candidates.
        grooms = [dict(u, status="approved") for u in USERS.values() if u["tsap_id"].startswith("MVDSF0001")]
        saved = [{"search_id": "s1", "name": "Veg", "filters": {"diet": "Vegetarian"}}]
        digest = phase2_store.compute_saved_search_digest(viewer, saved, grooms, {})
        matched = {p["tsap_id"] for p in digest["digests"][0]["sample_profiles"]}
        self.assertEqual(matched, {"MVDSF00010", "MVDSF00013"})
        self.assertEqual(digest["digests"][0]["match_count"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)

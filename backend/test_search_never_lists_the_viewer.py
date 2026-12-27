"""A member is never one of her own matches on /api/search.

/matches loads /api/search. That route built its pool from every approved
profile and never dropped the caller, so a member was shown her own profile and
"N profiles found" counted her. Every other list route already drops the caller
(topmatch.audience_profiles, /api/matches/{id}, partner-preferred, top-matches);
this file pins the same rule on the one route that was missing it, on every way
it returns a pool.

The cause is settled by a discriminating case, not by reasoning: a member whose
own stored gender and community WOULD make her a candidate for herself if no
exclusion applied. She is absent with her stored gender set to Bride and again
with it set to Groom, and again with a caste and religion no candidate shares.
No stored value can explain her absence, so the pool's exclusion is what does.

Run directly with ``python test_search_never_lists_the_viewer.py``.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "search-self-exclusion-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("search-self-exclusion")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

VIEWER = "MVSSE00001"
OTHERS = ["MVSSE00002", "MVSSE00003", "MVSSE00004", "MVSSE00005"]

# The request /matches sends on load: no gender, no community, the default age
# band, the default sort, the page size.
PAGE_QUERY = "age_min=18&age_max=60&sort=new&limit=24&offset=0&matches_view=1"


def member(tsap_id, gender, **extra):
    row = {
        "tsap_id": tsap_id,
        "phone": "93000" + tsap_id[-5:],
        "full_name": "Synthetic " + tsap_id,
        "gender": gender,
        "status": "approved",
        "public_preview_consent": True,
        "is_approved": True,
        "is_active": True,
        "religion": "Hindu",
        "email": tsap_id.lower() + "@example.invalid",
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "marital_status": "Never married",
        "education": "B.Tech",
        "height": "5.6",
        "age": 26,
        "dob": "2000-01-01",
        "created_at": "2026-12-01T00:00:00",
    }
    row.update(extra)
    return row


def seed(viewer_gender="Bride", viewer_extra=None, others=OTHERS):
    viewer = member(VIEWER, viewer_gender)
    viewer.update(viewer_extra or {})
    rows = [viewer]
    for index, ident in enumerate(others):
        rows.append(member(ident, "Groom", age=29 + index,
                           dob="1997-0%d-01" % (index + 1),
                           created_at="2026-12-%02dT00:00:00" % (index + 2)))
    main.DB_USERS[:] = rows
    return viewer


def headers(who=VIEWER):
    return {"X-Tsap-Token": main.sign_token(who)}


def search(query, who=VIEWER):
    response = client.get("/api/search?" + query, headers=headers(who))
    body = response.json()
    return response, [row.get("tsap_id") for row in body.get("results") or []], body


class SearchNeverListsTheViewer(unittest.TestCase):
    def setUp(self):
        seed()

    def test_page_default_request_does_not_list_the_viewer(self):
        response, ids, body = search(PAGE_QUERY)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(VIEWER, ids)
        # The count is the number of OTHER members, not the number of approved rows.
        self.assertEqual(body["total"], len(OTHERS))
        self.assertEqual(sorted(ids), sorted(OTHERS))

    def test_discriminating_case_gender_plays_no_part(self):
        """Her own stored gender cannot explain her absence, in either direction."""
        for stored_gender in ("Bride", "Groom"):
            with self.subTest(stored_gender=stored_gender):
                seed(viewer_gender=stored_gender)
                _response, ids, body = search(PAGE_QUERY)
                self.assertNotIn(VIEWER, ids)
                self.assertEqual(body["total"], len(OTHERS))

    def test_discriminating_case_community_plays_no_part(self):
        """A community no candidate shares cannot explain her absence either."""
        seed(viewer_extra={"caste": "Vysya", "religion": "Hindu"})
        _response, ids, body = search(PAGE_QUERY)
        self.assertNotIn(VIEWER, ids)
        self.assertEqual(body["total"], len(OTHERS))

    def test_a_gender_filter_that_she_passes_does_not_bring_her_back(self):
        """gender=Bride matches her stored gender; only the exclusion removes her."""
        _response, ids, body = search("age_min=18&age_max=60&gender=Bride&limit=24&offset=0&matches_view=1")
        self.assertNotIn(VIEWER, ids)
        self.assertEqual(body["total"], 0)

    def test_her_own_preferences_do_not_bring_her_back(self):
        """Her saved choices exclude her own age; she must be gone before that filter runs."""
        seed(viewer_extra={"partner_preferences": {
            "confirmed": ["age"], "age_min": 27, "age_max": 33,
        }})
        _response, ids, body = search(PAGE_QUERY)
        self.assertNotIn(VIEWER, ids)
        self.assertEqual(body["total"], len(OTHERS))

    def test_the_score_order_path_also_excludes_her(self):
        os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
        try:
            _response, ids, body = search("age_min=18&age_max=60&sort=score&limit=24&offset=0&matches_view=1")
        finally:
            os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
        self.assertEqual(body.get("ranking_basis"), "compatibility_score_v1")
        self.assertNotIn(VIEWER, ids)
        self.assertEqual(body["total"], len(OTHERS))

    def test_the_profession_rerank_path_also_excludes_her(self):
        _response, ids, body = search(PAGE_QUERY + "&profession_first=1")
        self.assertNotIn(VIEWER, ids)
        self.assertEqual(body["total"], len(OTHERS))

    def test_a_lowercase_stored_id_is_still_her(self):
        viewer = seed()
        viewer["tsap_id"] = VIEWER.lower()
        _response, ids, body = search(PAGE_QUERY)
        self.assertNotIn(VIEWER.lower(), [str(value or "").lower() for value in ids])
        self.assertEqual(body["total"], len(OTHERS))

    def test_a_stranger_still_counts_every_approved_profile(self):
        """Signed out there is no caller to exclude, so the public count is unchanged."""
        response = client.get("/api/search?" + PAGE_QUERY)
        body = response.json()
        self.assertTrue(body.get("teaser"))
        self.assertEqual(body["total"], len(OTHERS) + 1)

    def test_another_member_sees_her_but_not_himself(self):
        """The audience rule keeps the other grooms out; she is the only bride."""
        _response, ids, body = search(PAGE_QUERY, who=OTHERS[0])
        self.assertIn(VIEWER, ids)
        self.assertNotIn(OTHERS[0], ids)
        self.assertEqual(body["total"], 1)

    def test_the_other_list_routes_still_exclude_her(self):
        matches = client.get("/api/matches/" + VIEWER + "?limit=50", headers=headers()).json()
        self.assertNotIn(VIEWER, [row.get("tsap_id") for row in matches.get("matches") or []])
        preferred = client.get(
            "/api/matches/partner-preferred?tsap_id=" + VIEWER + "&limit=50",
            headers=headers()).json()
        self.assertNotIn(VIEWER, [row.get("tsap_id") for row in preferred.get("matches") or []])


if __name__ == "__main__":
    unittest.main(verbosity=2)

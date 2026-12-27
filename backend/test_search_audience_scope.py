"""The audience rule on /api/search, and the two cases that serve a wider list.

/matches loads /api/search. Every other list route limits a member to the opposite
gender through topmatch.audience_profiles; this route did not, so a bride's matches
included brides and a groom saw himself and other grooms.

The rule is applied here only when the caller states no gender, and never at the cost
of an empty page: a stored gender the rule does not recognise, or no opposite-gender
profile at all, serves the wider list with the reason named in the response.

Run directly with ``python test_search_audience_scope.py``.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "audience-scope-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("search-audience-scope")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import topmatch  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

VIEWER = "MVAS00001"
BRIDE_A = "MVAS00002"
BRIDE_B = "MVAS00003"
GROOM_A = "MVAS00004"
GROOM_B = "MVAS00005"
GROOM_C = "MVAS00006"

PAGE_QUERY = "age_min=18&age_max=60&sort=new&limit=24&offset=0&matches_view=1"


def member(tsap_id, gender, **extra):
    row = {
        "tsap_id": tsap_id,
        "phone": "94000" + tsap_id[-5:],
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
        "age": 29,
        "dob": "1997-01-01",
        "created_at": "2026-12-01T00:00:00",
    }
    row.update(extra)
    return row


def seed(viewer_gender="Bride", viewer_extra=None, others=(("MVAS00002", "Bride"), ("MVAS00003", "Bride"),
                                                             ("MVAS00004", "Groom"), ("MVAS00005", "Groom"),
                                                             ("MVAS00006", "Groom"))):
    viewer = member(VIEWER, viewer_gender)
    viewer.update(viewer_extra or {})
    rows = [viewer]
    for ident, gender in others:
        rows.append(member(ident, gender, age=29 + len(rows), created_at="2026-12-%02dT00:00:00" % (len(rows) + 1)))
    main.DB_USERS[:] = rows


def search(query=PAGE_QUERY, who=VIEWER):
    response = client.get("/api/search?" + query, headers={"X-Tsap-Token": main.sign_token(who)})
    body = response.json()
    return response, [row.get("tsap_id") for row in body.get("results") or []], body


class AudienceScope(unittest.TestCase):
    def test_a_bride_sees_only_grooms_and_the_count_matches(self):
        seed("Bride")
        _response, ids, body = search()
        self.assertEqual(sorted(ids), [GROOM_A, GROOM_B, GROOM_C])
        self.assertEqual(body["total"], 3)
        self.assertEqual(body["audience"], {"applied": True, "reason": ""})

    def test_a_groom_sees_only_brides_and_never_himself(self):
        seed("Groom")
        _response, ids, body = search()
        self.assertEqual(sorted(ids), [BRIDE_A, BRIDE_B])
        self.assertEqual(body["total"], 2)
        self.assertNotIn(VIEWER, ids)
        self.assertTrue(body["audience"]["applied"])

    def test_a_blank_gender_serves_the_wider_list_with_a_reason(self):
        seed("")
        _response, ids, body = search()
        self.assertEqual(body["audience"], {"applied": False, "reason": "gender_unknown"})
        self.assertEqual(sorted(ids), sorted([BRIDE_A, BRIDE_B, GROOM_A, GROOM_B, GROOM_C]))
        self.assertEqual(body["total"], 5)
        self.assertNotIn(VIEWER, ids)

    def test_an_unrecognised_gender_serves_the_wider_list_with_a_reason(self):
        seed("Other")
        _response, ids, body = search()
        self.assertEqual(body["audience"]["reason"], "gender_unknown")
        self.assertEqual(body["total"], 5)
        self.assertTrue(ids)

    def test_no_opposite_gender_profile_is_not_an_empty_page(self):
        seed("Bride", others=(("MVAS00002", "Bride"), ("MVAS00003", "Bride")))
        _response, ids, body = search()
        self.assertEqual(body["audience"], {"applied": False, "reason": "no_opposite_gender_profiles"})
        self.assertEqual(sorted(ids), [BRIDE_A, BRIDE_B])
        self.assertEqual(body["total"], 2)

    def test_a_stated_gender_filter_is_not_narrowed_by_the_rule(self):
        seed("Bride")
        _response, ids, body = search("age_min=18&age_max=60&gender=Bride&limit=24&offset=0&matches_view=1")
        self.assertEqual(sorted(ids), [BRIDE_A, BRIDE_B])
        self.assertEqual(body["audience"], {"applied": False, "reason": ""})

    def test_the_rule_and_the_fallback_are_the_library_ones(self):
        self.assertEqual(topmatch.audience_opposite({"gender": "Bride"}), frozenset({"groom", "male", "man"}))
        self.assertEqual(topmatch.audience_opposite({"gender": " groom "}), frozenset({"bride", "female", "woman"}))
        self.assertEqual(topmatch.audience_opposite({"gender": ""}), frozenset())
        self.assertEqual(topmatch.audience_opposite({"gender": "Other"}), frozenset())

    def test_without_matches_view_the_route_is_a_directory(self):
        """The scoping decision, pinned: /api/search serves two surfaces, and the
        matches rules must not leak into the directory one. The second-marriage page
        reads this route without matches_view, and a member is part of that listing."""
        seed("Bride")
        body = client.get("/api/search?age_min=18&age_max=60&limit=24",
                          headers={"X-Tsap-Token": main.sign_token(VIEWER)}).json()
        ids = [row.get("tsap_id") for row in body["results"]]
        self.assertIn(VIEWER, ids, "the directory includes the member herself")
        self.assertIn(BRIDE_A, ids, "the directory includes both genders")
        self.assertEqual(body["total"], 6)
        self.assertEqual(body["audience"], {"applied": False, "reason": ""})

    def test_a_signed_out_visitor_still_gets_the_teaser(self):
        seed("Bride")
        body = client.get("/api/search?" + PAGE_QUERY).json()
        self.assertTrue(body.get("teaser"))
        self.assertEqual(body["total"], 6)

    def test_the_other_list_routes_are_unchanged(self):
        seed("Bride")
        headers = {"X-Tsap-Token": main.sign_token(VIEWER)}
        matches = client.get("/api/matches/" + VIEWER + "?limit=50", headers=headers).json()
        self.assertEqual(sorted(row.get("tsap_id") for row in matches.get("matches") or []),
                         [GROOM_A, GROOM_B, GROOM_C])


if __name__ == "__main__":
    unittest.main(verbosity=2)

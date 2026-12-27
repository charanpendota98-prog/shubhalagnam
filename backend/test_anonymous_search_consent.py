"""A signed-out visitor sees only members who consented to being seen signed-out.

The site tells members on /public-preview: "choose whether your profile appears to
visitors who are not signed in". /api/public/window keeps that promise - approved AND
public_preview_consent is True, failing closed on a missing key, null, 0 or "true".
/api/search, which is the surface a visitor can actually reach, did not: it served a
teaser row for every approved member, including one who refused and one who was never
asked.

What this file pins:
  * anonymous /api/search returns only consenting members;
  * nobody consenting returns nothing, and does not fall back to everyone;
  * a signed-in member's search is untouched by the gate.

Run directly with ``python test_anonymous_search_consent.py``.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "anon-consent-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("anonymous-search-consent")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

QUERY = "/api/search?age_min=18&age_max=60&sort=new&limit=24&offset=0"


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
        "height": "5.6",
        "age": 28,
        "dob": "1998-01-01",
        "created_at": "2026-12-01T00:00:00",
    }
    row.update(extra)
    return row


CONSENTING = "MVAC00001"
REFUSING = "MVAC00002"
NEVER_ASKED = "MVAC00003"


def seed(consent_states):
    rows = []
    for ident, gender, consent in consent_states:
        extra = {} if consent is None else {"public_preview_consent": consent}
        rows.append(member(ident, gender, **extra))
    main.DB_USERS[:] = rows


class AnonymousSearchOnlyShowsConsent(unittest.TestCase):
    def test_only_the_consenting_member_is_shown(self):
        seed([(CONSENTING, "Bride", True), (REFUSING, "Groom", False), (NEVER_ASKED, "Groom", None)])
        body = client.get(QUERY).json()
        self.assertEqual(body.get("total"), 1, "one consenting member, one row")
        self.assertEqual(len(body.get("results") or []), 1)

    def test_nobody_consenting_returns_nothing_rather_than_everyone(self):
        seed([(REFUSING, "Groom", False), (NEVER_ASKED, "Groom", None)])
        body = client.get(QUERY).json()
        self.assertEqual(body.get("total"), 0)
        self.assertEqual(body.get("results"), [])

    def test_the_string_true_is_not_consent(self):
        # The gate reads the boolean, not a truthy string: "true" fails closed.
        seed([("MVAC00004", "Bride", "true")])
        body = client.get(QUERY).json()
        self.assertEqual(body.get("total"), 0)

    def test_a_signed_in_member_search_is_untouched(self):
        seed([(CONSENTING, "Bride", True), (REFUSING, "Groom", False), (NEVER_ASKED, "Groom", None)])
        headers = {"X-Tsap-Token": main.sign_token(CONSENTING)}
        body = client.get(QUERY, headers=headers).json()
        # The gate is on the anonymous branch only: a signed-in member still searches
        # the whole approved pool, consent or not.
        self.assertEqual(body.get("total"), 3)
        self.assertNotIn("signin_required", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)

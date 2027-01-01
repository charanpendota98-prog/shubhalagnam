"""Every signed-out surface shows only members who consented to being seen.

The promise on /public-preview is site-wide: "choose whether your profile appears to
visitors who are not signed in". A promise honoured on one surface and broken on another
is worse than honoured nowhere, because a member who refused has no way to know which
surface she is on.

One predicate does the work (_public_preview_eligible), and this file proves each route
uses it: search, home teasers, daily matches, showcase and smart alerts. Three approved
members, one consenting, one refusing, one never asked.

Run directly with ``python test_anonymous_consent_surfaces.py``.
"""
from __future__ import annotations

import os
import sys
import unittest
from datetime import timezone

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "anon-consent-surfaces-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("anonymous-consent-surfaces")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

YES, NO, UNASKED = "MVSU00001", "MVSU00002", "MVSU00003"


def member(tsap_id, gender, **extra):
    row = {
        "tsap_id": tsap_id, "phone": "94000" + tsap_id[-5:], "full_name": "Synthetic " + tsap_id,
        "gender": gender, "status": "approved", "is_approved": True, "is_active": True,
        "religion": "Hindu", "email": tsap_id.lower() + "@example.invalid", "caste": "Reddy",
        "district": "Hyderabad", "state": "TS", "marital_status": "Never married",
        "education": "B.Tech", "height": "5.6", "age": 28, "dob": "1998-01-01",
        "created_at": "2026-12-01T00:00:00",
    }
    row.update(extra)
    return row


def seed(consent_states):
    rows = []
    for ident, gender, consent in consent_states:
        extra = {} if consent is None else {"public_preview_consent": consent}
        rows.append(member(ident, gender, **extra))
    main.DB_USERS[:] = rows
    return [row["tsap_id"] for row in rows]


ALL_THREE = [(YES, "Bride", True), (NO, "Groom", False), (UNASKED, "Groom", None)]
REFUSERS_ONLY = [(NO, "Groom", False), (UNASKED, "Groom", None)]


class EverySignedOutSurfaceHonoursConsent(unittest.TestCase):
    def count(self, path, key):
        body = client.get(path).json()
        rows = body.get(key) or []
        return len(rows), body

    def test_search(self):
        seed(ALL_THREE)
        self.assertEqual(client.get("/api/search").json().get("total"), 1)
        seed(REFUSERS_ONLY)
        self.assertEqual(client.get("/api/search").json().get("total"), 0)

    def test_home_teasers(self):
        # The strip is behind a second flag as well: PUBLIC_MEMBER_COUNTS is off by
        # default, and with it off a visitor gets an envelope and no rows at all. The
        # consent gate is what applies once the owner turns that flag on.
        seed(ALL_THREE)
        self.assertEqual(self.count("/api/home/teasers?limit=8", "teasers")[0], 0,
                         "counts flag off: no rows to a visitor whatever the consent")
        original = main._public_member_counts_allowed
        main._public_member_counts_allowed = lambda: True
        try:
            self.assertEqual(self.count("/api/home/teasers?limit=8", "teasers")[0], 1)
            seed(REFUSERS_ONLY)
            self.assertEqual(self.count("/api/home/teasers?limit=8", "teasers")[0], 0)
        finally:
            main._public_member_counts_allowed = original

    def test_daily_matches(self):
        ids = seed(ALL_THREE)
        today = main.datetime.now(timezone.utc).strftime("%Y-%m-%d")
        original = main._load_daily
        main._load_daily = lambda: {today: list(ids)}
        try:
            self.assertEqual(self.count("/api/daily-matches", "featured_profiles")[0], 1)
            seed(REFUSERS_ONLY)
            self.assertEqual(self.count("/api/daily-matches", "featured_profiles")[0], 0)
        finally:
            main._load_daily = original

    def test_showcase(self):
        ids = seed(ALL_THREE)
        original = main._load_showcase
        main._load_showcase = lambda: {main._week_key(): {"ids": list(ids), "caste": "Reddy"}}
        try:
            self.assertEqual(self.count("/api/showcase", "matches")[0], 1)
            seed(REFUSERS_ONLY)
            self.assertEqual(self.count("/api/showcase", "matches")[0], 0)
        finally:
            main._load_showcase = original

    def test_smart_alerts_is_not_a_signed_out_surface(self):
        # It refuses anonymous callers before it builds a row, so consent never enters:
        # recorded here so nobody adds a gate to a route a visitor cannot reach.
        seed(ALL_THREE)
        response = client.get("/api/smart-alerts")
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("top_picks", response.json())


if __name__ == "__main__":
    unittest.main(verbosity=2)

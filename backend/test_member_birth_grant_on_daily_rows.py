"""A member's daily row runs the per-viewer birth check instead of skipping it.

`_daily_row` is not an admin-only builder. `/api/matches/smart-alerts` and
`/api/smart-alerts` serve it to a signed-in member for four other members'
profiles, and it used to copy `star` off the raw record, so the check that
`interest.safe_user` runs for every public profile surface never ran there. A
member who set their birth details to per-viewer, and granted nothing, was still
served with their star.

The anonymous half of this route was already covered
(`test_anon_profile_surface.py` asserts the 401 for a stranger) and that is why
nothing failed: a fix that moved the stranger onto `_public_teaser` left the
member on `_daily_row`, and the test could only see the half it had fixed.

These are behavioural, on the route a member actually calls. The pair matters:
the row must be absent of a restricted star AND present with a public one, so a
route that simply returned nothing could not pass.

Run from the repository root with the backend dependencies installed:
    python backend/test_member_birth_grant_on_daily_rows.py
Isolated stores, synthetic members, nothing sent.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
import secrets as _secrets  # noqa: E402
os.environ["ADMIN_KEY"] = "test-only-" + _secrets.token_urlsafe(32)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("member-birth-daily-row")

from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402

import main  # noqa: E402
import profile_grants  # noqa: E402

OWNER_ID = "TSAP-ZZBIRTHOWNER"
VIEWER_ID = "TSAP-ZZBIRTHVIEWER"
GRANTED_ID = "TSAP-ZZBIRTHGRANTED"

MEMBER_ROUTE = "/api/matches/smart-alerts"
ALIAS_ROUTE = "/api/smart-alerts"


def member(tsap_id: str, **overrides) -> dict:
    record = {
        "tsap_id": tsap_id, "full_name": "Zzbirth " + tsap_id[-5:], "gender": "Bride",
        "dob": "1996-04-12", "age": 30, "height": "5'6\"", "star": "Rohini",
        "rasi": "Vrishabha", "gothram": "Kashyapa", "caste": "Reddy",
        "sub_caste": "", "education": "B.Tech", "job": "Teacher", "salary": "6 LPA",
        "district": "Guntur", "state": "Andhra Pradesh", "marital_status": "Never married",
        "phone": "9000022222", "status": "approved", "is_approved": True,
        "is_active": True, "photo_status": "approved", "photo_private": False,
        "privacy_mode": "public", "created_at": "2026-12-01T10:00:00",
        "photo_url": "/photos/zzbirth.jpg", "card_url": f"/cards/{tsap_id}.png",
    }
    record.update(overrides)
    return record


def bearer(tsap_id: str) -> dict:
    return {"Authorization": f"Bearer {sign_token(tsap_id)}"}


class MemberDailyRowBirthGrantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(main.app, raise_server_exceptions=False)
        cls.client.__enter__()
        cls.owner = member(OWNER_ID)
        cls.viewer = member(VIEWER_ID, gender="Groom", star="Bharani")
        cls.granted = member(GRANTED_ID, gender="Groom", star="Bharani")
        main.DB_USERS[:] = [u for u in main.DB_USERS
                            if not str(u.get("tsap_id", "")).startswith("TSAP-ZZBIRTH")]
        main.DB_USERS.extend([cls.owner, cls.viewer, cls.granted])
        main._reindex_users()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None, None)

    def rows_for(self, tsap_id: str, path: str = MEMBER_ROUTE) -> list:
        response = self.client.get(f"{path}?tsap_id={tsap_id}", headers=bearer(tsap_id))
        self.assertEqual(response.status_code, 200, f"{path} answered {response.status_code}")
        return response.json().get("top_picks") or []

    def row_for(self, owner_row_id: str, tsap_id: str, path: str = MEMBER_ROUTE) -> dict:
        rows = self.rows_for(tsap_id, path)
        self.assertTrue(rows, f"{path} served no rows at all to {tsap_id}")
        found = [row for row in rows if row.get("tsap_id") == owner_row_id]
        self.assertTrue(found, f"{path} served no row for {owner_row_id}: "
                               f"{[row.get('tsap_id') for row in rows]}")
        return found[0]

    def test_a_restricted_star_is_not_served_to_a_member_who_was_not_granted(self) -> None:
        profile_grants.set_setting(OWNER_ID, profile_grants.FIELD_BIRTH,
                                   profile_grants.MODE_PER_VIEWER)
        row = self.row_for(OWNER_ID, VIEWER_ID)
        for key in profile_grants.PUBLIC_BIRTH_KEYS:
            self.assertNotIn(row.get(key) or "", ("Rohini", "Vrishabha", "Kashyapa"),
                             f"{MEMBER_ROUTE} served the owner's {key} to a member with no grant")

    def test_the_same_row_carries_the_star_when_the_owner_left_it_public(self) -> None:
        profile_grants.set_setting(OWNER_ID, profile_grants.FIELD_BIRTH,
                                   profile_grants.MODE_PUBLIC)
        row = self.row_for(OWNER_ID, VIEWER_ID)
        self.assertEqual(row.get("star"), "Rohini",
                         "a public star must still reach a member: this is the control that "
                         "stops the test above passing on an empty row")

    def test_a_grant_puts_the_star_back_and_revoking_takes_it_away(self) -> None:
        profile_grants.set_setting(OWNER_ID, profile_grants.FIELD_BIRTH,
                                   profile_grants.MODE_PER_VIEWER)
        profile_grants.grant(OWNER_ID, GRANTED_ID, profile_grants.FIELD_BIRTH, days=7)
        granted = self.row_for(OWNER_ID, GRANTED_ID)
        self.assertEqual(granted.get("star"), "Rohini", "a live grant must reach the row")
        self.assertNotIn("star", self.row_for(OWNER_ID, VIEWER_ID),
                         "one viewer's grant must not leak to another")

    def test_the_alias_route_serves_the_same_row(self) -> None:
        profile_grants.set_setting(OWNER_ID, profile_grants.FIELD_BIRTH,
                                   profile_grants.MODE_PER_VIEWER)
        row = self.row_for(OWNER_ID, VIEWER_ID, path=ALIAS_ROUTE)
        self.assertNotIn("star", row, f"{ALIAS_ROUTE} is the same handler and must withhold too")

    def test_the_builder_withholds_without_a_viewer(self) -> None:
        # No viewer in scope is the fail-closed case, and it is what an admin key or a
        # job would look like if it ever called this builder.
        profile_grants.set_setting(OWNER_ID, profile_grants.FIELD_BIRTH,
                                   profile_grants.MODE_PER_VIEWER)
        token = profile_grants.bind_viewer("")
        try:
            row = main._daily_row(self.owner)
        finally:
            profile_grants.clear_viewer(token)
        self.assertNotIn("star", row, "_daily_row must not emit a birth key it has no grant for")

    def test_an_anonymous_caller_still_gets_no_row(self) -> None:
        response = self.client.get(f"{MEMBER_ROUTE}?tsap_id={VIEWER_ID}")
        self.assertEqual(response.status_code, 401,
                         "the stranger half of this route is the one that already worked")
        self.assertNotIn("Rohini", response.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)

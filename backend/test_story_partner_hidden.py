"""A story stops being public when either member it names stops being listed.

The public feed already asked the approved-member question about the submitter.
It did not ask it about the partner, so a member who hid their profile stayed
named as the other half of a couple in a story they are the subject of.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "story-partner-hidden-test-secret")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("story-partner-hidden")

import advanced11 as A11  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)

SUBMITTER = "TSAP-STORY-SUBMITTER-01"
PARTNER_VISIBLE = "TSAP-STORY-PARTNER-OK-02"
PARTNER_HIDDEN = "TSAP-STORY-PARTNER-HID-03"
PARTNER_UNKNOWN = "TSAP-STORY-PARTNER-NONE-04"


def member(tsap_id: str, name: str, **changes) -> dict:
    row = {
        "tsap_id": tsap_id, "full_name": name, "gender": "Bride", "age": 28,
        "status": "approved", "is_approved": True, "is_active": True,
        "photo_status": "approved", "photo_url": f"/photos/{tsap_id}_photo.jpg",
        "photo_urls": [f"/photos/{tsap_id}_photo.jpg"], "phone": "9100000001",
        "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "created_at": "2026-01-01T00:00:00",
    }
    row.update(changes)
    return row


def story(story_id: str, partner_id: str, text: str) -> dict:
    return {
        "story_id": story_id, "tsap_id": SUBMITTER, "partner_id": partner_id,
        "couple_names": "A & B", "text": text, "photo_url": "",
        "district": "Hyderabad", "status": "approved", "likes": 0,
        "created_at": "2026-02-01T00:00:00", "reviewed_at": "2026-02-01T00:00:00",
        "review_note": "",
    }


class StoryPartnerHidden(unittest.TestCase):
    def setUp(self):
        self.users = list(M.DB_USERS)
        self.stories = list(A11.STORIES)
        M.DB_USERS.clear()
        A11.STORIES.clear()
        M.DB_USERS.extend([
            member(SUBMITTER, "Submitting Person"),
            member(PARTNER_VISIBLE, "Visible Partner"),
            # The real hide shape: the member withdraws their profile.
            member(PARTNER_HIDDEN, "Hidden Partner", status="hidden", is_approved=False),
        ])
        A11.STORIES.extend([
            story("STORY-VISIBLE", PARTNER_VISIBLE, "we met here and it worked"),
            story("STORY-HIDDEN", PARTNER_HIDDEN, "our families agreed quickly"),
            story("STORY-UNKNOWN", PARTNER_UNKNOWN, "we are still deciding"),
            story("STORY-NO-PARTNER", "", "a story with no partner recorded"),
        ])

    def tearDown(self):
        M.DB_USERS[:] = self.users
        A11.STORIES[:] = self.stories

    def feed(self) -> dict:
        response = client.get("/api/stories")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        return {row["story_id"]: row for row in body["stories"]}

    def test_hidden_partner_story_is_not_public(self):
        self.assertNotIn("STORY-HIDDEN", self.feed())

    def test_visible_partner_story_is_public(self):
        # The control: the same route, the same submitter, a partner who is listed.
        self.assertIn("STORY-VISIBLE", self.feed())

    def test_unresolvable_partner_fails_closed(self):
        self.assertNotIn("STORY-UNKNOWN", self.feed())

    def test_story_without_partner_still_public(self):
        # No partner recorded is not the same as a partner who is hidden.
        self.assertIn("STORY-NO-PARTNER", self.feed())

    def test_hidden_partner_identifiers_never_leave_the_server(self):
        for row in self.feed().values():
            self.assertNotIn("partner_id", row)
            self.assertNotIn("tsap_id", row)


if __name__ == "__main__":
    unittest.main(verbosity=2)

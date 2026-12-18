"""The biodata card and the photo file must obey the same visibility rule as the profile.

Synthetic members only, isolated temp stores, no live data.

What this pins, and why each case exists:
  * an approved, visible member's card serves to a signed-in member (the feature still works);
  * a hidden, deleted or unapproved member's card does NOT serve, and neither does a
    nonexistent id -- and all four refusals are byte-identical, so a caller cannot tell
    "deleted" from "never existed";
  * the same four states on the photo file, because the photo route is the other way a
    member's media leaves the server;
  * the owner keeps access to their own card, which is the site's existing rule
    (test_public_profile_visibility.py pins it) and not an exposure;
  * a wiring test that fails if the approval call is removed from the route. Without it,
    a future edit could delete the gate and every other case here would still pass,
    because they would be asserting a 404 that no longer depends on the gate.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["WA_TEST_FAST"] = "0"
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("OTP_DEV_MODE", "true")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("card-visibility")

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

VIEWER = "TSAP-CARD-VIEWER-1"
APPROVED = "TSAP-CARD-APPROVED-1"
HIDDEN = "TSAP-CARD-HIDDEN-1"
DELETED = "TSAP-CARD-DELETED-1"
UNAPPROVED = "TSAP-CARD-PENDING-1"
MISSING = "TSAP-CARD-MISSING-1"


def _member(tsap_id: str, **overrides) -> dict:
    record = {
        "tsap_id": tsap_id,
        "full_name": "Card Visibility " + tsap_id[-6:],
        "gender": "Bride",
        "age": 28,
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "education": "Member-entered test education",
        "job": "Member-entered test work",
        "salary": "Member-entered test salary",
        "star": "Rohini",
        "rasi": "Vrishabha",
        "gothram": "Kashyapa",
        "dosham": "No",
        "phone": "9999911" + tsap_id[-3:].rjust(3, "0"),
        "status": "approved",
        "is_approved": True,
        "is_active": True,
        "photo_status": "approved",
        "photo_url": "/photos/card-visibility-%s.jpg" % tsap_id,
        "photo_urls": ["/photos/card-visibility-%s.jpg" % tsap_id],
        "photo_private": False,
        "privacy_mode": "public",
    }
    record.update(overrides)
    return record


class CardVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        main.DB_USERS[:] = [
            _member(VIEWER),
            _member(APPROVED),
            _member(HIDDEN, status="hidden", is_active=True, is_approved=True),
            _member(DELETED, status="deleted", is_active=False, is_approved=False),
            _member(UNAPPROVED, status="pending", is_approved=False),
        ]
        assert main._persist_core_state()
        # The card route serves a rendered PNG, so each fixture member needs a file.
        Path(main.CARD_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
        for tsap in (APPROVED, HIDDEN, DELETED, UNAPPROVED, MISSING):
            Image.new("RGB", (32, 32), (120, 30, 40)).save(
                os.path.join(main.CARD_MEDIA_DIR, tsap + ".png"))
        Path(main.PHOTO_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
        for tsap in (APPROVED, HIDDEN, DELETED, UNAPPROVED):
            Image.new("RGB", (600, 600), (200, 200, 200)).save(
                os.path.join(main.PHOTO_MEDIA_DIR, "card-visibility-%s.jpg" % tsap))

    def setUp(self) -> None:
        self.client = TestClient(main.app, raise_server_exceptions=False)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.headers = {"X-TSAP-Token": main.sign_token(VIEWER)}

    # ---- the card ---------------------------------------------------------
    def card(self, tsap_id: str):
        return self.client.get("/cards/%s.png" % tsap_id, headers=self.headers)

    def test_approved_member_card_serves(self):
        response = self.card(APPROVED)
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertEqual(response.headers.get("content-type"), "image/png")
        self.assertEqual(response.headers.get("cache-control"), "private, no-store")

    def test_hidden_deleted_unapproved_and_missing_are_all_refused(self):
        for tsap_id in (HIDDEN, DELETED, UNAPPROVED, MISSING):
            with self.subTest(tsap_id=tsap_id):
                response = self.card(tsap_id)
                self.assertEqual(response.status_code, 404, response.text[:200])

    def test_every_refusal_is_byte_identical(self):
        bodies = {tsap_id: self.card(tsap_id) for tsap_id in (HIDDEN, DELETED, UNAPPROVED, MISSING)}
        first = bodies[HIDDEN]
        for tsap_id, response in bodies.items():
            with self.subTest(tsap_id=tsap_id):
                self.assertEqual(response.status_code, first.status_code)
                self.assertEqual(response.content, first.content)
                self.assertEqual(response.headers.get("content-type"), first.headers.get("content-type"))

    def test_owner_keeps_their_own_card(self):
        owner_headers = {"X-TSAP-Token": main.sign_token(DELETED)}
        response = self.client.get("/cards/%s.png" % DELETED, headers=owner_headers)
        self.assertEqual(response.status_code, 200, response.text[:200])

    # ---- the photo file ---------------------------------------------------
    def photo(self, tsap_id: str):
        return self.client.get("/photos/card-visibility-%s.jpg" % tsap_id,
                               headers={"X-TSAP-Token": main.sign_token(VIEWER)})

    def test_photo_obeys_the_same_four_states(self):
        # One file, five owners in different states: the route resolves the owner from the
        # media index, so the state of that owner decides the answer.
        for tsap_id, expected in ((APPROVED, 200), (HIDDEN, 404), (DELETED, 404), (UNAPPROVED, 404)):
            with self.subTest(tsap_id=tsap_id):
                response = self.photo(tsap_id)
                self.assertEqual(response.status_code, expected, response.text[:200])

    # ---- the wiring -------------------------------------------------------
    def test_the_gate_is_what_decides(self):
        """If the approval call is removed from the card route, this fails.

        Forcing the predicate False must refuse an approved member's card, and forcing it
        True must serve a deleted member's card. A route that does not call the predicate
        cannot satisfy both.
        """
        with patch.object(main, "_is_approved_profile", lambda _profile: False):
            self.assertEqual(self.card(APPROVED).status_code, 404)
        with patch.object(main, "_is_approved_profile", lambda _profile: True):
            self.assertEqual(self.card(DELETED).status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)

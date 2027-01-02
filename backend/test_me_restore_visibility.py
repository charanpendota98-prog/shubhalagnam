"""Hide-profile restore: owner-only undo, and no silent re-publish.

Every store is isolated to a temp directory; nothing here touches live data.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("OTP_DEV_MODE", "true")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("me-restore-visibility")

import hardening  # noqa: E402
import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def _member(tsap_id: str, name: str, **extra):
    row = {
        "tsap_id": tsap_id,
        "full_name": name,
        "gender": "Groom",
        "phone": "9" + tsap_id[-9:].rjust(9, "0")[-9:],
        "age": 30,
        "height": "5'8\"",
        "marital_status": "Pelli Kaledu",
        "religion": "Hindu",
        "caste": "Reddy",
        "state": "TS",
        "district": "Hyderabad",
        "education": "B.Tech",
        "job": "Software",
        "status": "active",
        "approved": True,
        "is_approved": True,
        "is_active": True,
        "photo_status": "approved",
        "credits": 1,
    }
    row.update(extra)
    return row


class RestoreVisibilityTests(unittest.TestCase):
    def setUp(self) -> None:
        # Each test gets its own ids: the identity store keeps per-id state for
        # the life of the process, so reusing one id would leak a previous hide.
        suffix = self._testMethodName[:10].upper()
        self.owner = f"TSAP-RST-OWN-{suffix}"
        self.other = f"TSAP-RST-OTH-{suffix}"
        self.legacy = f"TSAP-RST-LEG-{suffix}"
        main.DB_USERS[:] = [
            _member(self.owner, "Restore Owner"),
            _member(self.other, "Another Member"),
            _member(self.legacy, "Legacy Hidden"),
        ]
        main.DB_INTERESTS.clear()
        self.client = TestClient(main.app)
        self.owner_token = hardening.sign_token(self.owner)
        self.other_token = hardening.sign_token(self.other)

    def _hide(self, tsap_id: str, token: str):
        return self.client.post(
            "/api/user/delete-account",
            json={"tsap_id": tsap_id, "reason": "pausing_search", "intent": "hide"},
            headers={"X-Tsap-Token": token},
        )

    def _restore(self, tsap_id: str, token: str):
        return self.client.post(
            f"/api/profile/{tsap_id}/restore",
            json={"tsap_id": tsap_id},
            headers={"X-Tsap-Token": token},
        )

    def test_hide_records_the_prior_state_and_restore_brings_it_back(self) -> None:
        self.assertEqual(self._hide(self.owner, self.owner_token).status_code, 200)
        hidden = main._find_user(self.owner)
        self.assertFalse(main._is_approved_profile(hidden))
        self.assertEqual(str(hidden.get("hidden_from_status")), "active")
        self.assertIs(hidden.get("hidden_from_is_approved"), True)

        response = self._restore(self.owner, self.owner_token)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["profile_visibility"], "visible")
        self.assertFalse(body["needs_review"])

        restored = main._find_user(self.owner)
        self.assertEqual(str(restored.get("status")), "active")
        self.assertIs(restored.get("is_approved"), True)
        self.assertIs(restored.get("is_active"), True)
        self.assertNotIn("hidden_from_status", restored)
        self.assertTrue(main._is_approved_profile(restored), "restored profile must be listable again")

    def test_a_member_cannot_restore_somebody_elses_profile(self) -> None:
        self.assertEqual(self._hide(self.owner, self.owner_token).status_code, 200)
        response = self._restore(self.owner, self.other_token)
        # A signed-in member who is not the record's owner: refused, and told that rather
        # than told to sign in. The no-token case below keeps 401, where the message is true.
        self.assertEqual(response.status_code, 403, response.text)
        still_hidden = main._find_user(self.owner)
        self.assertEqual(str(still_hidden.get("status")), "deleted")
        self.assertFalse(main._is_approved_profile(still_hidden))

    def test_a_request_with_no_token_cannot_restore(self) -> None:
        self.assertEqual(self._hide(self.owner, self.owner_token).status_code, 200)
        response = self.client.post(
            f"/api/profile/{self.owner}/restore",
            json={"tsap_id": self.owner},
        )
        self.assertEqual(response.status_code, 401, response.text)
        self.assertEqual(str(main._find_user(self.owner).get("status")), "deleted")

    def test_a_hide_with_no_recorded_prior_state_goes_to_staff_review(self) -> None:
        legacy = main._find_user(self.legacy)
        legacy.update({
            "status": "deleted",
            "is_active": False,
            "is_approved": False,
            "approved": False,
            "deleted_at": "2026-11-01T00:00:00",
            "deletion_reason": "pausing_search",
        })
        response = self._restore(self.legacy, hardening.sign_token(self.legacy))
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["profile_visibility"], "pending_review")
        self.assertTrue(body["needs_review"])

        restored = main._find_user(self.legacy)
        self.assertEqual(str(restored.get("status")), "pending")
        self.assertIs(restored.get("is_approved"), False)
        self.assertFalse(main._is_approved_profile(restored), "an unrecorded hide must never re-publish itself")

    def test_a_profile_that_is_not_hidden_is_not_restored(self) -> None:
        response = self._restore(self.other, self.other_token)
        self.assertEqual(response.status_code, 409, response.text)


if __name__ == "__main__":
    unittest.main()

"""Consent gate for the logged-out profile window.

The window may show a profile only when the record is approved AND carries the
member's own public_preview_consent flag. These tests use fixtures only; no real
member record is read, written or flagged.

Run from the repository root with backend dependencies installed:
    python backend/test_public_window_consent.py
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["WA_TEST_FAST"] = "0"
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["PUBLIC_WINDOW_ENABLED"] = "1"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("public-window-consent")

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

CONSENTED_ID = "TSAP-WINDOW-CONSENTED"
APPROVED_ONLY_ID = "TSAP-WINDOW-APPROVED-ONLY"
PENDING_ID = "TSAP-WINDOW-PENDING"
CONSENTED_PENDING_ID = "TSAP-WINDOW-CONSENTED-PENDING"

IDENTITY_KEYS = {"full_name", "caste", "sub_caste", "education", "education_detail",
                 "job", "company", "salary", "phone", "phone_masked", "email",
                 "about_myself", "family_details", "tsap_id", "photo_urls",
                 "photo_status", "privacy_mode", "photo_private"}
# placement_label came off this shape on 2026-12-21 with the other producers of it:
# no client ever read it, and `boosted` carries the same fact.
ALLOWED_KEYS = {"profile_for", "gender", "age", "marital_status", "district", "state",
                "has_photo", "photo_url", "selfie_verified", "id_verified",
                "boosted", "teaser",
                # The voice note's opt-in state, added 2026-12-21 with the session rule for
                # member media: a visitor is told there is something to hear once they sign
                # in. It is a boolean about the member's own choice, not content.
                "has_voice"}


def member(tsap_id: str, **overrides) -> dict:
    record = {
        "tsap_id": tsap_id, "full_name": "Window Fixture Name", "gender": "Bride", "age": 28,
        "caste": "Fixture Community", "education": "Fixture Education",
        "job": "Fixture Occupation", "salary": "Fixture Salary", "district": "Hyderabad",
        "state": "TS", "phone": "9000022222", "email": "fixture@example.invalid",
        "status": "approved", "is_approved": True, "is_active": True,
        "photo_status": "approved", "photo_private": True, "privacy_mode": "private",
        "marital_status": "Never married", "created_at": "2026-12-10T10:00:00",
        "about_myself": "Fixture introduction with 9000022222 inside it.",
    }
    record.update(overrides)
    return record


class PublicWindowConsentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(main.app, raise_server_exceptions=False)
        cls.client.__enter__()
        cls.users = [
            member(CONSENTED_ID, public_preview_consent=True),
            member(APPROVED_ONLY_ID, district="Secunderabad"),         # approved, never consented
            member(PENDING_ID, status="pending", is_approved=False),   # not approved
            member(CONSENTED_PENDING_ID, status="pending", is_approved=False,
                   public_preview_consent=True),                       # consented but not approved
        ]
        main.DB_USERS[:] = [u for u in main.DB_USERS
                            if not str(u.get("tsap_id", "")).startswith("TSAP-WINDOW")]
        main.DB_USERS.extend(cls.users)
        main._reindex_users()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None, None)

    def body(self) -> str:
        return self.client.get("/api/public/window?limit=12").text

    # --- the gate -----------------------------------------------------------
    def test_consented_approved_profile_appears(self) -> None:
        payload = self.client.get("/api/public/window?limit=12").json()
        self.assertTrue(payload["enabled"])
        self.assertEqual(payload["count"], 1, payload)
        self.assertEqual(payload["total_eligible"], 1, payload)

    def test_approved_profile_without_consent_never_reaches_the_response(self) -> None:
        """The negative that matters: absent from the body, not hidden by the UI."""
        payload = self.client.get("/api/public/window?limit=12").json()
        # The two rows are indistinguishable on the public fields, so assert on the
        # count and on the fact that exactly one row came back.
        self.assertEqual(payload["count"], 1,
                         f"approved-but-not-consented profile reached the response: {payload}")
        self.assertEqual(payload["total_eligible"], 1,
                         f"eligible count includes a profile that never consented: {payload}")
        # The non-consenting fixture is the only row from Secunderabad, so this names
        # the exact record that must never leave the server.
        self.assertNotIn("Secunderabad", self.body(),
                         "the approved-but-not-consented profile was published to a visitor")

    def test_non_approved_profile_never_appears_even_with_consent(self) -> None:
        payload = self.client.get("/api/public/window?limit=12").json()
        self.assertEqual(payload["total_eligible"], 1, payload)

    def test_response_carries_no_contact_or_identity_field(self) -> None:
        payload = self.client.get("/api/public/window?limit=12").json()
        for row in payload["profiles"]:
            self.assertFalse(IDENTITY_KEYS & set(row), IDENTITY_KEYS & set(row))
            self.assertTrue(ALLOWED_KEYS >= set(row), set(row) - ALLOWED_KEYS)
        body = self.body()
        for value in ("Window Fixture Name", "Fixture Community", "Fixture Education",
                      "Fixture Occupation", "Fixture Salary", "9000022222",
                      "fixture@example.invalid"):
            self.assertNotIn(value, body, f"window body leaked {value!r}")

    def test_flag_off_returns_nothing(self) -> None:
        original = os.environ.get("PUBLIC_WINDOW_ENABLED")
        os.environ["PUBLIC_WINDOW_ENABLED"] = "0"
        try:
            payload = self.client.get("/api/public/window?limit=12").json()
        finally:
            if original is None:
                os.environ.pop("PUBLIC_WINDOW_ENABLED", None)
            else:
                os.environ["PUBLIC_WINDOW_ENABLED"] = original
        self.assertFalse(payload["enabled"])
        self.assertEqual(payload["count"], 0)
        self.assertEqual(payload["profiles"], [])

    # --- the member's own control ------------------------------------------
    def test_owner_sees_their_current_choice(self) -> None:
        headers = {"X-Tsap-Token": main.sign_token(CONSENTED_ID)}
        payload = self.client.get(f"/api/me/{CONSENTED_ID}/public-preview-consent", headers=headers).json()
        self.assertTrue(payload["consent"])
        self.assertTrue(payload["visible_now"])
        self.assertIn("phone", payload["hidden_fields"])

    def test_owner_can_turn_it_on_and_the_profile_appears(self) -> None:
        headers = {"X-Tsap-Token": main.sign_token(APPROVED_ONLY_ID)}
        before = self.client.get("/api/public/window?limit=12").json()["count"]
        setter = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                  headers=headers, json={"consent": True})
        self.assertEqual(setter.status_code, 200, setter.text)
        self.assertTrue(setter.json()["consent"])
        after = self.client.get("/api/public/window?limit=12").json()
        self.assertEqual(after["count"], before + 1, after)
        self.assertIn("Secunderabad", self.body())
        cleared = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                   headers=headers, json={"consent": False})
        self.assertEqual(cleared.status_code, 200, cleared.text)
        self.assertFalse(cleared.json()["consent"])
        self.assertNotIn("Secunderabad", self.body())

    def test_only_the_owner_can_change_it(self) -> None:
        before = dict(next(u for u in main.DB_USERS if u.get("tsap_id") == APPROVED_ONLY_ID))
        other = {"X-Tsap-Token": main.sign_token(CONSENTED_ID)}
        response = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                    headers=other, json={"consent": True})
        self.assertEqual(response.status_code, 403, response.text)
        anonymous = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                     json={"consent": True})
        self.assertEqual(anonymous.status_code, 401, anonymous.text)
        after = next(u for u in main.DB_USERS if u.get("tsap_id") == APPROVED_ONLY_ID)
        self.assertEqual(before.get("public_preview_consent"), after.get("public_preview_consent"))

    def test_a_vague_value_is_rejected(self) -> None:
        headers = {"X-Tsap-Token": main.sign_token(APPROVED_ONLY_ID)}
        for body in ({}, {"consent": None}, {"consent": "maybe"}):
            response = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                        headers=headers, json=body)
            self.assertIn(response.status_code, (400, 422), f"{body} -> {response.status_code}")
        self.assertNotIn("Secunderabad", self.body())

    # --- the flag and its audit entry are one write -------------------------
    def _record(self, tsap_id: str) -> dict:
        return next(u for u in main.DB_USERS if u.get("tsap_id") == tsap_id)

    def _forget_choice(self, tsap_id: str) -> None:
        self._record(tsap_id).pop("public_preview_consent", None)

    def test_a_ledger_failure_stores_no_consent_and_shows_the_member_an_error(self) -> None:
        """A consent we cannot record must not be acted on."""
        self._forget_choice(APPROVED_ONLY_ID)
        self.addCleanup(self._forget_choice, APPROVED_ONLY_ID)
        headers = {"X-Tsap-Token": main.sign_token(APPROVED_ONLY_ID)}
        with mock.patch.object(main, "log_consent", side_effect=RuntimeError("ledger unavailable")):
            response = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                        headers=headers, json={"consent": True})
        self.assertEqual(response.status_code, 503, response.text)
        self.assertIn("not saved", response.text.lower())
        self.assertNotIn("public_preview_consent", self._record(APPROVED_ONLY_ID),
                         "the flag was stored even though its ledger entry failed")
        state = self.client.get(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                headers=headers).json()
        self.assertFalse(state["consent"])
        self.assertNotIn("Secunderabad", self.body(),
                         "a consent with no audit entry reached the public window")

    def test_a_ledger_failure_still_hides_the_member_and_records_the_gap(self) -> None:
        """Turning off is a request to stop being exposed, so it is honoured without the ledger.

        The other half of the asymmetry is pinned by
        test_a_ledger_failure_stores_no_consent_and_shows_the_member_an_error: ON still
        refuses when the ledger cannot be written.
        """
        self._record(APPROVED_ONLY_ID)["public_preview_consent"] = True
        self.addCleanup(self._forget_choice, APPROVED_ONLY_ID)
        headers = {"X-Tsap-Token": main.sign_token(APPROVED_ONLY_ID)}
        with mock.patch.object(main, "log_consent", side_effect=RuntimeError("ledger unavailable")), \
                mock.patch("builtins.print") as printed:
            response = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                        headers=headers, json={"consent": False})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()["consent"])
        self.assertIs(self._record(APPROVED_ONLY_ID)["public_preview_consent"], False,
                      "a member who asked to be hidden kept their consent on")
        self.assertNotIn("Secunderabad", self.body(),
                         "a member who asked to be hidden stayed visible to visitors")
        lines = [c.args[0] for c in printed.call_args_list
                 if c.args and isinstance(c.args[0], str) and "[CONSENT-RECONCILE]" in c.args[0]]
        self.assertEqual(len(lines), 1, printed.call_args_list)
        self.assertIn(APPROVED_ONLY_ID, lines[0])
        self.assertIn("public_preview_off", lines[0])
        self.assertIn("ledger unavailable", lines[0])

    def test_consent_and_its_ledger_entry_are_written_together(self) -> None:
        self._forget_choice(APPROVED_ONLY_ID)
        self.addCleanup(self._forget_choice, APPROVED_ONLY_ID)
        headers = {"X-Tsap-Token": main.sign_token(APPROVED_ONLY_ID)}
        before = len(main.CONSENT_LEDGER)
        turned_on = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                     headers=headers, json={"consent": True})
        self.assertEqual(turned_on.status_code, 200, turned_on.text)
        self.assertIs(self._record(APPROVED_ONLY_ID)["public_preview_consent"], True)
        on_rows = [r for r in main.CONSENT_LEDGER[before:]
                   if r.get("actor_id") == APPROVED_ONLY_ID and r.get("action") == "public_preview_on"]
        self.assertEqual(len(on_rows), 1, main.CONSENT_LEDGER[before:])
        self.assertTrue(on_rows[0].get("at"), "the ledger entry carries no timestamp")
        middle = len(main.CONSENT_LEDGER)
        turned_off = self.client.post(f"/api/me/{APPROVED_ONLY_ID}/public-preview-consent",
                                      headers=headers, json={"consent": False})
        self.assertEqual(turned_off.status_code, 200, turned_off.text)
        self.assertIs(self._record(APPROVED_ONLY_ID)["public_preview_consent"], False)
        off_rows = [r for r in main.CONSENT_LEDGER[middle:]
                    if r.get("actor_id") == APPROVED_ONLY_ID and r.get("action") == "public_preview_off"]
        self.assertEqual(len(off_rows), 1, main.CONSENT_LEDGER[middle:])


if __name__ == "__main__":
    unittest.main(verbosity=2)

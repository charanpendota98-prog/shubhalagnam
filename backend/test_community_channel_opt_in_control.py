"""The member's own community-channel switch, and the flag the router already reads.

channels_config.route_profile refuses the caste/community destination unless the
record carries community_channel_opt_in. Nothing on the site used to write that
flag, while the privacy page told members they could stop channels/WhatsApp
sharing - a promise with no control behind it. These tests pin the control: the
owner sets it both ways, the router reads back exactly what was written, and a
viewer cannot set it for somebody else.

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

isolate_test_stores("community-channel-opt-in")

import hardening  # noqa: E402
import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OWNER = "TSAP-CCO-OWNER"
VIEWER = "TSAP-CCO-VIEWER"


def _member(tsap_id: str, name: str, **extra) -> dict:
    row = {
        "tsap_id": tsap_id,
        "full_name": name,
        "gender": "Bride",
        "phone": "90000" + str(abs(hash(tsap_id)) % 100000).rjust(5, "0"),
        "age": 26,
        "marital_status": "Never married",
        "religion": "Hindu",
        # A caste the router resolves to its own community channel, so the note
        # route_profile writes about the opt-in is observable in these tests.
        "caste": "Reddy",
        "state": "TS",
        "district": "Nalgonda",
        "education": "B.Tech",
        "job": "Software Engineer",
        "status": "approved",
        "is_approved": True,
        "is_active": True,
        "photo_status": "approved",
    }
    row.update(extra)
    return row


class CommunityChannelOptInControlTests(unittest.TestCase):
    def setUp(self) -> None:
        main.DB_USERS[:] = [
            _member(OWNER, "Opt In Owner"),
            _member(VIEWER, "Another Member", caste="Kamma"),
        ]
        main._reindex_users()
        self.client = TestClient(main.app, raise_server_exceptions=False)
        self.owner_token = hardening.sign_token(OWNER)
        self.viewer_token = hardening.sign_token(VIEWER)

    def _get(self, tsap_id: str = OWNER, token: str | None = None):
        headers = {"X-Tsap-Token": token} if token else {}
        return self.client.get(f"/api/me/{tsap_id}/community-channel-opt-in", headers=headers)

    def _post(self, value, tsap_id: str = OWNER, token: str | None = None):
        headers = {"X-Tsap-Token": token} if token else {}
        return self.client.post(
            f"/api/me/{tsap_id}/community-channel-opt-in",
            json={"opt_in": value},
            headers=headers,
        )

    # --- the default -------------------------------------------------------
    def test_a_member_who_never_opted_in_reads_as_off(self) -> None:
        response = self._get(token=self.owner_token)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIs(response.json()["opt_in"], False)

    # --- the control -------------------------------------------------------
    def test_the_owner_can_turn_it_on_and_off_again(self) -> None:
        on = self._post(True, token=self.owner_token)
        self.assertEqual(on.status_code, 200, on.text)
        self.assertIs(on.json()["opt_in"], True)
        self.assertIs(main._find_user(OWNER).get("community_channel_opt_in"), True)
        self.assertIs(self._get(token=self.owner_token).json()["opt_in"], True)

        off = self._post(False, token=self.owner_token)
        self.assertEqual(off.status_code, 200, off.text)
        self.assertIs(off.json()["opt_in"], False)
        self.assertIs(main._find_user(OWNER).get("community_channel_opt_in"), False)
        self.assertIs(self._get(token=self.owner_token).json()["opt_in"], False)

    def test_the_router_reads_what_the_control_wrote(self) -> None:
        """The control and the posting router must not hold two opinions."""
        before = main.route_profile(main._find_user(OWNER))
        self.assertTrue(
            any("has not opted in to a caste-specific listing" in note for note in before["notes"]),
            before["notes"],
        )

        self.assertEqual(self._post(True, token=self.owner_token).status_code, 200)
        after = main.route_profile(main._find_user(OWNER))
        self.assertFalse(
            any("has not opted in to a caste-specific listing" in note for note in after["notes"]),
            after["notes"],
        )

        self.assertEqual(self._post(False, token=self.owner_token).status_code, 200)
        again = main.route_profile(main._find_user(OWNER))
        self.assertTrue(
            any("has not opted in to a caste-specific listing" in note for note in again["notes"]),
            again["notes"],
        )

    # --- who may write it --------------------------------------------------
    def test_a_viewer_cannot_change_somebody_elses_setting(self) -> None:
        response = self._post(True, token=self.viewer_token)
        self.assertEqual(response.status_code, 403, response.text)
        self.assertNotIn("community_channel_opt_in", main._find_user(OWNER))
        self.assertIs(self._get(token=self.owner_token).json()["opt_in"], False)

    def test_a_viewer_cannot_read_somebody_elses_setting(self) -> None:
        response = self._get(token=self.viewer_token)
        self.assertEqual(response.status_code, 403, response.text)

    def test_no_token_is_refused(self) -> None:
        self.assertEqual(self._post(True).status_code, 401)
        self.assertEqual(self._get().status_code, 401)

    # --- input -------------------------------------------------------------
    def test_a_value_that_is_not_a_boolean_is_refused(self) -> None:
        response = self._post("maybe", token=self.owner_token)
        self.assertEqual(response.status_code, 400, response.text)
        self.assertNotIn("community_channel_opt_in", main._find_user(OWNER))


if __name__ == "__main__":
    unittest.main(verbosity=2)

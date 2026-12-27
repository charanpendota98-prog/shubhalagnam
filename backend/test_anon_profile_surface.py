"""Anonymous surface privacy: no member identity field may leave an unauthenticated request.

A signed-out caller may see only the public teaser (age, gender, marital status,
district, state, review badges, and a photo the member chose to make public).
Name, community, education, occupation, salary and contact are member data and
must never appear in a response to a request that carries no member session.

Run from the repository root with backend dependencies installed:
    python backend/test_anon_profile_surface.py
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["WA_TEST_FAST"] = "0"
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("OTP_DEV_MODE", "true")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("anon-profile-surface")

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

IDENTITY_VALUES = {
    "name": "Zznname Sentinel",
    "phone": "9000011111",
    "caste": "Zzcaste Sentinel",
    "education": "Zzedu Sentinel",
    "job": "Zzjob Sentinel",
    "salary": "Zzsalary Sentinel",
}
# Keys that may never appear in an anonymous profile row.
IDENTITY_KEYS = {"full_name", "caste", "sub_caste", "education", "education_detail",
                 "job", "company", "salary", "phone", "phone_masked", "about_myself",
                 "family_details", "tsap_id"}
# The public shape is the projection itself, not a copy of it: a field added to
# main._public_teaser is covered here in one place, and a surface that invents a
# key of its own fails below instead of needing this list edited again.
PUBLIC_KEYS = set(main._public_teaser({}))

APPROVED_ID = "TSAP-ZZSENTINEL1"
PRIVATE_PHOTO_ID = "TSAP-ZZSENTINEL2"
PENDING_ID = "TSAP-ZZSENTINEL3"
DIVORCED_ID = "TSAP-ZZSENTINEL4"


def member(tsap_id: str, **overrides) -> dict:
    record = {
        "tsap_id": tsap_id, "full_name": IDENTITY_VALUES["name"], "gender": "Bride", "age": 27,
        "caste": IDENTITY_VALUES["caste"], "sub_caste": "Zzsub Sentinel",
        "education": IDENTITY_VALUES["education"], "job": IDENTITY_VALUES["job"],
        "salary": IDENTITY_VALUES["salary"], "district": "Zzdistrict Sentinel", "state": "TS",
        "phone": IDENTITY_VALUES["phone"], "status": "approved", "public_preview_consent": True, "is_approved": True,
        "is_active": True, "photo_status": "approved", "photo_private": False,
        "privacy_mode": "public", "marital_status": "Never married",
        "created_at": "2026-12-01T10:00:00", "photo_url": "/photos/zzsentinel.jpg",
    }
    record.update(overrides)
    return record


class AnonymousProfileSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(main.app, raise_server_exceptions=False)
        cls.client.__enter__()
        cls.users = [
            member(APPROVED_ID),
            member(PRIVATE_PHOTO_ID, photo_private=True, privacy_mode="private"),
            member(PENDING_ID, status="pending", is_approved=False),
            member(DIVORCED_ID, marital_status="Divorced"),
        ]
        main.DB_USERS[:] = [u for u in main.DB_USERS
                            if not str(u.get("tsap_id", "")).startswith("TSAP-ZZSENTINEL")]
        main.DB_USERS.extend(cls.users)
        main._reindex_users()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None, None)

    def assertNoIdentity(self, label: str, response, allow: set[str] = frozenset()) -> None:
        self.assertEqual(response.status_code, 200, f"{label} answered {response.status_code}")
        body = response.text
        for field, value in IDENTITY_VALUES.items():
            if field in allow:
                continue
            self.assertNotIn(value, body, f"{label} leaked the member's {field}")

    def assertRowsCarryNoIdentity(self, label: str, rows: list) -> None:
        for row in rows:
            self.assertFalse(IDENTITY_KEYS & set(row),
                             f"{label} row carries identity keys: {IDENTITY_KEYS & set(row)}")

    def test_home_teasers_return_teasers_only(self) -> None:
        # Two correct answers, one per audience. Changed 2026-12-19 with
        # fix/anon-member-counts: the older assertion pinned total_approved == 3 for a
        # signed-out caller, which is the enumeration this test file exists to prevent.
        # Anonymous now gets zeros and a sign-in prompt; a member with a token still
        # gets the strip, and it is still teaser-only.
        anon = self.client.get("/api/home/teasers?limit=8")
        self.assertNoIdentity("/api/home/teasers", anon)
        anon_payload = anon.json()
        self.assertEqual(anon_payload["total_approved"], 0,
                         "a signed-out caller must not learn the member count")
        self.assertEqual(anon_payload["teasers"], [], "a signed-out caller gets no member rows")
        self.assertTrue(anon_payload.get("signin_required"), "the prompt is the point of the envelope")

        from hardening import sign_token

        signed = self.client.get("/api/home/teasers?limit=8",
                                 headers={"X-Tsap-Token": sign_token({"tsap_id": APPROVED_ID})})
        self.assertNoIdentity("/api/home/teasers (signed in)", signed)
        payload = signed.json()
        self.assertEqual(payload["total_approved"], 3, "approved count is wrong for a signed-in member")
        self.assertFalse(payload.get("signin_required"), "a member must not be told to sign in")
        self.assertTrue(payload["teasers"], "a signed-in member must still see the strip")
        for row in payload["teasers"]:
            self.assertFalse(IDENTITY_KEYS & set(row), f"identity keys in teaser: {IDENTITY_KEYS & set(row)}")
            self.assertTrue(PUBLIC_KEYS >= set(row))

    def test_search_teaser_carries_no_identity(self) -> None:
        self.assertNoIdentity("/api/search", self.client.get("/api/search?limit=20"))
        self.assertNoIdentity("/api/search/{id}", self.client.get(f"/api/search/{APPROVED_ID}"))

    def test_featured_and_showcase_strips_carry_no_identity(self) -> None:
        today = main.datetime.utcnow().strftime("%Y-%m-%d")
        original_daily, original_showcase = main._load_daily, main._load_showcase
        main._load_daily = lambda: {today: [APPROVED_ID, DIVORCED_ID]}
        main._load_showcase = lambda: {main._week_key(): {"ids": [APPROVED_ID, DIVORCED_ID], "caste": "Zzcaste Sentinel"}}
        try:
            self.assertNoIdentity("/api/daily-matches", self.client.get("/api/daily-matches"))
            # The showcase campaign label is a public marketing label, not a member's
            # community; the member rows themselves must still carry no identity.
            for path in ("/api/showcase", "/api/showcase/caste", "/api/featured/caste-showcase"):
                response = self.client.get(path)
                self.assertNoIdentity(path, response, allow={"caste"})
                self.assertRowsCarryNoIdentity(path, response.json().get("matches", []))
        finally:
            main._load_daily, main._load_showcase = original_daily, original_showcase

    def test_remarriage_list_carries_no_identity(self) -> None:
        self.assertNoIdentity("/api/second-marriage/profiles",
                              self.client.get("/api/second-marriage/profiles?gender=Bride"))

    def test_similar_profiles_carry_no_identity(self) -> None:
        self.assertNoIdentity("/api/profiles/{id}/similar",
                              self.client.get(f"/api/profiles/{DIVORCED_ID}/similar"))

    def test_smart_alerts_carry_no_identity(self) -> None:
        # Used to assert 200: the route itself answered an anonymous caller and the
        # test then checked that the answer carried no identity. The session-before-
        # lookup prologue now refuses an anonymous caller with 401 before the member
        # lookup, so 401 is this route's contract for a stranger and no profile row is
        # built at all. The refusal body is the only body a stranger can get here, so
        # the no-identity assertion still runs on it.
        response = self.client.get("/api/smart-alerts")
        self.assertEqual(response.status_code, 401,
                         f"/api/smart-alerts answered {response.status_code} to an anonymous caller")
        for field, value in IDENTITY_VALUES.items():
            self.assertNotIn(value, response.text, f"/api/smart-alerts leaked the member's {field}")

    def test_referral_assets_require_the_owner(self) -> None:
        for path in (f"/api/referral/{APPROVED_ID}/share-kit",
                     f"/api/referral/{APPROVED_ID}/poster.png",
                     f"/api/referral/{APPROVED_ID}/earnings-card.png"):
            response = self.client.get(path)
            self.assertIn(response.status_code, (401, 403, 404),
                          f"{path} answered {response.status_code} to an anonymous caller")
            for field, value in IDENTITY_VALUES.items():
                self.assertNotIn(value, response.text, f"{path} leaked the member's {field}")

    def test_biodata_card_is_not_public(self) -> None:
        response = self.client.get(f"/cards/{APPROVED_ID}.png")
        self.assertEqual(response.status_code, 404)

    def test_profile_link_preview_is_generic(self) -> None:
        """The OG image renders name/community/education, so a stranger gets the site image."""
        original = main.preview.og_profile_png
        called = {"profile": False}

        def _spy(user, out_path=None):
            called["profile"] = True
            return original(user, out_path)

        main.preview.og_profile_png = _spy
        try:
            response = self.client.get(f"/api/og/profile/{APPROVED_ID}.png")
        finally:
            main.preview.og_profile_png = original
        self.assertFalse(called["profile"], "an anonymous request rendered the member's profile image")
        self.assertIn(response.status_code, (200, 404))

    def test_share_card_answers_a_missing_profile_with_the_generic_image(self) -> None:
        """A share card answers with an image, not a JSON 404.

        A stale WhatsApp link, a member who left and an id that never existed are
        all ordinary preview fetches. A JSON 404 body renders as a broken card in
        whatever client asked, so every one of these gets the generic site card -
        and none of them may carry a member's identity field.
        """
        for path in ("/api/og/profile/TSAP-NOSUCHPROFILE.png",
                     "/api/og/profile/TSAP-NOSUCHPROFILE",
                     f"/api/og/profile/{PENDING_ID}.png",
                     f"/api/og/profile/{PENDING_ID}"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, f"{path} answered {response.status_code}")
            self.assertTrue(response.headers.get("content-type", "").startswith("image/png"),
                            f"{path} answered {response.headers.get('content-type')}")
            self.assertGreater(len(response.content), 1000, f"{path} returned an empty image")
            for field, value in IDENTITY_VALUES.items():
                self.assertNotIn(value.encode(), response.content,
                                 f"{path} leaked the member's {field}")

    def test_share_card_rejects_only_a_malformed_id(self) -> None:
        """The one 4xx left is a caller error, not a missing profile."""
        response = self.client.get("/api/og/profile/%20%20.png")
        self.assertEqual(response.status_code, 400)

    def test_photo_visibility_setting_is_respected_without_publishing_the_file(self) -> None:
        approved = main._public_teaser(self.users[0])
        private = main._public_teaser(self.users[1])
        # A signed-out visitor never receives a photo URL; only whether one exists.
        self.assertEqual(approved["photo_url"], "")
        self.assertTrue(approved["has_photo"])
        self.assertEqual(private["photo_url"], "")
        self.assertFalse(private["has_photo"])

    def test_approved_teaser_fields_are_the_documented_set(self) -> None:
        row = main._public_teaser(self.users[0])
        self.assertEqual(set(row) - PUBLIC_KEYS, set())
        self.assertEqual(row["age"], 27)
        self.assertEqual(row["marital_status"], "Never married")
        self.assertTrue(row["teaser"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

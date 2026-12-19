"""Share card for a community page: the community's own name, and the site card when there is none.

A community page is the link families paste into a WhatsApp group. The card has to
name the community in its own script, and it must not invent a name for a slug this
server cannot label - an unknown community falls back to the site card rather than
printing an English guess over a Telugu page.

Run: python backend/test_og_caste_card.py
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("APP_ENV", "test")
os.environ["WA_TEST_FAST"] = "0"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("og-caste-card")

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def png_size(body: bytes) -> tuple[int, int]:
    assert body[:8] == b"\x89PNG\r\n\x1a\n", "response is not a PNG"
    return int.from_bytes(body[16:20], "big"), int.from_bytes(body[20:24], "big")


class CommunityShareCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(main.app, raise_server_exceptions=False)
        cls.client.__enter__()
        cls.site_card = cls.client.get("/api/og/site.png").content

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)

    def test_a_named_community_gets_its_own_card(self) -> None:
        for slug in ("reddy-bride", "kamma-groom", "brahmin-bride", "reddy-bride-hyderabad"):
            response = self.client.get("/api/og/caste/%s.png" % slug)
            self.assertEqual(response.status_code, 200, slug)
            self.assertTrue(response.headers.get("content-type", "").startswith("image/png"), slug)
            self.assertEqual(png_size(response.content), (1200, 630), slug)
            self.assertNotEqual(response.content, self.site_card,
                                "%s returned the site card instead of a community card" % slug)

    def test_two_communities_do_not_share_one_card(self) -> None:
        a = self.client.get("/api/og/caste/reddy-bride.png").content
        b = self.client.get("/api/og/caste/kamma-bride.png").content
        self.assertNotEqual(a, b, "two different communities rendered the same card")

    def test_the_two_sides_do_not_share_one_card(self) -> None:
        a = self.client.get("/api/og/caste/reddy-bride.png").content
        b = self.client.get("/api/og/caste/reddy-groom.png").content
        self.assertNotEqual(a, b, "bride and groom rendered the same card")

    def test_an_unknown_community_gets_the_site_card(self) -> None:
        for slug in ("zognosuchcommunity-bride", "north_indian-bride"):
            response = self.client.get("/api/og/caste/%s.png" % slug)
            self.assertEqual(response.status_code, 200, slug)
            self.assertTrue(response.headers.get("content-type", "").startswith("image/png"), slug)
            self.assertEqual(response.content, self.site_card,
                             "%s did not fall back to the site card" % slug)

    def test_a_slug_without_a_role_gets_the_site_card(self) -> None:
        response = self.client.get("/api/og/caste/reddy.png")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.site_card)

    def test_only_a_malformed_slug_is_a_caller_error(self) -> None:
        self.assertEqual(self.client.get("/api/og/caste/%20%20.png").status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Share card for a vendor listing: the vendor's own name, and the site card when there is none.

A vendor shares their own listing into the WhatsApp groups where bookings happen, so
the preview should name the business. Three things have to hold, and each is a case
below: an active listing gets its own card at a real 1200x630; a listing with no
usable photo still gets a card rather than a broken one; and an unknown, expired or
malformed request never turns into a 404 image or a JSON body where a crawler expects
a picture.

Run: python backend/test_og_vendor_card.py
"""
from __future__ import annotations

import io
import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("APP_ENV", "test")
os.environ["WA_TEST_FAST"] = "0"
from test_storage import isolate_test_stores  # noqa: E402

_store = isolate_test_stores("og-vendor-card")

import main  # noqa: E402
import vendors as V  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

PHOTO_NAME = "zogcard.png"


def vendor(vid: str, **overrides) -> dict:
    record = {
        "id": vid,
        "business_name": "Sri Lakshmi Catering",
        "category": "catering",
        "category_en": "Catering",
        "city": "Warangal",
        "district": "Warangal",
        "about": "Traditional Telugu wedding catering for 200 to 2000 guests.",
        "photo_url": "",
        "status": "active",
        "package": "STANDARD",
        "expires_at": (datetime.now() + timedelta(days=30)).isoformat(),
    }
    record.update(overrides)
    return record


def png_size(body: bytes) -> tuple[int, int]:
    """Read width and height out of the PNG header, not out of a tag."""
    assert body[:8] == b"\x89PNG\r\n\x1a\n", "response is not a PNG"
    width = int.from_bytes(body[16:20], "big")
    height = int.from_bytes(body[20:24], "big")
    return width, height


class VendorShareCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(main.app, raise_server_exceptions=False)
        cls.client.__enter__()
        cls.saved = list(V.VENDORS)
        V.VENDORS[:] = [
            vendor("zogvphoto", photo_url="/media/vendors/%s" % PHOTO_NAME),
            vendor("zogvplain"),
            vendor("zogvremote", photo_url="https://example.invalid/logo.png"),
            vendor("zogvdead", status="expired"),
        ]
        photo_dir = os.path.join(main.MEDIA_ROOT, "vendors")
        os.makedirs(photo_dir, exist_ok=True)
        Image.new("RGB", (800, 600), (10, 120, 80)).save(os.path.join(photo_dir, PHOTO_NAME))
        site = cls.client.get("/api/og/site.png")
        cls.site_card = site.content

    @classmethod
    def tearDownClass(cls) -> None:
        V.VENDORS[:] = cls.saved
        cls.client.__exit__(None, None, None)

    def test_an_active_listing_gets_its_own_card(self) -> None:
        response = self.client.get("/api/og/vendor/zogvphoto.png")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers.get("content-type", "").startswith("image/png"))
        self.assertEqual(png_size(response.content), (1200, 630))
        self.assertNotEqual(response.content, self.site_card,
                            "the vendor card is the site card, so the listing has no card of its own")

    def test_a_listing_without_a_photo_still_gets_a_card(self) -> None:
        for vid in ("zogvplain", "zogvremote"):
            response = self.client.get("/api/og/vendor/%s.png" % vid)
            self.assertEqual(response.status_code, 200, vid)
            self.assertEqual(png_size(response.content), (1200, 630), vid)
            self.assertNotEqual(response.content, self.site_card, vid)

    def test_an_unknown_or_expired_listing_gets_the_site_card(self) -> None:
        for vid in ("zognosuchvendor", "zogvdead"):
            response = self.client.get("/api/og/vendor/%s.png" % vid)
            self.assertEqual(response.status_code, 200, vid)
            self.assertTrue(response.headers.get("content-type", "").startswith("image/png"), vid)
            self.assertEqual(response.content, self.site_card, "%s did not fall back to the site card" % vid)

    def test_the_extensionless_alias_answers_the_same_way(self) -> None:
        response = self.client.get("/api/og/vendor/zogvplain")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(png_size(response.content), (1200, 630))

    def test_the_card_never_carries_a_phone_or_a_street_address(self) -> None:
        """City and district are on the listing; a phone number and a street are not.

        The card is fetched by anonymous crawlers, so a field that only exists for
        the member's own dashboard must not ride along. Two listings that differ only
        in phone, WhatsApp, street and pincode must render the same bytes.
        """
        quiet = vendor("zogvquiet", business_name="Zog Quiet Vendor")
        loud = vendor("zogvloud", business_name="Zog Quiet Vendor",
                      phone="9000011111", whatsapp="9000011112",
                      address="12-3-456 Zzstreet Sentinel", pincode="500001")
        V.VENDORS.append(quiet)
        V.VENDORS.append(loud)
        try:
            a = self.client.get("/api/og/vendor/zogvquiet.png")
            b = self.client.get("/api/og/vendor/zogvloud.png")
        finally:
            V.VENDORS[:] = [v for v in V.VENDORS if v.get("id") not in ("zogvquiet", "zogvloud")]
        self.assertEqual(a.status_code, 200)
        self.assertEqual(png_size(a.content), (1200, 630))
        self.assertEqual(a.content, b.content,
                         "the card changed when only the phone/street fields changed, so it is printing them")

    def test_the_card_source_reads_no_contact_or_address_field(self) -> None:
        source = Path(main.__file__).with_name("preview.py").read_text(encoding="utf-8")
        body = source.split("def og_vendor_png", 1)[1].split("def og_generic_png", 1)[0]
        for forbidden in ("phone", "whatsapp", "address", "street", "pincode", "email"):
            # A quoted field name is what a dict lookup looks like; the prose around it
            # is allowed to say the word.
            self.assertNotIn('"%s"' % forbidden, body.lower(),
                             "og_vendor_png reads a %s field" % forbidden)
            self.assertNotIn("'%s'" % forbidden, body.lower(),
                             "og_vendor_png reads a %s field" % forbidden)

    def test_only_a_malformed_id_is_a_caller_error(self) -> None:
        self.assertEqual(self.client.get("/api/og/vendor/%20%20.png").status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)

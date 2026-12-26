"""The consent screen's promise must be the payload it promises.

/api/me/{id}/public-preview-consent tells a member which fields the public window
will show them. That promise was a hand-written list of seven names, two of which
the payload has never carried ("review_badges", "whether_a_photo_exists") and
which omitted five the payload does carry. The window's row is _public_teaser, so
the promise is now derived from that function and there is nothing left to drift;
these tests hold the derivation to the row a stranger actually receives.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "public-preview-derived-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('public-preview-derived')

import main  # noqa: E402


def record(**extra):
    base = {"tsap_id": "MV-PREVIEW-1", "full_name": "Member", "gender": "Bride",
            "dob": "1998-11-04", "marital_status": "Never Married", "district": "Hyderabad",
            "state": "TS", "caste": "Kamma", "photo_status": "approved",
            "public_preview_consent": True}
    base.update(extra)
    return base


class ThePromiseIsThePayload(unittest.TestCase):
    def test_the_promised_fields_are_the_teaser_key_set(self):
        self.assertEqual(main.PUBLIC_PREVIEW_SHOWN, list(main._public_teaser({}).keys()))

    def test_the_window_row_carries_exactly_the_promised_fields(self):
        row = main._public_window_row(record())
        self.assertEqual(sorted(row.keys()), sorted(main.PUBLIC_PREVIEW_SHOWN))

    def test_nothing_the_screen_calls_hidden_appears_in_the_row(self):
        row = main._public_window_row(record())
        # PUBLIC_PREVIEW_HIDDEN names concepts rather than keys, so the check is on the
        # keys that would carry them: a name, a community, contact details, a photo path.
        for key in ("full_name", "caste", "sub_caste", "phone", "email", "photo_urls"):
            self.assertNotIn(key, row, f"{key} must not reach the public window")
        self.assertEqual(row.get("photo_url", ""), "",
                         "a signed-out visitor never receives a photo path")

    def test_the_promise_no_longer_names_fields_that_do_not_exist(self):
        row = main._public_window_row(record())
        for promised in main.PUBLIC_PREVIEW_SHOWN:
            self.assertIn(promised, row,
                          f"the screen promises {promised} and the payload does not carry it")


if __name__ == "__main__":
    unittest.main(verbosity=2)

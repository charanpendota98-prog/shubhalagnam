"""A registration the website form would refuse must be refused by the route too.

Until this, only gender, caste, phone and full name were enforced, so a client that is not
the registration form could create a member with no height or marital status - a record the
review queue can never approve. Twenty of the twenty-one live records carry no height.

Run directly with ``python tests/test_register_requires_height_and_marital_status.py`` or under pytest.
"""
from __future__ import annotations

import os
import sys
import unittest

os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "registration-required-test-secret")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("registration-required-fields")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)


def form(phone: str, **over) -> dict:
    """The fields the website form always sends. Overrides let a test drop one."""
    data = {
        "gender": "Bride", "full_name": "Required Fields Member", "dob": "1998-01-15",
        "password": "secure-pass-123", "religion": "Hindu", "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "phone": phone,
        "height": "5'5\"", "marital_status": "Pelli Kaledu",
        "photo_private": "true", "photo_consent_confirmed": "true", "consent_confirmed": "true",
    }
    data.update(over)
    return {k: v for k, v in data.items() if v is not None}


def post(phone: str, **over):
    return client.post("/api/register", data=form(phone, **over),
                       files={"photo_file": ("profile.png", TEST_PROFILE_PHOTO, "image/png")})


class RequiredFieldTests(unittest.TestCase):
    def test_a_registration_without_a_height_is_refused_and_names_the_field(self):
        r = post("9922001001", height=None)
        self.assertEqual(r.status_code, 400, r.text)
        detail = r.json()["detail"]
        self.assertEqual(detail["field"], "height")
        self.assertTrue(detail["message_en"].strip(), "the refusal must speak English")
        self.assertTrue(detail["message_telugu"].strip(), "the refusal must speak Telugu")
        self.assertNotIn("height", [u.get("phone") for u in main.DB_USERS])

    def test_a_registration_without_a_marital_status_is_refused_and_names_the_field(self):
        r = post("9922001002", marital_status=None)
        self.assertEqual(r.status_code, 400, r.text)
        detail = r.json()["detail"]
        self.assertEqual(detail["field"], "marital_status")
        self.assertTrue(detail["message_en"].strip())
        self.assertTrue(detail["message_telugu"].strip())

    def test_a_registration_with_both_fields_is_not_refused_for_either(self):
        # The refusal must be about the missing field, not about the route rejecting
        # everything: a complete form must get past both checks.
        r = post("9922001003")
        self.assertNotEqual(r.status_code, 400, r.text)
        if r.status_code == 400:
            self.assertNotIn(r.json()["detail"].get("field"), ("height", "marital_status"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

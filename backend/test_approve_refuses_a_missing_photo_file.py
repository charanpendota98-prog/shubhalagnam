#!/usr/bin/env python3
"""Approving a member whose approved photo file is gone answers 409, not 503.

A 503 tells a caller and a monitor that the service is unwell and the call may be retried.
A missing photo file is neither: it will not come back on its own, and a client that retries
forever is the one thing this must not invite. So that case answers 409 PHOTO_FILE_MISSING,
the same family as the route's other "this member's state will not allow approval" refusals,
and every other rebuild failure keeps the 503 that really does mean "try again".
"""

import os
import sys
import unittest
from unittest import mock

os.environ["SECRET_KEY"] = "dev-secret-key-approve-photo-file"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("approve-missing-photo-file")

from testutil_client import TestClient  # noqa: E402
import hardening  # noqa: E402
import main as M  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}

MISSING_FILE = "/photos/this-file-is-not-on-disk-4471.jpg"


def seed(tsap_id, photo_url=MISSING_FILE, **extra):
    """A member whose photo is approved on the record but whose file is not on disk."""
    user = {
        "tsap_id": tsap_id,
        "full_name": "Synthetic Missing Photo",
        "phone": "926000" + tsap_id[-4:],
        "gender": "Groom",
        "credits": 0,
        "is_approved": False,
        "status": "pending",
        "photo_status": "approved",
        "photo_url": photo_url,
    }
    user.update(extra)
    M.DB_USERS.append(user)
    return user


class ApproveMissingPhotoFile(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)

    def tearDown(self):
        M.DB_USERS[:] = self._users

    def test_a_missing_photo_file_is_a_conflict_not_an_outage(self):
        user = seed("TSAP-M-2026-4471")
        r = client.post("/api/admin/approve/TSAP-M-2026-4471", headers=ADMIN)
        self.assertEqual(r.status_code, 409, r.text)
        detail = r.json().get("detail")
        self.assertIsInstance(detail, dict, r.text)
        self.assertEqual(detail.get("reason"), "PHOTO_FILE_MISSING")
        self.assertTrue(str(detail.get("message_en") or "").strip())
        self.assertTrue(str(detail.get("message_te") or "").strip())
        # The refusal is complete: nothing was approved and the member is unchanged.
        self.assertFalse(user.get("is_approved"))
        self.assertEqual(user.get("status"), "pending")
        self.assertNotIn("card_error", user)

    def test_any_other_rebuild_failure_is_still_an_outage(self):
        user = seed("TSAP-M-2026-4472", photo_url="/photos/present.jpg")
        with mock.patch.object(M, "_regenerate_profile_card", lambda profile: False):
            r = client.post("/api/admin/approve/TSAP-M-2026-4472", headers=ADMIN)
        self.assertEqual(r.status_code, 503, r.text)
        self.assertIn("could not be regenerated safely", str(r.json().get("detail") or ""))
        self.assertFalse(user.get("is_approved"))
        self.assertEqual(user.get("status"), "pending")


if __name__ == "__main__":
    unittest.main(verbosity=2)

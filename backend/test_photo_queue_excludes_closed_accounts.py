#!/usr/bin/env python3
"""A closed account is out of photo review.

Measured on the base before this change: a member who had deleted their profile, and a
member the site team had banned, still appeared in GET /api/admin/photos/pending while
their photo was pending, and GET /api/admin/photos/{id}/content served that photo to any
staff session holding the revision. Reviewing a closed account changes nothing anyone can
see, and the content route is the half that matters: it keeps a closed member's face on a
staff screen after they asked to be gone.

Run with ``python test_photo_queue_excludes_closed_accounts.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-photo-closed"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["STAFF_KEY"] = "dev-staff-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("photo-review-closed-accounts")

import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app)
STAFF = {"X-Admin-Key": hardening.STAFF_KEY}


class PhotoReviewExcludesClosedAccounts(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.extend([
            self.member("MV-PHOTO-OPEN", "approved", pending=True),
            self.member("MV-PHOTO-DELETED", "deleted", pending=True),
            self.member("MV-PHOTO-MARRIED", "married_fixed", pending=True),
            self.member("MV-PHOTO-BANNED", "approved", pending=True, banned=True),
        ])
        M._reindex_users()
        for tsap_id in ("MV-PHOTO-OPEN", "MV-PHOTO-DELETED", "MV-PHOTO-MARRIED", "MV-PHOTO-BANNED"):
            self.write_photo(tsap_id)

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def member(self, tsap_id, status, pending=False, banned=False):
        record = {
            "tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id.split("-")[-1].title(),
            "phone": "91001077" + str(abs(hash(tsap_id)) % 100), "gender": "Bride", "age": 29,
            "status": status, "is_approved": status == "approved", "is_active": status == "approved",
            "credits": 3, "plan": "FREE", "district": "Hyderabad",
            "photo_status": "pending" if pending else "approved",
            "photo_url": "/photos/%s_approved.jpg" % tsap_id,
        }
        if banned:
            record["is_banned"] = True
        return record

    def write_photo(self, tsap_id):
        """A real file, so a 404 in these tests means the route refused and not that the
        media was missing."""
        path = os.path.join(M.PHOTO_MEDIA_DIR, "%s_approved.jpg" % tsap_id)
        os.makedirs(M.PHOTO_MEDIA_DIR, exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(b"\xff\xd8\xff\xd9")

    def record(self, tsap_id):
        return next(user for user in M.DB_USERS if user["tsap_id"] == tsap_id)

    def queue_ids(self):
        response = client.get("/api/admin/photos/pending", headers=STAFF)
        self.assertEqual(response.status_code, 200, response.text)
        return {row["tsap_id"] for row in response.json()["queue"]}

    def content(self, tsap_id):
        revision = M._photo_review_revision(self.record(tsap_id), "photo")
        return client.get("/api/admin/photos/%s/content?kind=photo&revision=%s" % (tsap_id, revision),
                          headers=STAFF)

    def test_a_closed_account_is_not_in_the_review_queue(self):
        ids = self.queue_ids()
        self.assertIn("MV-PHOTO-OPEN", ids)
        self.assertNotIn("MV-PHOTO-DELETED", ids)
        self.assertNotIn("MV-PHOTO-MARRIED", ids)
        self.assertNotIn("MV-PHOTO-BANNED", ids)

    def test_a_closed_accounts_pending_photo_is_not_served(self):
        self.assertEqual(self.content("MV-PHOTO-OPEN").status_code, 200)
        for tsap_id in ("MV-PHOTO-DELETED", "MV-PHOTO-MARRIED", "MV-PHOTO-BANNED"):
            response = self.content(tsap_id)
            self.assertEqual(response.status_code, 404, (tsap_id, response.status_code))
            self.assertNotIn(b"\xff\xd8", response.content)

    def test_a_held_account_is_still_reviewable(self):
        # A hold is a decision about visibility, not a closed account: the photo question
        # is still live and a reviewer may be the one who resolves it.
        record = self.record("MV-PHOTO-OPEN")
        record["status"] = "hidden"
        record["hidden_by"] = "staff"
        self.assertIn("MV-PHOTO-OPEN", self.queue_ids())
        self.assertEqual(self.content("MV-PHOTO-OPEN").status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""A deleted member cannot be approved back to life by the admin path.

The admin review queue and the control console queue are two surfaces over the same store,
and they disagreed about what belongs in "pending":

* the control queue filters on the record's status,
* the admin queue filtered on `not is_approved and not is_banned`, which is status-blind.

So a member who had deleted their account appeared in the admin queue as a row a moderator
could act on, and `POST /api/admin/approve/{id}` had no status guard at all: it set
`is_approved` and `status = "approved"` on whatever record it was handed. One click brought a
deleted member back, with their photographs, without the member asking.

The refusal has to leave the record untouched. A guard that raises after `is_approved` was set
is worse than no guard, so the tests re-read the record after the 409.

Restore is the same question pointed the other way, and it is checked here rather than changed:
it already refuses a record that is not closed and already requires the member's own token.

Run with ``python test_admin_approve_refuses_closed_records.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-admin-approve-closed"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
# THE FIXTURE MUST NOT DEPEND ON THE FACE DETECTOR, and until now it did.
#
# /api/register runs check_photo_face(), which starts a 5-second subprocess that imports
# OpenCV and scores the photo against a committed model. On a box where that cannot run -
# no OpenCV in the interpreter, the model unreadable, or a loaded machine missing the
# deadline - the route answers 503 FACE_CHECK_UNAVAILABLE. This file's own
# assertEqual(200) then dies before a member exists, and all ten tests fail on that one
# line: ten failures reading like ten product defects, from a photo check this file is not
# about. Measured on 2026-12-26 by moving the model file aside: 10 failed, every one
# "503 != 200 ... FACE_CHECK_UNAVAILABLE", and 10 passed with it back.
#
# The repo already has the switch for this, and it fails closed: sandbox_gates refuses the
# bypass unless it is asked for AND a sandbox marker is set, and refuses both whenever a
# production marker is present (APP_ENV/NODE_ENV/MANA_VIVAHA_ENV, or a SITE_URL pointing at
# the live host), and production_gates refuses to boot a production process carrying the
# pair. So this file declares itself a sandbox, as it already declares WA_ENABLED=false and
# PAYMENTS_LIVE=false, and the photo takes the same path a member's photo takes apart from
# the detector this file has no opinion about.
os.environ["MANA_VIVAHA_SANDBOX"] = "1"
os.environ["MANA_VIVAHA_SANDBOX_FACE_BYPASS"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("admin-approve-closed-records")

import hardening  # noqa: E402
import main as M  # noqa: E402
from testutil_client import TestClient  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


class AdminApproveRefusesClosedRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n = 0

    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users

    # -- helpers ---------------------------------------------------------
    def signup(self, status="pending", **extra):
        """A real registered member, with a photo on disk, then the status under test."""
        type(self).n += 1
        n = self.n
        payload = {
            "gender": "Bride", "height": "5ft3", "marital_status": "Pelli Kaledu",
            "caste": "Reddy", "district": "Nalgonda", "state": "TS",
            "full_name": "Synthetic Closed %s" % chr(64 + n),
            "phone": "900007%04d" % n, "job": "Teacher", "education": "BEd", "salary": "40k",
            "password": "SyntheticSignup123!", "dob": "1999-06-15", "religion": "Hindu",
            "consent_confirmed": "true", "photo_consent_confirmed": "true", "registrant": "self",
        }
        r = client.post("/api/register", data=payload,
                        files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
        if r.status_code == 429 and "REGISTER_QUOTA" in r.text:
            # This file registers 12 members and hardening.SUCCESS_QUOTAS["register"] allows
            # 12 successes per network per hour, so the fixture sits exactly on the boundary.
            # A thirteenth registration in the same process (a new test, a retry) turns this
            # file red with a 429 that reads like a broken fixture. Say which it is.
            self.fail("the fixture ran out of the registration quota %r: this file registers "
                      "12 members, so any extra registration in the same hour lands here and "
                      "not on the behaviour under test" % (hardening.SUCCESS_QUOTAS["register"],))
        self.assertEqual(r.status_code, 200, r.text)
        tsap_id = r.json()["tsap_id"]
        record = self.record(tsap_id)
        # The subject of this file is a member who still has their photographs. If
        # registration ever stops storing one, every approve assertion below still passes
        # while proving less than its docstring says, so pin the photo here.
        self.assertTrue(record.get("photo_url"), record.keys())
        self.assertTrue((record.get("photo_checks") or {}).get("bytes"),
                        "the registration stored no photo bytes")
        record["status"] = status
        record.update(extra)
        return tsap_id

    def record(self, tsap_id):
        return next(u for u in M.DB_USERS if u["tsap_id"] == tsap_id)

    def approve(self, tsap_id):
        return client.post("/api/admin/approve/%s" % tsap_id, headers=ADMIN)

    def queue_ids(self, status):
        r = client.get("/api/admin/profiles?status=%s&limit=100" % status, headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        rows = body.get("profiles") or body.get("items") or []
        return [str(row.get("tsap_id")) for row in rows]

    # -- the guard -------------------------------------------------------
    def test_a_deleted_member_cannot_be_approved_and_stays_deleted(self):
        tsap_id = self.signup(status="deleted")
        r = self.approve(tsap_id)
        self.assertEqual(r.status_code, 409, r.text)
        detail = r.json().get("detail")
        self.assertIsInstance(detail, dict, r.text)
        self.assertEqual(detail.get("reason"), "PROFILE_CLOSED")
        self.assertTrue(str(detail.get("message_en") or "").strip())
        after = self.record(tsap_id)
        self.assertEqual(after.get("status"), "deleted", "the refusal must not resurrect the member")
        self.assertFalse(after.get("is_approved"), "the refusal must not approve the member on the way out")

    def test_a_married_member_cannot_be_approved(self):
        tsap_id = self.signup(status="married_fixed")
        r = self.approve(tsap_id)
        self.assertEqual(r.status_code, 409, r.text)
        after = self.record(tsap_id)
        self.assertEqual(after.get("status"), "married_fixed")
        self.assertFalse(after.get("is_approved"))

    def test_a_banned_member_is_still_refused(self):
        tsap_id = self.signup(status="pending", is_banned=True)
        r = self.approve(tsap_id)
        self.assertIn(r.status_code, (403, 409), r.text)
        after = self.record(tsap_id)
        self.assertFalse(after.get("is_approved"))

    def test_a_pending_member_still_approves(self):
        tsap_id = self.signup(status="pending")
        r = self.approve(tsap_id)
        self.assertEqual(r.status_code, 200, r.text)
        after = self.record(tsap_id)
        self.assertEqual(after.get("status"), "approved")
        self.assertTrue(after.get("is_approved"))

    # -- the queue -------------------------------------------------------
    def test_the_admin_queue_does_not_offer_a_deleted_member_as_pending(self):
        pending_id = self.signup(status="pending")
        deleted_id = self.signup(status="deleted")
        pending_rows = self.queue_ids("pending")
        self.assertIn(pending_id, pending_rows)
        self.assertNotIn(deleted_id, pending_rows,
                         "a deleted member must not sit in the queue a moderator works from")
        # This used to assert the opposite: that a deleted record was still visible when every
        # status was asked for. That was visibility without a label, and "all" is a list staff
        # act on - the row carries approve and reject buttons - so a later decision made it an
        # exclusion. The record itself still exists, and it is still shown where it is labelled:
        # the control directory and the profiles export, both of which keep every row and say
        # which state it is in. See backend/tests/test_closed_members_in_admin_views.py.
        self.assertNotIn(deleted_id, self.queue_ids("all"),
                         "all mode excludes a closed record; a banned one stays, because a ban can be lifted")
        self.assertIsNotNone(self.record(deleted_id),
                             "excluding a record from a queue must not remove the record")

    def test_an_approved_record_with_no_status_key_reads_as_approved(self):
        # The live store's normal shape: 20 of the 21 records carried no status at all, and the
        # approved one was approved by the flag alone. A missing status must not read as
        # pending, or a moderator is shown a member who is already live as awaiting review.
        tsap_id = self.signup(status="pending")
        record = self.record(tsap_id)
        record.pop("status", None)
        record["is_approved"] = True
        self.assertIn(tsap_id, self.queue_ids("approved"),
                      "a record approved by the flag and carrying no status is approved")
        self.assertNotIn(tsap_id, self.queue_ids("pending"),
                         "it must not be offered to a moderator as awaiting review")

    def test_a_record_with_no_status_and_no_approval_reads_as_pending(self):
        tsap_id = self.signup(status="pending")
        record = self.record(tsap_id)
        record.pop("status", None)
        record["is_approved"] = False
        self.assertIn(tsap_id, self.queue_ids("pending"))
        self.assertNotIn(tsap_id, self.queue_ids("approved"))

    # -- restore, pinned rather than changed ------------------------------
    def test_restore_already_refuses_a_record_that_is_not_closed(self):
        tsap_id = self.signup(status="pending")
        token = hardening.sign_token(tsap_id)
        r = client.post("/api/profile/%s/restore" % tsap_id, json={}, headers={"X-Tsap-Token": token})
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(self.record(tsap_id).get("status"), "pending")

    def test_restore_refuses_another_members_record(self):
        mine = self.signup(status="pending")
        theirs = self.signup(status="deleted")
        r = client.post("/api/profile/%s/restore" % theirs, json={},
                        headers={"X-Tsap-Token": hardening.sign_token(mine)})
        self.assertEqual(r.status_code, 403, r.text)
        self.assertEqual(self.record(theirs).get("status"), "deleted",
                         "one member must never be able to re-publish another's profile")

    def test_restore_without_a_token_is_refused(self):
        tsap_id = self.signup(status="deleted")
        r = client.post("/api/profile/%s/restore" % tsap_id, json={})
        self.assertIn(r.status_code, (401, 403), r.text)
        self.assertEqual(self.record(tsap_id).get("status"), "deleted")


if __name__ == "__main__":
    unittest.main(verbosity=2)

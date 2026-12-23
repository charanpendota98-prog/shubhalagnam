#!/usr/bin/env python3
"""A file whose owner was erased is not served, whoever is asking.

Erasure unlinks the bytes, but an unlink can fail. Once the row is blanked it no longer
points at the file either, so the generic ``/photos/{filename}`` route had nothing left to
refuse on: a staff caller who knew the name was served a photograph of somebody who had
asked to be erased, and the voice route behaved the same way. What still names the owner
after the pointers are gone is the profile id every upload is prefixed with, the basenames a
failed unlink left queued on the row, and the ledger for an id whose row is gone.

Synthetic members, isolated stores, no external messaging.
Run with ``python test_erased_media_not_served.py``.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("erased-media-not-served")

from fastapi.testclient import TestClient  # noqa: E402
from hardening import ADMIN_KEY, sign_token  # noqa: E402
import main as M  # noqa: E402
import erasure as ERASURE  # noqa: E402

client = TestClient(M.app)
STAFF = {"X-Admin-Key": ADMIN_KEY}
AT = datetime.now(timezone.utc)


def member(tsap_id, name="Synthetic Erasure Subject", photo=True, status="approved"):
    record = {
        "tsap_id": tsap_id, "full_name": name, "phone": "91" + str(abs(hash(tsap_id)) % 10 ** 8).zfill(8),
        "status": status, "is_approved": status == "approved", "is_active": True,
        "created_at": (AT - timedelta(days=40)).isoformat(),
        "erasure_state": ERASURE.STATE_PENDING,
        "erasure_requested_at": (AT - timedelta(days=15)).isoformat(),
        "erasure_due_at": (AT - timedelta(minutes=1)).isoformat(),
        "photo_status": "approved" if photo else "none",
    }
    if photo:
        record["photo_url"] = "/photos/%s_photo.jpg" % tsap_id
        record["photo_urls"] = ["/photos/%s_photo.jpg" % tsap_id]
    return record


def write_media(name, directory=None):
    directory = directory or M.PHOTO_MEDIA_DIR
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name)
    with open(path, "wb") as handle:
        handle.write(b"synthetic bytes")
    return path


class ErasedMediaNotServed(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        self.files = []

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M._reindex_users()
        for path in self.files:
            try:
                os.remove(path)
            except OSError:
                pass
        M._persist_core_state()

    def add(self, record):
        M.DB_USERS.append(record)
        M._reindex_users()
        return record

    def photo_status(self, name, headers=None):
        return client.get("/photos/%s" % name, headers=headers or {}).status_code

    def test_a_file_whose_unlink_failed_is_refused_to_staff_and_everyone_else(self):
        tid = "MV-ERASE-MEDIA-A"
        self.add(member(tid))
        path = write_media("%s_photo.jpg" % tid)
        self.files.append(path)

        real_remove = os.remove

        def fail_unlink(target):
            if os.path.abspath(target) == os.path.abspath(path):
                raise PermissionError("synthetic lock")
            return real_remove(target)

        with patch.object(M.os, "remove", side_effect=fail_unlink):
            result = M._erase_account_now(tid, source="test")
        self.assertEqual(result.get("state"), "media_cleanup_pending", result)
        self.assertTrue(os.path.isfile(path), "the file survives, which is the case under test")

        # The row no longer points at the file: that is why the route needs its own answer.
        row = next(user for user in M.DB_USERS if user.get("tsap_id") == tid)
        self.assertNotIn("photo_url", row)
        self.assertEqual(self.photo_status(os.path.basename(path), STAFF), 404,
                         "staff must not be served a photograph of an erased member")
        self.assertEqual(self.photo_status(os.path.basename(path)), 404)
        self.assertEqual(self.photo_status(os.path.basename(path),
                                           {"Authorization": "Bearer " + sign_token("MV-SOMEONE-ELSE")}), 404)

        # Red without the guard: the same staff request was served before this change.
        with patch.object(M, "_refuse_erased_media", lambda *a, **k: None):
            self.assertEqual(self.photo_status(os.path.basename(path), STAFF), 200,
                             "this is the hole the guard closes")

    def test_a_live_members_photo_is_still_served(self):
        tid = "MV-ERASE-MEDIA-LIVE"
        self.add(member(tid))
        path = write_media("%s_photo.jpg" % tid)
        self.files.append(path)
        self.assertEqual(self.photo_status(os.path.basename(path), STAFF), 200)
        self.assertEqual(self.photo_status(os.path.basename(path),
                                           {"Authorization": "Bearer " + sign_token(tid)}), 200)

    def test_the_longest_matching_id_decides_so_a_live_member_is_not_refused(self):
        erased, live = "MV123", "MV1234"
        self.add(member(erased, status="deleted"))
        self.add(member(live))
        erased_row = next(user for user in M.DB_USERS if user["tsap_id"] == erased)
        erased_row["erasure_state"] = ERASURE.STATE_ERASED
        erased_row["status"] = "deleted"
        live_file = write_media("%s_photo.jpg" % live)
        erased_file = write_media("%s_photo.jpg" % erased)
        self.files.extend([live_file, erased_file])
        self.assertEqual(self.photo_status(os.path.basename(live_file), STAFF), 200,
                         "a live MV1234 must not be refused because an erased MV123 sits before it")
        self.assertEqual(self.photo_status(os.path.basename(erased_file), STAFF), 404)

    def test_media_no_member_owns_is_not_refused_by_this_guard(self):
        path = write_media("editorial-banner-2026.jpg")
        self.files.append(path)
        self.assertEqual(self.photo_status(os.path.basename(path), STAFF), 200)

    def test_a_voice_intro_whose_owner_was_erased_is_refused(self):
        tid = "MV-ERASE-VOICE-A"
        record = self.add(member(tid))
        record["voice_url"] = "/voice/%s_voice.webm" % tid
        record["voice_private"] = False
        path = write_media("%s_voice.webm" % tid, M.VOICE_MEDIA_DIR)
        self.files.append(path)
        self.assertEqual(client.get("/voice/%s" % os.path.basename(path), headers=STAFF).status_code, 200)
        M._erase_account_now(tid, source="test")
        # Recreate the file: this stands for a failed unlink on the voice directory.
        write_media("%s_voice.webm" % tid, M.VOICE_MEDIA_DIR)
        self.assertEqual(client.get("/voice/%s" % os.path.basename(path), headers=STAFF).status_code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)

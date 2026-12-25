"""A queued media name that can never be examined is outstanding, not complete.

The retry treats a missing file as done, which is right: an unlink that already happened
must not be repeated. A name that cannot name a file at all - empty, or carrying a NUL -
is a different thing, and dropping it as cleanup_complete with nothing removed makes a
corrupted queue empty itself in silence.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
from test_storage import isolate_test_stores
isolate_test_stores("media-name-that-cannot-be-examined")
import main as M

TID = "MV-MEDIA-BADNAME"


def member(tid, phone, name, **extra):
    row = {"tsap_id": tid, "full_name": name, "phone": phone, "gender": "Bride",
           "age": 29, "status": "approved", "is_approved": True, "is_active": True,
           "credits": 1, "plan": "FREE", "photo_status": "approved",
           "created_at": "2026-12-01T00:00:00"}
    row.update(extra)
    return row


class AMediaNameThatCannotBeExamined(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(TID, "9100107501", "Synthetic Bad Name",
                                 erasure_media_cleanup=["bad\x00name.jpg"]))
        M._reindex_users()

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def test_a_name_that_cannot_be_examined_is_not_reported_complete(self):
        results = M._retry_erasure_media_cleanup()
        row = M._find_user(TID) or {}
        state = (results[0] if results else {}).get("state")
        self.assertEqual(row.get("erasure_media_cleanup"), ["bad\x00name.jpg"],
                         "the queue dropped a name it could not examine: %s / %s" % (state, row.get("erasure_media_cleanup")))
        self.assertEqual(state, "cleanup_pending",
                         "the retry reported a queue with an unexaminable name as %r" % (state,))


if __name__ == "__main__":
    unittest.main(verbosity=2)

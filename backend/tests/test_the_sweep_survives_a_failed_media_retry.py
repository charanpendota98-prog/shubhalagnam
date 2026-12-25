"""One bad media queue entry must not take the sweep, and the erasures, with it.

The retry runs first in _erasure_cycle so queued unlinks are drained before anything is
erased. An exception from it used to leave the cycle before the due accounts were even
listed, so a member whose stated date had arrived was not erased and the hourly wrapper
swallowed the reason into a single print.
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
isolate_test_stores("sweep-survives-media-retry")
import erasure as ERASURE
import main as M

QUEUED, DUE = "MV-SWEEP-QUEUED", "MV-SWEEP-DUE"


def member(tid, phone, name, **extra):
    row = {"tsap_id": tid, "full_name": name, "phone": phone, "gender": "Bride",
           "age": 29, "status": "approved", "is_approved": True, "is_active": True,
           "credits": 1, "plan": "FREE", "photo_status": "approved",
           "created_at": "2026-12-01T00:00:00"}
    row.update(extra)
    return row


def _forget_ledger_lines():
    """Remove the erasure ledger lines this test wrote.

    The ledger is a FILE at <state root>/erasure/ledger.jsonl and it is shared by every module
    that runs in this process, so a module that leaves lines behind makes the next one's counts
    wrong: a test expecting one entry sees two, a test expecting none sees three. Each test
    removes its own rather than the harness pointing the ledger at a temp directory, because
    where the ledger lives is part of what some of these tests assert.
    """
    import erasure_ledger as _ledger
    for path in (_ledger.ledger_path(), _ledger.conflicts_path()):
        try:
            os.remove(path)
        except OSError:
            pass


class TheSweepSurvivesAFailedMediaRetry(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(QUEUED, "9100107301", "Synthetic Queued",
                                 erasure_media_cleanup=["photo.jpg"]))
        M.DB_USERS.append(member(DUE, "9100107302", "Synthetic Due", status="deleted",
                                 is_active=False, erasure_state="pending",
                                 erasure_due_at="2026-12-01T00:00:00",
                                 erasure_requested_at="2026-11-17T00:00:00"))
        M._reindex_users()

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def test_a_broken_media_retry_does_not_stop_the_erasures(self):
        original = ERASURE.media_files_for
        ERASURE.media_files_for = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("media dir unreadable"))
        try:
            cycle = M._erasure_cycle()
        finally:
            ERASURE.media_files_for = original
        row = M._find_user(DUE) or {}
        self.assertFalse(row.get("full_name"),
                         "the due account was not erased when the media retry failed: %r" % (row.get("full_name"),))
        self.assertTrue(cycle.get("media_retry_error"),
                        "the cycle did not report the media retry failure: %s" % cycle)
        self.assertEqual(cycle.get("due"), 1, cycle)


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""An erase whose ledger line could not be written must not report a permanence it lacks.

The line is the only thing that makes an erasure survive a restore, and the only thing that
could remember a failure to write it is the line itself. So the failure goes on the row with
the other outstanding work and the hourly retry writes it, instead of the erase reporting
erased while a later restore brings the member back for good.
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
isolate_test_stores("erasure-ledger-is-retried")
import erasure_ledger as LEDGER
import main as M

TID, OTHER = "MV-LEDGER-A", "MV-LEDGER-B"
NAME, PHONE = "Synthetic Ledgerless", "9100107701"


def member(tid, phone, name):
    return {"tsap_id": tid, "full_name": name, "phone": phone, "gender": "Bride",
            "age": 29, "status": "approved", "is_approved": True, "is_active": True,
            "credits": 1, "plan": "FREE", "photo_status": "approved",
            "created_at": "2026-12-01T00:00:00"}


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


class TheErasureLineIsRetried(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(TID, PHONE, NAME))
        M.DB_USERS.append(member(OTHER, "9100107702", "Synthetic Other"))
        M._reindex_users()
        M._persist_core_state()

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def _erase_with_a_dead_ledger(self):
        original = LEDGER.record
        LEDGER.record = lambda *a, **k: False
        try:
            return M._erase_account_now(TID, source="test")
        finally:
            LEDGER.record = original

    def test_a_ledger_write_that_fails_is_not_reported_as_erased(self):
        result = self._erase_with_a_dead_ledger()
        self.assertEqual(LEDGER.describe()["entries"], 0, "the fixture did not fail the ledger write")
        self.assertNotEqual(result.get("state"), "erased",
                            "an erase with no ledger line reported erased: %s" % (result.get("state"),))
        self.assertIn("erasure_ledger", M._find_user(TID).get("erasure_failed_stores") or [], result)

    def test_the_retry_writes_the_line_and_clears_the_list(self):
        self._erase_with_a_dead_ledger()
        M._retry_erasure_failed_stores()
        self.assertEqual(LEDGER.describe()["entries"], 1,
                         "the retry did not write the ledger line for an erased account")
        self.assertNotIn("erasure_ledger", M._find_user(TID).get("erasure_failed_stores") or [])


if __name__ == "__main__":
    unittest.main(verbosity=2)

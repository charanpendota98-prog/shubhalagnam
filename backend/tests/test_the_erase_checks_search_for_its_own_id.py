"""The erase must check search for its own id, because the save cannot promise it.

_persist_core_state rebuilds the search projection inside a bare except and still returns
the snapshot's result, so a member erased while the projection was failing stays findable
and the erase reports itself complete. This is the erase's check on its own id, not a fix
to the projection: every other mutation still reads saved and believes the derived stores
agree.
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
isolate_test_stores("erase-checks-search")
import enterprise_sql as ESQL
import identity_repo as IDR
import main as M

TID, OTHER = "MV-SEARCH-CHECK-A", "MV-SEARCH-CHECK-B"
NAME, PHONE = "Synthetic Searchable", "9100107401"


def in_search(tid):
    """Ask the projection itself, so the test does not depend on a helper the fix adds."""
    conn = IDR._connect()
    try:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM search_projection WHERE tsap_id = ?",
                           (tid,)).fetchone()
        return bool(row and int(row["cnt"]))
    finally:
        conn.close()


def member(tid, phone, name):
    return {"tsap_id": tid, "full_name": name, "phone": phone, "gender": "Bride",
            "age": 29, "status": "approved", "is_approved": True, "is_active": True,
            "credits": 1, "plan": "FREE", "photo_status": "approved",
            "photo_url": "/photos/%s.jpg" % tid, "created_at": "2026-12-01T00:00:00"}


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


class TheEraseChecksSearchForItsOwnId(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(TID, PHONE, NAME))
        M.DB_USERS.append(member(OTHER, "9100107402", "Synthetic Other"))
        M._reindex_users()
        M._persist_core_state()
        self.assertTrue(in_search(TID), "the fixture is not in the projection")

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def test_an_erased_member_left_in_search_is_named_as_failed(self):
        original = ESQL.rebuild_search_projection
        ESQL.rebuild_search_projection = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("projection store down"))
        try:
            result = M._erase_account_now(TID, source="test")
        finally:
            ESQL.rebuild_search_projection = original
        self.assertNotEqual(result.get("state"), "erased", result)
        self.assertIn("search_projection", M._find_user(TID).get("erasure_failed_stores") or [], result)
        self.assertTrue(in_search(TID), "the fixture left the projection without the rebuild")

    def test_the_retry_takes_the_member_out_of_search(self):
        original = ESQL.rebuild_search_projection
        ESQL.rebuild_search_projection = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("projection store down"))
        try:
            M._erase_account_now(TID, source="test")
        finally:
            ESQL.rebuild_search_projection = original
        M._retry_erasure_failed_stores()
        self.assertFalse(in_search(TID), "the retry left the erased member in search")
        self.assertNotIn("search_projection", M._find_user(TID).get("erasure_failed_stores") or [])


if __name__ == "__main__":
    unittest.main(verbosity=2)

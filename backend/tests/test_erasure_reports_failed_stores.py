"""An erase must not report done while a store step failed."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_storage import isolate_test_stores
isolate_test_stores("erasure-failed-stores")
import main as M
import enterprise_sql as ESQL

def member(tid, phone="9100106622"):
    return {"tsap_id": tid, "full_name": "Synthetic Erase", "phone": phone, "gender": "Bride",
            "age": 29, "status": "approved", "is_approved": True, "is_active": True,
            "credits": 1, "plan": "FREE", "photo_status": "approved",
            "photo_url": "/photos/%s.jpg" % tid}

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


class ErasureReportsFailedStores(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS); M.DB_USERS.clear()
        self.tid = "MV-ERASE-FAIL-1"
        M.DB_USERS.append(member(self.tid)); M._reindex_users()
    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users; M._reindex_users()

    def test_identity_failure_does_not_report_erased(self):
        orig = M.IDENTITY_REPO.erase_member_rows
        M.IDENTITY_REPO.erase_member_rows = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("identity store down"))
        try:
            r = M._erase_account_now(self.tid, source="test")
        finally:
            M.IDENTITY_REPO.erase_member_rows = orig
        self.assertNotEqual(r.get("state"), "erased", r)
        # The durable record is the row the retry reads, not a field of this return value.
        self.assertIn("identity_sql", M._find_user(self.tid).get("erasure_failed_stores") or [], r)

    def test_enterprise_failure_reports_partial(self):
        orig = ESQL.erase_member_artifacts
        ESQL.erase_member_artifacts = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("store down"))
        try:
            r = M._erase_account_now(self.tid, source="test")
        finally:
            ESQL.erase_member_artifacts = orig
        self.assertEqual(r.get("state"), "erased_partial", r)

    def test_the_retry_drains_without_the_member(self):
        self.assertTrue(hasattr(M, "_retry_erasure_failed_stores"), "no retry exists for failed stores")
        rec = M._find_user(self.tid)
        rec["erasure_failed_stores"] = ["identity_sql"]
        M._retry_erasure_failed_stores()
        self.assertNotIn("erasure_failed_stores", M._find_user(self.tid))

if __name__ == "__main__":
    unittest.main(verbosity=2)

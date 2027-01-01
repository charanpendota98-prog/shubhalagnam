"""How long has this been failing, and has anything been raised about it.

A retry with no count cannot be told from a residue: a filename that can never be unlinked
and a store that was down for a minute look the same in a list that says "pending". One
place records the attempts for both lists, and one alert says when an erasure has been
outstanding long enough to be somebody's problem.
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
isolate_test_stores("erasure-retry-counts")
from fastapi.testclient import TestClient
import enterprise_sql as ESQL
import erasure as ERASURE
import main as M
from hardening import ADMIN_KEY

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": ADMIN_KEY}
TID, MEDIA = "MV-COUNT-A", "MV-COUNT-B"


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


class TheRetryCountsAndEscalates(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(TID, "9100108101", "Synthetic Counted"))
        M.DB_USERS.append(member(MEDIA, "9100108102", "Synthetic Media",
                                 erasure_media_cleanup=["bad\x00name.jpg"]))
        M._reindex_users()
        M._persist_core_state()
        self._original = ESQL.erase_member_artifacts
        ESQL.erase_member_artifacts = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("store down"))

    def tearDown(self):
        _forget_ledger_lines()
        ESQL.erase_member_artifacts = self._original
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def _retry(self, times=1):
        for _ in range(times):
            M._retry_erasure_failed_stores()
            M._retry_erasure_media_cleanup()

    def test_1_an_outstanding_store_counts_its_attempts(self):
        M._erase_account_now(TID, source="test")
        self._retry(2)
        stats = (M._find_user(TID) or {}).get("erasure_retry_stats") or {}
        entry = stats.get("enterprise_sql") or {}
        self.assertEqual(entry.get("attempts"), 2, stats)
        self.assertTrue(entry.get("first_failed_at"), stats)
        self.assertIn("store down", str(entry.get("last_error") or ""), stats)

    def test_2_the_media_queue_counts_in_the_same_place(self):
        M._retry_erasure_media_cleanup()
        stats = (M._find_user(MEDIA) or {}).get("erasure_retry_stats") or {}
        self.assertIn("bad\x00name.jpg", stats,
                      "the media queue does not record its attempts in the same place: %s" % stats)
        self.assertGreaterEqual((stats.get("bad\x00name.jpg") or {}).get("attempts", 0), 1, stats)

    def test_3_it_escalates_once_the_threshold_is_passed(self):
        M._erase_account_now(TID, source="test")
        self._retry(3)
        row = M._find_user(TID) or {}
        self.assertTrue(row.get("erasure_escalated_at"),
                        "an erasure retried past the threshold raised nothing: %s" % row.get("erasure_retry_stats"))
        path = ERASURE.escalations_path()
        self.assertTrue(os.path.exists(path), "no escalation line was written")
        with open(path, encoding="utf-8") as fh:
            body = fh.read()
        self.assertIn(TID, body)
        self.assertIn("enterprise_sql", body)

    def test_4_the_queue_and_detail_say_how_long(self):
        M._erase_account_now(TID, source="test")
        self._retry(3)
        queue = client.get("/api/admin/erasures", headers=ADMIN).json()
        row = next(r for r in queue["erasures"] if r["tsap_id"] == TID)
        self.assertTrue(row.get("escalated"), row)
        detail = client.get("/api/admin/erasures/%s" % TID, headers=ADMIN).json()
        self.assertTrue(detail["attempts"]["known"], detail["attempts"])
        names = [e["name"] for e in detail["attempts"]["entries"]]
        self.assertIn("enterprise_sql", names, detail["attempts"])
        entry = next(e for e in detail["attempts"]["entries"] if e["name"] == "enterprise_sql")
        self.assertGreaterEqual(entry["attempts"], 3, entry)
        self.assertTrue(entry["first_failed_at"], entry)

    def test_5_a_name_that_stops_failing_drops_its_count(self):
        M._erase_account_now(TID, source="test")
        self._retry(1)
        ESQL.erase_member_artifacts = self._original
        M._retry_erasure_failed_stores()
        row = M._find_user(TID) or {}
        self.assertNotIn("enterprise_sql", row.get("erasure_retry_stats") or {},
                         "a store that recovered kept its failure count: %s" % row.get("erasure_retry_stats"))
        self.assertFalse(row.get("erasure_failed_stores"), row)


if __name__ == "__main__":
    unittest.main(verbosity=2)

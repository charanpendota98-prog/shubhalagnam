"""A short ledger must be distinguishable from a small one.

entries() skips a line it cannot parse, which is right: one bad byte must not make the whole
ledger unusable. But the id on that line has then stopped existing, the boot line prints a
smaller count as if it were a fact, and a later restore brings that member back with nothing
anywhere saying a line was lost. The count is the signal, and it goes wherever the count goes.
"""
import json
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
isolate_test_stores("ledger-says-when-a-line-was-lost")
from fastapi.testclient import TestClient
import backup39 as BACKUP
import erasure_ledger as LEDGER
import main as M
from hardening import ADMIN_KEY

client = TestClient(M.app, raise_server_exceptions=False)
TID, OTHER = "MV-LINE-A", "MV-LINE-B"


def member(tid, phone, name):
    return {"tsap_id": tid, "full_name": name, "phone": phone, "gender": "Bride",
            "age": 29, "status": "approved", "is_approved": True, "is_active": True,
            "credits": 1, "plan": "FREE", "photo_status": "approved",
            "created_at": "2026-12-01T00:00:00"}


def write_ledger(good_id):
    path = LEDGER.ledger_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"tsap_id": good_id, "erased_at": "2026-12-01T00:00:00", "source": "test"}) + "\n")
        fh.write('{"tsap_id": "MV-LINE-TRUNCATED", "erased_at": "2026-12-0\n')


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


class TheLedgerSaysWhenALineWasLost(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(TID, "9100107801", "Synthetic Ledger Line"))
        M.DB_USERS.append(member(OTHER, "9100107802", "Synthetic Other"))
        M._reindex_users()
        M._persist_core_state()
        write_ledger(TID)

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def test_describe_counts_a_line_it_could_not_read(self):
        described = LEDGER.describe()
        self.assertEqual(described.get("entries"), 1, described)
        self.assertEqual(described.get("unreadable"), 1,
                         "a dropped ledger line is not counted anywhere: %s" % json.dumps(described))

    def test_a_restore_says_how_many_lines_it_could_not_read(self):
        snapshot, _ = BACKUP.export_zip()
        write_ledger(TID)
        r = client.post("/api/admin/backup/import", content=snapshot, headers={"X-Admin-Key": ADMIN_KEY})
        self.assertEqual(r.status_code, 200, r.text[:200])
        replay = (r.json() or {}).get("erasure_replay") or {}
        self.assertEqual(replay.get("unreadable"), 1,
                         "the restore does not say a ledger line could not be read: %s" % json.dumps(replay))
        self.assertIn("absent_rows_ok", replay,
                      "the response still names a normal outcome as a skip: %s" % json.dumps(replay))
        self.assertNotIn("skipped_absent", replay, json.dumps(replay))


if __name__ == "__main__":
    unittest.main(verbosity=2)

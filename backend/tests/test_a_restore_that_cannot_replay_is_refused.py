"""A restore or a reload whose ledger replay did not work must not report success.

The ledger is the only thing that keeps an erased account erased when a pre-erasure
snapshot comes back. A response that says the restore succeeded while the replay
raised tells the operator the opposite of what happened, and the reload route
already refuses in that same condition.
"""
import io
import json
import os
import sys
import unittest
import zipfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
from test_storage import isolate_test_stores
isolate_test_stores("restore-that-cannot-replay")
from fastapi.testclient import TestClient
import backup39 as BACKUP
import erasure_ledger as LEDGER
import main as M
from hardening import ADMIN_KEY, sign_token

client = TestClient(M.app, raise_server_exceptions=False)
TID, OTHER = "MV-REPLAY-A", "MV-REPLAY-B"
NAME, PHONE = "Synthetic Replay", "9100107201"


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


class RestoreThatCannotReplay(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(TID, PHONE, NAME))
        M.DB_USERS.append(member(OTHER, "9100107202", "Synthetic Other"))
        M._reindex_users()
        M._persist_core_state()

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def test_1_a_reload_reports_the_entries_the_replay_failed(self):
        """A reload that replayed nothing because nothing worked must not read as zero work."""
        original = LEDGER.replay
        LEDGER.replay = lambda *a, **k: {"ledger_entries": 1, "replayed": [],
                                         "skipped_absent": [], "conflicts": [],
                                         "failed": [{"tsap_id": TID, "error": "store down"}]}
        try:
            r = client.post("/api/admin/store/reload", headers={"X-Admin-Key": ADMIN_KEY})
        finally:
            LEDGER.replay = original
        self.assertEqual(r.status_code, 200, r.text[:200])
        replay = (r.json() or {}).get("erasure_replay") or {}
        self.assertEqual(replay.get("failed"), 1,
                         "the reload does not say the replay failed for an entry: %s" % json.dumps(replay))

    def test_2_a_restore_whose_replay_raises_is_not_a_success(self):
        snapshot, _name = BACKUP.export_zip()
        tok = {"Authorization": "Bearer " + sign_token(TID)}
        deleted = client.post("/api/user/delete-account", headers=tok,
                              json={"tsap_id": TID, "intent": "delete", "reason": "privacy_other"})
        self.assertEqual(deleted.status_code, 200, deleted.text[:160])
        due = str((M._find_user(TID) or {}).get("erasure_due_at") or "")
        M._erasure_cycle(datetime.fromisoformat(due) + timedelta(minutes=1))
        self.assertEqual(LEDGER.describe()["entries"], 1, "the ledger did not record the erasure")

        original = LEDGER.replay
        LEDGER.replay = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("ledger unreadable"))
        try:
            r = client.post("/api/admin/backup/import", content=snapshot,
                            headers={"X-Admin-Key": ADMIN_KEY})
        finally:
            LEDGER.replay = original
        body = {}
        try:
            body = r.json()
        except Exception:
            pass
        self.assertNotEqual(r.status_code, 200,
                            "a restore whose ledger replay raised reported success: %s" % json.dumps(body)[:300])
        self.assertFalse(body.get("success") is True, body)
        self.assertEqual(r.status_code, 503, r.text[:200])


if __name__ == "__main__":
    unittest.main(verbosity=2)

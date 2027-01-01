"""The staff surface for erasures: did it complete, which steps failed, what is outstanding.

Slice 1 reads only what batch 4 already records - the row's two outstanding lists, the ledger
line for this id, and the ERASURE audit line for the erase - and it must not claim to know
anything else. In particular it must not imply it knows how long something has been failing.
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
isolate_test_stores("erasure-staff-surface")
from fastapi.testclient import TestClient
import enterprise_sql as ESQL
import erasure_ledger as LEDGER
import main as M
from hardening import ADMIN_KEY

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": ADMIN_KEY}

PENDING, PARTIAL, MISSING_LINE, OTHER = (
    "MV-SURF-PENDING", "MV-SURF-PARTIAL", "MV-SURF-NOLINE", "MV-SURF-OTHER")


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


class TheErasureSurface(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(OTHER, "9100108001", "Synthetic Live"))
        M._reindex_users()

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def _add(self, tid, phone, name, **extra):
        M.DB_USERS.append(member(tid, phone, name, **extra))
        M._reindex_users()
        M._persist_core_state()

    def _erase_with_a_broken_store(self, tid):
        original = ESQL.erase_member_artifacts
        ESQL.erase_member_artifacts = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("store down"))
        try:
            return M._erase_account_now(tid, source="test")
        finally:
            ESQL.erase_member_artifacts = original

    def test_1_the_queue_lists_what_is_pending_and_what_is_outstanding(self):
        self._add(PENDING, "9100108002", "Synthetic Pending",
                  status="deleted", is_active=False, erasure_state="pending",
                  erasure_due_at="2027-01-08T00:00:00", erasure_requested_at="2026-12-25T00:00:00")
        self._add(PARTIAL, "9100108003", "Synthetic Partial")
        self._erase_with_a_broken_store(PARTIAL)

        r = client.get("/api/admin/erasures", headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text[:200])
        body = r.json()
        rows = {row["tsap_id"]: row for row in body.get("erasures") or []}
        self.assertIn(PENDING, rows, body)
        self.assertIn(PARTIAL, rows, body)
        self.assertNotIn(OTHER, rows, "a live member with no erasure must not be in the queue")
        self.assertEqual(rows[PENDING]["state"], "pending", rows[PENDING])
        self.assertEqual(rows[PARTIAL]["state"], "erased_partial", rows[PARTIAL])
        self.assertEqual(rows[PARTIAL]["outstanding"]["total"], 1, rows[PARTIAL])
        self.assertEqual(rows[PARTIAL]["outstanding"]["stores"], ["enterprise_sql"], rows[PARTIAL])
        self.assertFalse(rows[PARTIAL]["complete"], rows[PARTIAL])
        self.assertTrue(rows[PENDING]["due_at"].startswith("2027-01-08"), rows[PENDING])

    def test_2_the_detail_names_the_store_that_failed_and_reads_the_audit_line(self):
        self._add(PARTIAL, "9100108004", "Synthetic Partial")
        self._erase_with_a_broken_store(PARTIAL)

        r = client.get("/api/admin/erasures/%s" % PARTIAL, headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text[:200])
        body = r.json()
        self.assertFalse(body["completion"]["complete"], body["completion"])
        self.assertEqual(body["outstanding"]["stores"], ["enterprise_sql"], body["outstanding"])
        self.assertTrue(body["ledger"]["line_present"], body["ledger"])
        last = body["last_erase"]
        self.assertTrue(last["found"], last)
        self.assertIn("store down", json.dumps(last.get("stores") or {}),
                      "the audit line's per-store detail is not surfaced: %s" % json.dumps(last)[:400])

    def test_3_the_detail_says_when_the_ledger_line_is_missing(self):
        self._add(MISSING_LINE, "9100108005", "Synthetic No Line")
        original = LEDGER.record
        LEDGER.record = lambda *a, **k: False
        try:
            M._erase_account_now(MISSING_LINE, source="test")
        finally:
            LEDGER.record = original

        body = client.get("/api/admin/erasures/%s" % MISSING_LINE, headers=ADMIN).json()
        self.assertFalse(body["ledger"]["line_present"], body["ledger"])
        self.assertFalse(body["completion"]["complete"],
                         "an erase with no ledger line is not permanent and must not read as complete")
        self.assertIn("erasure_ledger", body["outstanding"]["stores"], body["outstanding"])

    def test_4_the_detail_counts_a_ledger_line_it_cannot_read(self):
        self._add(MISSING_LINE, "9100108006", "Synthetic Corrupt Line")
        M._erase_account_now(MISSING_LINE, source="test")
        path = LEDGER.ledger_path()
        with open(path, "a", encoding="utf-8") as fh:
            fh.write('{"tsap_id": "%s", "erased_at": "2026-12\n' % MISSING_LINE)

        body = client.get("/api/admin/erasures/%s" % MISSING_LINE, headers=ADMIN).json()
        self.assertGreaterEqual(body["ledger"]["unreadable_lines"], 1, body["ledger"])

    def test_5_it_refuses_without_the_admin_key(self):
        self.assertEqual(client.get("/api/admin/erasures").status_code, 403)
        self.assertEqual(client.get("/api/admin/erasures/%s" % OTHER).status_code, 403)

    def test_6_it_says_how_long_something_has_been_failing(self):
        # Slice 1 answered this with attempts.known false and a reason. Slice 2 made it
        # knowable, so the same assertion now requires the count rather than the admission.
        self._add(PARTIAL, "9100108007", "Synthetic Partial")
        self._erase_with_a_broken_store(PARTIAL)

        body = client.get("/api/admin/erasures/%s" % PARTIAL, headers=ADMIN).json()
        self.assertTrue(body["attempts"]["known"], body["attempts"])
        names = [entry["name"] for entry in body["attempts"]["entries"]]
        self.assertIn("enterprise_sql", names, body["attempts"])
        entry = next(e for e in body["attempts"]["entries"] if e["name"] == "enterprise_sql")
        self.assertTrue(entry["first_failed_at"], entry)
        self.assertIn("store down", entry["last_error"], entry)


if __name__ == "__main__":
    unittest.main(verbosity=2)

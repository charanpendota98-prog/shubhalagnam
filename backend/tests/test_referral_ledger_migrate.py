"""Migration tests: R2-R5 shadow JSONL -> archive table (non-money)."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_ledger as RL  # noqa: E402
import referral_ledger_migrate as M  # noqa: E402


def tmpfile(suffix):
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    os.unlink(path)
    return path


class ShadowMigration(unittest.TestCase):
    def setUp(self):
        self.shadow = tmpfile(".json")
        self.ledger = tmpfile(".sqlite3")

    def tearDown(self):
        for p in (self.shadow, self.ledger, self.ledger + "-wal", self.ledger + "-shm"):
            try:
                os.remove(p)
            except OSError:
                pass

    def _write_shadow(self, rows):
        with open(self.shadow, "w") as fh:
            fh.write(json.dumps({"format": M.SHADOW_FORMAT}) + "\n")
            for r in rows:
                fh.write(json.dumps(r) + "\n")

    def test_missing_shadow_file_is_noop(self):
        r = M.migrate_shadow(shadow_path=self.shadow, ledger_path=self.ledger)
        self.assertFalse(r["found"])
        self.assertEqual(r["imported"], 0)

    def test_rows_archived_verbatim_and_idempotent(self):
        rows = [
            {"seq": 1, "key": "welcome:TSAP1", "member": "TSAP1", "kind": "welcome_credit",
             "amount": 50, "from": "external", "to": "locked", "at": "2026-11-01T00:00:00+00:00"},
            {"seq": 2, "key": "referral:TSAP1:1", "member": "TSAP1", "kind": "referral_pending",
             "amount": 50, "from": "external", "to": "pending", "at": "2026-11-02T00:00:00+00:00"},
        ]
        self._write_shadow(rows)
        r = M.migrate_shadow(shadow_path=self.shadow, ledger_path=self.ledger)
        self.assertEqual((r["imported"], r["skipped_existing"], r["malformed"]), (2, 0, 0))
        r2 = M.migrate_shadow(shadow_path=self.shadow, ledger_path=self.ledger)
        self.assertEqual((r2["imported"], r2["skipped_existing"]), (0, 2))
        conn = RL.connect(self.ledger)
        archived = conn.execute("SELECT * FROM archived_shadow_entries ORDER BY seq").fetchall()
        self.assertEqual(len(archived), 2)
        self.assertEqual(json.loads(archived[0]["raw"])["key"], "welcome:TSAP1")
        # archived rows are not money: no entries, no balance, no count
        self.assertEqual(conn.execute("SELECT COUNT(*) c FROM entries").fetchone()["c"], 0)
        self.assertEqual(RL.balance_paise(conn, "TSAP1")["lifetime_credited_paise"], 0)
        self.assertEqual(RL.count_qualifying(conn, "TSAP1"), 0)
        conn.close()

    def test_mid_file_corruption_recorded_and_import_continues(self):
        good1 = {"seq": 1, "key": "k1", "member": "TSAP1", "kind": "welcome_credit",
                 "amount": 50, "from": "external", "to": "locked",
                 "at": "2026-11-01T00:00:00+00:00"}
        good2 = {"seq": 3, "key": "k3", "member": "TSAP2", "kind": "referral_pending",
                 "amount": 50, "from": "external", "to": "pending",
                 "at": "2026-11-03T00:00:00+00:00"}
        with open(self.shadow, "w") as fh:
            fh.write(json.dumps({"format": M.SHADOW_FORMAT}) + "\n")
            fh.write(json.dumps(good1) + "\n")
            fh.write("{not valid json}\n")          # corruption mid-file
            fh.write(json.dumps(good2) + "\n")
        r = M.migrate_shadow(shadow_path=self.shadow, ledger_path=self.ledger)
        self.assertEqual((r["imported"], r["malformed"]), (2, 1))
        self.assertEqual(len(r["errors"]), 1)
        conn = RL.connect(self.ledger)
        keys = [row["key"] for row in
                conn.execute("SELECT key FROM archived_shadow_entries ORDER BY seq")]
        self.assertEqual(keys, ["k1", "k3"])
        conn.close()

    def test_crash_fragment_tolerated(self):
        with open(self.shadow, "w") as fh:
            fh.write(json.dumps({"format": M.SHADOW_FORMAT}) + "\n")
            fh.write(json.dumps({"seq": 1, "key": "k1", "member": "TSAP1",
                                 "kind": "welcome_credit", "amount": 50,
                                 "from": "external", "to": "locked",
                                 "at": "2026-11-01T00:00:00+00:00"}) + "\n")
            fh.write('{"seq": 2, "key": "k2", "mem')     # crash mid-append
        r = M.migrate_shadow(shadow_path=self.shadow, ledger_path=self.ledger)
        self.assertEqual((r["imported"], r["malformed"]), (1, 1))
        self.assertEqual(r["errors"], [])


if __name__ == "__main__":
    unittest.main()

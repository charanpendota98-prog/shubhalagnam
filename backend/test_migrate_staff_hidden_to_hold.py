#!/usr/bin/env python3
"""The one-time move of already-staff-hidden records: dry run first, backup, exact rule.

Members hidden by the site team before the shared hidden state existed still carry
``status="approved"`` and only a ``hidden_reason``. The read mask never applied to them and
their account page still said "visible". ``scripts/migrate-staff-hidden-to-hold.py`` moves
them, and this file holds it to the three rails it was asked for:

* it writes nothing without ``--apply``, and the dry run lists every record it would touch
  with the state it would become;
* it copies the store byte for byte before it writes, and refuses to continue if that copy
  does not parse or does not hold the same record count;
* the rule is exact - one of our two note prefixes, status exactly "approved", no
  ``hidden_from_status`` - and a record carrying one of our notes that does not fit is
  reported and left alone rather than guessed at.

Run with ``python test_migrate_staff_hidden_to_hold.py``.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "migrate-staff-hidden-to-hold.py"


def member(tsap_id, **extra):
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id, "status": "approved",
              "is_approved": True, "is_active": True}
    record.update(extra)
    return record


class MigrateStaffHiddenToHold(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.db = Path(self.dir.name) / "data_db.json"
        self.users = [
            member("MV-MIG-ADMIN", hidden_reason="admin: synthetic staff note"),
            member("MV-MIG-AUTO", hidden_reason="auto_flag: 2 reports from 2 distinct reporters (high: 2)"),
            member("MV-MIG-DELETED", status="deleted", is_active=False,
                   hidden_reason="admin: synthetic staff note"),
            member("MV-MIG-ALREADY", hidden_reason="admin: synthetic staff note",
                   hidden_from_status="approved"),
            member("MV-MIG-OTHER-NOTE", hidden_reason="moderation"),
            member("MV-MIG-PLAIN"),
        ]
        self.db.write_text(json.dumps({"storage_format": "mana-vivaha-core-db-v1",
                                       "users": self.users}), encoding="utf-8")
        self.original = self.db.read_bytes()

    def run_script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "--db", str(self.db), *args],
                              capture_output=True, text=True, cwd=str(REPO))

    def stored(self):
        return {user["tsap_id"]: user for user in
                json.loads(self.db.read_text(encoding="utf-8"))["users"]}

    def test_dry_run_writes_nothing_and_names_what_it_would_do(self):
        run = self.run_script()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.db.read_bytes(), self.original, "a dry run must not write")
        self.assertIn("DRY RUN", run.stdout)
        self.assertIn("MV-MIG-ADMIN", run.stdout)
        self.assertIn("MV-MIG-AUTO", run.stdout)
        # The two that carry our notes but do not fit the rule are reported, not moved.
        self.assertIn("reported and left alone (2)", run.stdout)
        self.assertIn("MV-MIG-DELETED", run.stdout)
        self.assertIn("MV-MIG-ALREADY", run.stdout)
        self.assertNotIn("MV-MIG-OTHER-NOTE", run.stdout)
        self.assertNotIn("MV-MIG-PLAIN", run.stdout)
        self.assertFalse(list(Path(self.dir.name).glob("*pre-hold-migration*")),
                         "a dry run must not take a backup, because it writes nothing")

    def test_json_dry_run_is_machine_readable(self):
        run = self.run_script("--json")
        self.assertEqual(run.returncode, 0, run.stderr)
        body = json.loads(run.stdout)
        self.assertTrue(body["dry_run"])
        ids = {row["tsap_id"] for row in body["candidates"]}
        self.assertEqual(ids, {"MV-MIG-ADMIN", "MV-MIG-AUTO"})
        self.assertEqual({row["tsap_id"] for row in body["reported"]},
                         {"MV-MIG-DELETED", "MV-MIG-ALREADY"})
        for row in body["candidates"]:
            self.assertEqual(row["becomes"]["status"], "hidden")
            self.assertEqual(row["becomes"]["hidden_from_status"], "approved")

    def test_apply_backs_up_first_then_moves_only_the_exact_matches(self):
        run = self.run_script("--apply")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("backup:", run.stdout)
        backups = list(Path(self.dir.name).glob("data_db.json.pre-hold-migration-*.json"))
        self.assertEqual(len(backups), 1, "exactly one backup, taken before the write")
        self.assertEqual(backups[0].read_bytes(), self.original, "the backup is the original bytes")
        self.assertEqual(hashlib.sha256(backups[0].read_bytes()).hexdigest(),
                         hashlib.sha256(self.original).hexdigest())

        stored = self.stored()
        for tsap_id, expected_by in (("MV-MIG-ADMIN", "staff"), ("MV-MIG-AUTO", "report_review")):
            record = stored[tsap_id]
            self.assertEqual(record["status"], "hidden")
            self.assertFalse(record["is_approved"])
            self.assertFalse(record["is_active"])
            self.assertEqual(record["hidden_by"], expected_by)
            self.assertEqual(record["hidden_from_status"], "approved")
            self.assertTrue(record["hidden_from_is_approved"])
            self.assertTrue(record["hidden_at"])

        # Reported and out-of-scope records are exactly as they were.
        for tsap_id in ("MV-MIG-DELETED", "MV-MIG-ALREADY", "MV-MIG-OTHER-NOTE", "MV-MIG-PLAIN"):
            before = next(user for user in self.users if user["tsap_id"] == tsap_id)
            self.assertEqual(stored[tsap_id], before, tsap_id)

    def test_a_second_run_finds_nothing_to_move(self):
        self.assertEqual(self.run_script("--apply").returncode, 0)
        again = self.run_script("--apply")
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertIn("Nothing to apply.", again.stdout)

    def test_a_missing_store_is_a_refusal_not_an_empty_success(self):
        run = subprocess.run([sys.executable, str(SCRIPT), "--db", str(Path(self.dir.name) / "nope.json")],
                             capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""The ledger line is written before the destructive work, and a clean failure withdraws it.

It used to be written last: after the unlinks, the six cross-store erasures, the audit line
and the member trail. A crash in the middle - the slow part of the routine - therefore left
the account erased on disk and absent from the ledger, and restoring a pre-erasure snapshot
brought the member back with nothing to replay. The intent is now durable before the row
changes, so a crash leaves it standing; a clean failure puts the member back and writes an
abort line, so the ledger stops claiming an erasure that never happened.

The related smaller gap is here too: a post-cleanup save that did not land left the phone in
the OTP and verified-phone tables until the next process start. It now gets one immediate
retry, and the hourly cycle asks again.

Synthetic members, isolated stores, no external messaging.
Run with ``python test_erasure_ledger_before_the_work.py``.
"""

from __future__ import annotations

import copy
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("erasure-ledger-before-the-work")

import db_store  # noqa: E402
import erasure as ERASURE  # noqa: E402
import erasure_ledger as LEDGER  # noqa: E402
import main as M  # noqa: E402

AT = datetime.now(timezone.utc)


class Crash(BaseException):
    """Stands in for the process dying: not an Exception, so no handler swallows it."""


def member(tsap_id, name="Synthetic Erasure Subject"):
    return {
        "tsap_id": tsap_id, "full_name": name, "phone": "91" + str(abs(hash(tsap_id)) % 10 ** 8).zfill(8),
        "status": "approved", "is_approved": True, "is_active": True,
        "created_at": (AT - timedelta(days=40)).isoformat(),
        "erasure_state": ERASURE.STATE_PENDING,
        "erasure_requested_at": (AT - timedelta(days=15)).isoformat(),
        "erasure_due_at": (AT - timedelta(minutes=1)).isoformat(),
        "photo_status": "none",
    }


class ErasureLedgerBeforeTheWork(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        self.before = None

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M._reindex_users()
        M._persist_core_state()

    def add(self, tid):
        M.DB_USERS.append(member(tid))
        M._reindex_users()
        self.before = copy.deepcopy(M.DB_USERS)

    def ledger_ids(self):
        return {row["tsap_id"] for row in LEDGER.entries()}

    def test_a_crash_after_the_row_is_blanked_still_leaves_a_ledger_line(self):
        tid = "MV-LEDGER-CRASH-A"
        self.add(tid)
        with patch.object(M.ESQL, "erase_member_artifacts", side_effect=Crash("synthetic crash")):
            with self.assertRaises(Crash):
                M._erase_account_now(tid, source="test")
        # The row is erased on disk...
        stored = {user["tsap_id"]: user for user in (db_store.load().get("users") or [])}
        self.assertEqual(stored[tid]["erasure_state"], ERASURE.STATE_ERASED)
        self.assertNotIn("full_name", stored[tid])
        # ...and the ledger already says so, which is the whole point.
        self.assertIn(tid, self.ledger_ids())

        # A restore of the pre-erasure snapshot brings the row back, and the replay puts the
        # erasure back rather than leaving a resurrected member.
        M.DB_USERS[:] = copy.deepcopy(self.before)
        M._reindex_users()
        self.assertEqual(M.DB_USERS[0]["full_name"], "Synthetic Erasure Subject")
        replay = LEDGER.replay(M.DB_USERS, M._erase_account_now, source="boot")
        self.assertIn(tid, [row["tsap_id"] for row in replay["replayed"]], replay)
        restored = next(user for user in M.DB_USERS if user["tsap_id"] == tid)
        self.assertEqual(restored["erasure_state"], ERASURE.STATE_ERASED)
        self.assertNotIn("full_name", restored)

    def test_a_clean_failure_before_the_row_changes_withdraws_the_intent(self):
        tid = "MV-LEDGER-ABORT-A"
        self.add(tid)
        with patch.object(M, "_persist_core_state", return_value=False):
            result = M._erase_account_now(tid, source="test")
        self.assertEqual(result.get("state"), "persist_failed", result)
        row = next(user for user in M.DB_USERS if user["tsap_id"] == tid)
        self.assertEqual(row["full_name"], "Synthetic Erasure Subject", "the member is put back")
        self.assertNotIn(tid, self.ledger_ids(),
                         "an erasure that did not happen must not stand in the ledger")
        # And the id can still be erased properly afterwards.
        self.assertEqual(M._erase_account_now(tid, source="test").get("state"), "erased")
        self.assertIn(tid, self.ledger_ids())

    def test_the_post_cleanup_save_gets_one_immediate_retry(self):
        tid = "MV-LEDGER-SAVE-A"
        self.add(tid)
        real = M._persist_core_state
        calls = {"n": 0}

        def fail_second():
            calls["n"] += 1
            if calls["n"] == 2:
                return False
            return real()

        with patch.object(M, "_persist_core_state", side_effect=fail_second):
            result = M._erase_account_now(tid, source="test")
        self.assertEqual(result.get("state"), "erased", result)
        self.assertTrue(result["stores"]["core_save_after_cleanup"]["saved"],
                        "the retry must land the snapshot that drops the phone from the login tables")
        self.assertFalse(M._ERASURE_CORE_SAVE_PENDING)

    def test_an_aborted_line_withdraws_the_claim_and_a_later_record_stands(self):
        tid = "MV-LEDGER-UNIT-A"
        self.assertTrue(LEDGER.record(tid, "2026-12-22T00:00:00", source="test"))
        self.assertIn(tid, self.ledger_ids())
        self.assertTrue(LEDGER.abort(tid, "synthetic abort"))
        self.assertNotIn(tid, self.ledger_ids())
        self.assertTrue(LEDGER.record(tid, "2026-12-22T01:00:00", source="test"))
        self.assertIn(tid, self.ledger_ids())
        # The file is append-only: the begin, the abort and the second begin are all on disk.
        with open(LEDGER.ledger_path(), encoding="utf-8") as handle:
            lines = [line for line in handle if line.strip()]
        self.assertGreaterEqual(len(lines), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)

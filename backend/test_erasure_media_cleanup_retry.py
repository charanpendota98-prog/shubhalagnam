"""A failed media unlink remains queued and is retried by the hourly erasure sweep."""
from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("erasure-media-cleanup-retry")

import main as M  # noqa: E402

TARGET = "TSAP-ERASURE-MEDIA-RETRY-0001"
SWEEP_AT = datetime(2026, 12, 22, 0, 1, tzinfo=timezone.utc)


class ErasureMediaCleanupRetry(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        self.name = f"{TARGET}_photo.jpg"
        os.makedirs(M.PHOTO_MEDIA_DIR, exist_ok=True)
        self.path = os.path.join(M.PHOTO_MEDIA_DIR, self.name)
        with open(self.path, "wb") as handle:
            handle.write(b"synthetic media bytes")
        M.DB_USERS.append({
            "tsap_id": TARGET, "full_name": "Synthetic Erasure Media", "phone": "9100000002",
            "status": "deleted", "is_approved": False, "is_active": False,
            "erasure_state": M.ERASURE.STATE_PENDING,
            "erasure_requested_at": (SWEEP_AT - timedelta(days=14, minutes=1)).isoformat(),
            "erasure_due_at": (SWEEP_AT - timedelta(minutes=1)).isoformat(),
            "photo_url": f"/photos/{self.name}", "photo_urls": [f"/photos/{self.name}"],
            "photo_status": "pending", "created_at": (SWEEP_AT - timedelta(days=30)).isoformat(),
        })
        M._reindex_users()

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M._reindex_users()
        M._persist_core_state()

    def test_failed_unlink_is_queued_and_removed_on_a_later_sweep(self):
        real_remove = os.remove
        failed_once = {"done": False}

        def fail_first_attempt(path):
            if os.path.abspath(path) == os.path.abspath(self.path) and not failed_once["done"]:
                failed_once["done"] = True
                raise PermissionError("synthetic transient lock")
            return real_remove(path)

        with patch.object(M.os, "remove", side_effect=fail_first_attempt):
            result = M._erase_account_now(TARGET, source="test")

        row = next(user for user in M.DB_USERS if user.get("tsap_id") == TARGET)
        self.assertEqual(result.get("state"), "media_cleanup_pending", result)
        self.assertEqual(row.get("erasure_media_cleanup"), [self.name])
        self.assertTrue(os.path.isfile(self.path), "the failure case must leave a file to retry")

        cycle = M._erasure_cycle(now=SWEEP_AT)
        retries = cycle.get("media_cleanup_retries") or []
        self.assertTrue(any(r.get("tsap_id") == TARGET and r.get("state") == "cleanup_complete"
                            for r in retries), cycle)
        self.assertFalse(os.path.exists(self.path), "the retry sweep must remove the file")
        self.assertNotIn("erasure_media_cleanup", row)

    def test_final_save_failure_keeps_durable_candidate_queue(self):
        real_persist = M._persist_core_state
        calls = {"count": 0}

        def fail_final_save():
            calls["count"] += 1
            if calls["count"] == 1:
                return real_persist()
            return False

        with patch.object(M, "_persist_core_state", side_effect=fail_final_save):
            result = M._erase_account_now(TARGET, source="test-save-failure")

        self.assertEqual(result.get("state"), "core_save_failed", result)
        self.assertFalse(os.path.exists(self.path))
        current = next(user for user in M.DB_USERS if user.get("tsap_id") == TARGET)
        self.assertEqual(current.get("erasure_media_cleanup"), [self.name])
        saved = M.DBSTORE.load()
        saved_user = next(user for user in saved["users"] if user.get("tsap_id") == TARGET)
        self.assertEqual(saved_user.get("erasure_media_cleanup"), [self.name])


if __name__ == "__main__":
    unittest.main(verbosity=2)

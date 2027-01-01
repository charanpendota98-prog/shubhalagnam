"""A ban must disappear from indexed member search in the same request."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "ban-search-index-test-secret")
os.environ["ADMIN_KEY"] = "dev-admin-key-ban-search-index"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("ban-search-index-refresh")

import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}
TARGET = "TSAP-SEARCH-BAN-0001"


class BanRefreshesMemberSearch(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append({
            "tsap_id": TARGET, "full_name": "Synthetic Search Ban", "gender": "Bride",
            "age": 28, "status": "approved", "is_approved": True, "approved": True,
            "is_active": True, "phone": "9100000001", "caste": "TestCaste",
            "district": "Hyderabad", "state": "TS", "created_at": "2026-01-01T00:00:00",
        })
        M._reindex_users()
        M.ESQL.rebuild_search_projection(M.DB_USERS, M.ECOSYSTEM3.parse_salary_bounds_inr)

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M._reindex_users()
        M._persist_core_state()

    def search_ids(self):
        response = client.get("/api/v2/search?gender=bride&age_min=18&age_max=70")
        self.assertEqual(response.status_code, 200, response.text)
        return {str(row.get("tsap_id")) for row in response.json().get("results", [])}

    def test_rebuild_omits_a_member_already_banned_in_the_store(self):
        M.DB_USERS[0]["status"] = "banned"
        M.DB_USERS[0]["is_approved"] = False
        saved = M.DBSTORE.snapshot(
            M.DB_USERS, M.DB_INTERESTS, M.DB_PAYMENTS, M.DB_OTPS, M.VERIFIED_PHONES,
            M.DB_VIEWS, M.DB_SAVES, M.DB_DIGEST, M.DB_REPORTS, M.DB_BLOCKS,
        )
        self.assertTrue(M.DBSTORE.save(saved, force=True))
        M.DB_USERS[:] = M.DBSTORE.load()["users"]  # same core-store read used after a restart
        M._reindex_users()
        count = M.ESQL.rebuild_search_projection(M.DB_USERS, M.ECOSYSTEM3.parse_salary_bounds_inr)
        self.assertEqual(count, 0)
        self.assertNotIn(TARGET, self.search_ids(), "projection rebuild must not restore an already-banned member")

    def test_ban_removes_member_from_search_before_any_other_write(self):
        self.assertIn(TARGET, self.search_ids(), "control: member must be searchable before ban")
        response = client.post(f"/api/admin/profiles/{TARGET}/ban", json={"reason": "synthetic test"}, headers=ADMIN)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(M.DB_USERS[0].get("status"), "banned")
        self.assertFalse(M.DB_USERS[0].get("is_approved"))
        self.assertNotIn(TARGET, self.search_ids(), "ban returned before indexed search removed the profile")


if __name__ == "__main__":
    unittest.main(verbosity=2)

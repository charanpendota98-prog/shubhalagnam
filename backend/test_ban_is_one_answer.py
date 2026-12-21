#!/usr/bin/env python3
"""A ban is one answer, whichever of the two fields says it.

A member could be marked banned two ways - the ``is_banned`` flag and the ``status`` string -
and the two did not agree. The staff queue and the approve route read only the flag, so a
record carrying ``status="banned"`` with an unset flag stayed in the pending queue and stayed
approvable. A ban that depends on which field happens to be set is not a ban.

Each field is set on its own here, and the staff actions have to refuse in both cases.

Run with ``python test_ban_is_one_answer.py``.
"""

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "ban-one-answer-test-secret")
os.environ["ADMIN_KEY"] = "dev-admin-key-ban-one-answer"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("ban-is-one-answer")

import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


def seed(tsap_id, **fields):
    user = {
        "tsap_id": tsap_id, "full_name": "Synthetic Ban Case", "phone": "926000" + tsap_id[-4:],
        "gender": "Bride", "credits": 0, "is_approved": False,
    }
    user.update(fields)
    M.DB_USERS.append(user)
    return user


def queue(status):
    r = client.get(f"/api/admin/profiles?status={status}&limit=100", headers=ADMIN)
    assert r.status_code == 200, r.text
    return [row["tsap_id"] for row in r.json().get("profiles", [])]


class BanIsOneAnswer(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users

    def test_status_alone_is_a_ban(self):
        user = seed("TSAP-B-2026-0001", status="banned")
        self.assertTrue(M.is_banned_member(user))
        r = client.post("/api/admin/approve/TSAP-B-2026-0001", headers=ADMIN)
        self.assertEqual(r.status_code, 403, r.text)
        self.assertFalse(user.get("is_approved"))
        # It belongs in the banned view, not the pending one, whichever field says so.
        self.assertNotIn("TSAP-B-2026-0001", queue("pending"))
        self.assertIn("TSAP-B-2026-0001", queue("banned"))

    def test_the_flag_alone_is_a_ban(self):
        user = seed("TSAP-B-2026-0002", is_banned=True, status="approved")
        self.assertTrue(M.is_banned_member(user))
        r = client.post("/api/admin/approve/TSAP-B-2026-0002", headers=ADMIN)
        self.assertEqual(r.status_code, 403, r.text)
        self.assertNotIn("TSAP-B-2026-0002", queue("approved"))
        self.assertIn("TSAP-B-2026-0002", queue("banned"))

    def test_a_plain_member_is_not_banned(self):
        seed("TSAP-B-2026-0003", status="pending")
        self.assertIn("TSAP-B-2026-0003", queue("pending"))
        self.assertNotIn("TSAP-B-2026-0003", queue("banned"))

    def test_unban_does_not_resurrect_a_member_who_was_closed_before_the_ban(self):
        user = seed("TSAP-B-2026-0005", status="banned", is_banned=True, is_approved=False,
                    status_before_ban="deleted")
        r = client.post("/api/admin/profiles/TSAP-B-2026-0005/unban", headers=ADMIN)
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(r.json()["detail"]["reason"], "MEMBER_CLOSED")
        self.assertIs(user.get("is_banned"), True, "a refused unban must not clear the ban")
        self.assertFalse(user.get("is_approved"))

    def test_unban_of_a_member_banned_while_pending_re_approves_rather_than_restoring_pending(self):
        # status_before_ban is a record, not a restore source: unban re-approves, so a member
        # banned while pending comes back approved rather than silently returning to a queue.
        user = seed("TSAP-B-2026-0006", status="banned", is_banned=True, is_approved=False,
                    status_before_ban="pending")
        r = client.post("/api/admin/profiles/TSAP-B-2026-0006/unban", headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(user.get("status"), "approved")
        self.assertIs(user.get("is_banned"), False)

    def test_ban_writes_the_status_and_does_not_invent_a_flag(self):
        user = seed("TSAP-B-2026-0004", status="approved", is_approved=True)
        r = client.post("/api/admin/profiles/TSAP-B-2026-0004/ban", json={"reason": "synthetic"}, headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(user.get("status"), "banned")
        self.assertEqual(user.get("status_before_ban"), "approved")
        # The status is the ban. A record that never carried the legacy flag must not grow one.
        self.assertNotIn("is_banned", user)
        r = client.post("/api/admin/profiles/TSAP-B-2026-0004/unban", headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(user.get("status"), "approved")
        self.assertNotIn("status_before_ban", user)
        self.assertNotIn("is_banned", user)

    def test_a_record_that_already_carries_the_legacy_flag_keeps_it_in_step(self):
        user = seed("TSAP-B-2026-0007", status="approved", is_approved=True, is_banned=False)
        client.post("/api/admin/profiles/TSAP-B-2026-0007/ban", json={"reason": "synthetic"}, headers=ADMIN)
        self.assertIs(user.get("is_banned"), True, "a reader that only knows the flag must not see a stale one")
        client.post("/api/admin/profiles/TSAP-B-2026-0007/unban", headers=ADMIN)
        self.assertIs(user.get("is_banned"), False)


if __name__ == "__main__":
    unittest.main(verbosity=2)

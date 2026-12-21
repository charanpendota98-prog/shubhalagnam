#!/usr/bin/env python3
"""The approve guards run in an order, and the order is the behaviour.

``admin_approve`` opens with three refusals: a banned profile (403), a gender the
member has not confirmed (409), and a photo that cannot be approved in the same act
(409). Each of those has its own test elsewhere, and every one of those tests would
still pass with the guards in any order - including an order that tells a banned
account about its photo.

The order is not cosmetic. A banned profile must not learn anything about its photo
state: an answer that says the photo was reviewed and found wanting tells a banned
account that a human looked at it recently. And a profile whose gender is unconfirmed
must not be told its photo is the problem, because which listing it belongs on depends
on gender, so the photo answer would be the wrong answer rather than a smaller one.

So this file asserts the SEQUENCE, not the guards: a member who is banned and whose
photo cannot be approved must get 403 and specifically not 409, and the refusal must
not mention the photo at all.

Run with ``python test_approve_guard_order.py``.
"""

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "approve-guard-order-test-secret")
os.environ["ADMIN_KEY"] = "dev-admin-key-approve-guard-order"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("approve-guard-order")

import hardening  # noqa: E402
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


def seed(tsap_id, **fields):
    """A pending member with a confirmed gender, so only the guard under test can refuse."""
    user = {
        "tsap_id": tsap_id, "full_name": "Synthetic Guard Order", "phone": "927000" + tsap_id[-4:],
        "gender": "Bride", "credits": 0, "is_approved": False, "status": "pending",
    }
    user.update(fields)
    M.DB_USERS.append(user)
    return user


class ApproveGuardOrder(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users

    def test_a_banned_member_with_an_unapprovable_photo_gets_the_ban_answer(self):
        # Both refusals apply. The ban must win, and it must win quietly.
        user = seed("TSAP-GO-2026-0001", is_banned=True, photo_status="pending", photo_url="")
        r = client.post("/api/admin/approve/TSAP-GO-2026-0001", headers=ADMIN)
        self.assertEqual(r.status_code, 403,
                         f"a banned profile must be refused as banned, not for its photo; got {r.status_code}: {r.text}")
        self.assertNotEqual(r.status_code, 409, "the photo or gender gate ran before the ban guard")
        self.assertNotIn("photo", r.text.lower(),
                         "the ban refusal must not tell a banned account anything about its photo state")
        self.assertFalse(user.get("is_approved"))

    def test_a_banned_member_with_a_gender_hold_also_gets_the_ban_answer(self):
        # Same shape one guard earlier: the ban precedes the gender confirmation too.
        user = seed("TSAP-GO-2026-0002", is_banned=True, gender_review_hold=True,
                    photo_status="pending", photo_url="")
        r = client.post("/api/admin/approve/TSAP-GO-2026-0002", headers=ADMIN)
        self.assertEqual(r.status_code, 403, f"got {r.status_code}: {r.text}")
        self.assertFalse(user.get("is_approved"))

    def test_the_photo_answer_still_exists_when_nobody_is_banned(self):
        # Without this, the two tests above would pass just as happily if the photo gate
        # had been deleted altogether rather than merely ordered after the ban.
        user = seed("TSAP-GO-2026-0003", photo_status="pending", photo_url="")
        r = client.post("/api/admin/approve/TSAP-GO-2026-0003", headers=ADMIN)
        self.assertEqual(r.status_code, 409,
                         f"an unapprovable photo must still be refused when the member is not banned; got {r.status_code}: {r.text}")
        self.assertFalse(user.get("is_approved"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

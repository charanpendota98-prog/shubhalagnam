#!/usr/bin/env python3
"""Approving a profile is a publication decision, not a money decision.

The approval path sits one click away from the two routes that do move money for a member
(`/api/admin/make_premium`, which gifts interest-request credits, and
`/api/admin/grant-plan`, which activates a paid pack and adds that pack's credits). Those two
are deliberate. Approval must not join them: a moderator clearing a pending profile is not
selling a plan, and a member who is approved has paid nothing and been promised nothing.

Nothing enforced that. This asserts it against the store rather than the response: credits,
credit history, plan, premium flag, verification badge and both ledgers are read before and
after the 200, and the approval is also asserted to have happened, so a route that silently
stopped approving could not pass by moving no money either.

The second half pins the other direction, which is easy to lose in a tidy-up: a credit gift is
a credit gift. `admin_make_premium` says so in its own docstring ("it cannot fabricate a paid
plan or verification") and the Telugu message it returns says so to the member. A gift must
leave the plan and the verification badge alone.

Run with ``python test_admin_approve_moves_no_money.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-approve-money"
os.environ["ADMIN_KEY"] = "dev-admin-key"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
os.environ["TSAP_AUTH_MODE"] = "enforce"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("admin-approve-moves-no-money")

import hardening  # noqa: E402
import main as M  # noqa: E402
import paypro as PP  # noqa: E402
from testutil_client import TestClient  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


def money_state(user):
    """Every field on a member that a plan, a credit or a verification would change."""
    return {
        "credits": int(user.get("credits", 0) or 0),
        "credit_history_len": len(user.get("credit_history") or []),
        "credit_history": list(user.get("credit_history") or []),
        "plan": str(user.get("plan", "FREE") or "FREE"),
        "plan_expiry": user.get("plan_expiry"),
        "is_premium": bool(user.get("is_premium")),
        "verified": bool(M.safety.verification_badge(user)),
        "payments": len(M.DB_PAYMENTS),
        "orders": len(PP.PAY_ORDERS),
    }


class AdminApproveMovesNoMoney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n = 0

    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        self._payments = list(M.DB_PAYMENTS)
        M.DB_PAYMENTS.clear()
        self._orders = list(PP.PAY_ORDERS)
        PP.PAY_ORDERS.clear()

    def tearDown(self):
        M.DB_USERS[:] = self._users
        M.DB_PAYMENTS[:] = self._payments
        PP.PAY_ORDERS[:] = self._orders

    # -- helpers ---------------------------------------------------------
    def signup(self, **extra):
        type(self).n += 1
        n = self.n
        payload = {
            "gender": "Bride", "height": "5ft3", "marital_status": "Pelli Kaledu",
            "caste": "Reddy", "district": "Nalgonda", "state": "TS",
            "full_name": "Synthetic Money %s" % chr(64 + n),
            "phone": "900006%04d" % n, "job": "Teacher", "education": "BEd", "salary": "40k",
            "password": "SyntheticSignup123!", "dob": "1999-06-15", "religion": "Hindu",
            "consent_confirmed": "true", "photo_consent_confirmed": "true", "registrant": "self",
        }
        r = client.post("/api/register", data=payload,
                        files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
        self.assertEqual(r.status_code, 200, r.text)
        tsap_id = r.json()["tsap_id"]
        record = self.record(tsap_id)
        record["status"] = "pending"
        record.update(extra)
        return tsap_id

    def record(self, tsap_id):
        return next(u for u in M.DB_USERS if u["tsap_id"] == tsap_id)

    # -- approval --------------------------------------------------------
    def test_approving_a_member_moves_no_money_and_does_approve(self):
        tsap_id = self.signup()
        before = money_state(self.record(tsap_id))
        r = client.post("/api/admin/approve/%s" % tsap_id, headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        after_user = self.record(tsap_id)
        after = money_state(after_user)

        # The approval happened: otherwise "moved no money" would be true of a route that
        # had stopped working.
        self.assertTrue(after_user.get("is_approved"), "the route must actually approve the member")
        self.assertEqual(after_user.get("status"), "approved")

        # And it cost the member nothing and promised them nothing.
        self.assertEqual(after["credits"], before["credits"],
                         "approval must not add interest-request credits")
        self.assertEqual(after["credit_history_len"], before["credit_history_len"],
                         "approval must not write a credit-history entry")
        self.assertEqual(after["credit_history"], before["credit_history"],
                         "approval must not rewrite the credit history it found")
        self.assertEqual(after["plan"], before["plan"], "approval must not activate a plan")
        self.assertEqual(after["plan_expiry"], before["plan_expiry"],
                         "approval must not extend a plan")
        self.assertEqual(after["is_premium"], before["is_premium"],
                         "approval must not mark the member premium")
        self.assertEqual(after["verified"], before["verified"],
                         "approval must not add a verification badge")
        self.assertEqual(after["payments"], before["payments"],
                         "approval must not write a payment row")
        self.assertEqual(after["orders"], before["orders"],
                         "approval must not create a payment order")

    def test_approval_response_does_not_advertise_a_plan(self):
        # The response goes to the console and is read as a statement about the member.
        tsap_id = self.signup()
        r = client.post("/api/admin/approve/%s" % tsap_id, headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertNotIn("plan", body, "approval is not a plan grant and must not report one")
        self.assertNotIn("credits_added", body)
        self.assertEqual(body.get("posted_to"), [])

    def test_a_refused_approval_moves_no_money_either(self):
        # A refusal that raised after touching credits would be worse than no refusal.
        tsap_id = self.signup(status="deleted")
        before = money_state(self.record(tsap_id))
        r = client.post("/api/admin/approve/%s" % tsap_id, headers=ADMIN)
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(money_state(self.record(tsap_id)), before)

    # -- the gift, pinned ------------------------------------------------
    def test_a_credit_gift_does_not_fabricate_a_plan_or_a_verification(self):
        tsap_id = self.signup()
        before = money_state(self.record(tsap_id))
        r = client.post("/api/admin/make_premium/%s?gift_credits=10" % tsap_id, headers=ADMIN)
        self.assertEqual(r.status_code, 200, r.text)
        after_user = self.record(tsap_id)
        after = money_state(after_user)
        self.assertEqual(after["credits"], before["credits"] + 10, "the gift must land")
        self.assertEqual(after["credit_history_len"], before["credit_history_len"] + 1)
        self.assertEqual(after["plan"], before["plan"], "a gift is not a plan")
        self.assertEqual(after["is_premium"], before["is_premium"], "a gift is not a plan")
        self.assertEqual(after["verified"], before["verified"],
                         "a gift is not an identity verification")
        self.assertEqual(after["payments"], before["payments"], "a gift takes no money")
        self.assertEqual(after["orders"], before["orders"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Step 9: cluster bans + admin adjust + review queue + kill switch."""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_ledger as RL
import referral_admin as RAdmin
import referral_attribute as RA
import referral_bind as RB
import referral_milestones as RM

NOW = datetime(2026, 12, 3, 9, 0, 0, tzinfo=timezone.utc)


def fresh_conn():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.unlink(path)
    return RL.connect(path), path


def mint(conn, payment_id, referrer="TSAP-REF", referred="TSAP-M-1",
         settled="2026-12-01T00:00:00+00:00", now=None):
    return RM.mint_with_milestones(
        conn, provider="razorpay", payment_id=payment_id, referrer=referrer,
        referred=referred, settled_at=settled, now=now or NOW)


class TestClusterBans(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_ban_create_idempotent_and_lift(self):
        r = RAdmin.ban_cluster(self.conn, kind="phone", value="+91 98765 43210",
                               reason="farm", admin="owner1", now=NOW)
        self.assertTrue(r["created"])
        self.assertEqual(r["ban"]["value"], "9876543210")
        dup = RAdmin.ban_cluster(self.conn, kind="phone", value="9876543210",
                                 reason="farm", admin="owner1", now=NOW)
        self.assertFalse(dup["created"])
        self.assertEqual(dup["reason"], "already_banned")
        lift = RAdmin.lift_ban(self.conn, ban_id=r["ban"]["ban_id"],
                               admin="owner1", reason="appeal accepted", now=NOW)
        self.assertTrue(lift["lifted"])
        again = RAdmin.lift_ban(self.conn, ban_id=r["ban"]["ban_id"],
                                admin="owner1", reason="appeal accepted", now=NOW)
        self.assertFalse(again["lifted"])
        self.assertEqual(RAdmin.list_bans(self.conn, active_only=True), [])
        self.assertEqual(len(RAdmin.list_bans(self.conn)), 1)

    def test_ban_validation(self):
        with self.assertRaises(RL.LedgerError):
            RAdmin.ban_cluster(self.conn, kind="email", value="x@y.z",
                               reason="r", admin="a", now=NOW)
        with self.assertRaises(RL.LedgerError):
            RAdmin.ban_cluster(self.conn, kind="phone", value="123",
                               reason="r", admin="a", now=NOW)
        with self.assertRaises(RL.LedgerError):
            RAdmin.lift_ban(self.conn, ban_id="ban_nope", admin="a",
                            reason="r", now=NOW)

    def test_ban_matches_normalization_and_prefix(self):
        RAdmin.ban_cluster(self.conn, kind="payout_destination",
                           value="user@okhdfc", reason="r", admin="a", now=NOW)
        RAdmin.ban_cluster(self.conn, kind="device_hash", value="DEV-ABC",
                           reason="r", admin="a", now=NOW)
        # bare destination ban matches prefixed payer instrument
        self.assertTrue(RAdmin.ban_matches(self.conn, instruments=["upi:user@okhdfc"]))
        # device hash case-folded
        self.assertTrue(RAdmin.ban_matches(self.conn, devices=["dev-abc"]))
        # unrelated identifiers: no match
        self.assertEqual(RAdmin.ban_matches(self.conn, phones=["9999999999"]), [])
        # lifted ban no longer matches
        ban = RAdmin.list_bans(self.conn, active_only=True)[0]
        # find the device ban and lift it
        for b in RAdmin.list_bans(self.conn, active_only=True):
            if b["kind"] == "device_hash":
                RAdmin.lift_ban(self.conn, ban_id=b["ban_id"], admin="a",
                                reason="r", now=NOW)
        self.assertEqual(RAdmin.ban_matches(self.conn, devices=["dev-abc"]), [])

    def test_gate_blocks_banned_cluster(self):
        # Referrer phone banned -> mint blocked at the attribute gate.
        RAdmin.ban_cluster(self.conn, kind="phone", value="9123456780",
                           reason="farm", admin="owner1", now=NOW)
        store = RB.LiveStore(
            users=[{"tsap_id": "TSAP-M-1", "phone": "9000000001",
                    "phone_verified": True, "dob": "1990-01-01",
                    "referred_by": "RCODE", "status": "active"},
                   {"tsap_id": "TSAP-REF", "phone": "9123456780",
                    "referral_code": "RCODE", "status": "active"}],
            orders=[{"tsap_id": "TSAP-M-1", "ref": "S_99", "purpose": "credits",
                     "final_amount": 99, "status": "paid", "payment_id": "pay_1"}],
            payouts=[], ledger_path=self.path)
        fn = RA.make_attribute_fn(store, now=NOW)
        attr, reason = RA.evaluate(
            {"payment_id": "pay_1", "payload": {}}, store, now=NOW)
        self.assertIsNone(attr)
        self.assertEqual(reason, "banned_cluster")

    def test_gate_blocks_banned_payer_instrument(self):
        RAdmin.ban_cluster(self.conn, kind="payer_instrument",
                           value="upi:payer@okhdfc", reason="launder",
                           admin="owner1", now=NOW)
        payload = {"payload": {"payment": {"entity": {
            "id": "pay_2", "method": "upi", "vpa": "payer@okhdfc",
            "captured_at": int(NOW.timestamp())}}}}
        store = RB.LiveStore(
            users=[{"tsap_id": "TSAP-M-1", "phone": "9000000001",
                    "phone_verified": True, "dob": "1990-01-01",
                    "referred_by": "RCODE", "status": "active"},
                   {"tsap_id": "TSAP-REF", "phone": "9000000002",
                    "referral_code": "RCODE", "status": "active"}],
            orders=[{"tsap_id": "TSAP-M-1", "ref": "S_99", "purpose": "credits",
                     "final_amount": 99, "status": "paid", "payment_id": "pay_2"}],
            payouts=[], ledger_path=self.path)
        attr, reason = RA.evaluate(
            {"payment_id": "pay_2", "payload": payload}, store, now=NOW)
        self.assertIsNone(attr)
        self.assertEqual(reason, "banned_cluster")


class TestAdminAdjust(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_adjust_credit_debit_idempotent(self):
        mint(self.conn, "pay_1")
        r = RAdmin.post_admin_adjust(
            self.conn, member="TSAP-REF", amount_paise=500,
            reason="goodwill", admin="fin1", adjust_id="adj_t1", now=NOW)
        self.assertTrue(r["created"])
        dup = RAdmin.post_admin_adjust(
            self.conn, member="TSAP-REF", amount_paise=500,
            reason="goodwill", admin="fin1", adjust_id="adj_t1", now=NOW)
        self.assertFalse(dup["created"])
        self.assertEqual(dup["reason"], "duplicate")
        bal = RL.balance_paise(self.conn, "TSAP-REF", now=NOW)
        self.assertEqual(bal["available_paise"], 500)   # adjust lands in available
        self.assertEqual(bal["pending_paise"], 5000)    # commission still pending
        # Negative adjust eats available and can drive it negative.
        r2 = RAdmin.post_admin_adjust(
            self.conn, member="TSAP-REF", amount_paise=-700,
            reason="clawback correction", admin="fin1", adjust_id="adj_t2", now=NOW)
        self.assertTrue(r2["created"])
        bal = RL.balance_paise(self.conn, "TSAP-REF", now=NOW)
        self.assertEqual(bal["available_paise"], -200)
        # Negative wallet blocks new credits (engine blocked_recovery).
        res = mint(self.conn, "pay_2", referred="TSAP-M-2")
        self.assertFalse(res["created"])
        self.assertEqual(res["reason"], "blocked_recovery")

    def test_adjust_rejects_zero_and_blank(self):
        with self.assertRaises(RL.LedgerError):
            RAdmin.post_admin_adjust(self.conn, member="TSAP-REF", amount_paise=0,
                                     reason="r", admin="a", now=NOW)
        with self.assertRaises(RL.LedgerError):
            RAdmin.post_admin_adjust(self.conn, member="TSAP-REF", amount_paise=5,
                                     reason=" ", admin="a", now=NOW)


class TestReviewQueueAndFlags(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_queue_lists_flagged_member_and_clear(self):
        mint(self.conn, "pay_1")
        RM.set_flag(self.conn, "TSAP-REF", RM.FLAG_FREEZE_REFUND_RATE,
                    note="2/10 refunds", now=NOW)
        RM.set_flag(self.conn, "TSAP-REF", RM.FLAG_REVIEW_EARLY_COHORT,
                    note="early cohort", now=NOW)
        q = RAdmin.review_queue(self.conn, now=NOW)
        self.assertEqual(q["count"], 1)
        entry = q["flagged"][0]
        self.assertEqual(entry["member"], "TSAP-REF")
        self.assertEqual(len(entry["flags"]), 2)
        self.assertEqual(entry["balance"]["pending_paise"], 5000)
        res = RAdmin.admin_clear_flag(
            self.conn, member="TSAP-REF", flag=RM.FLAG_FREEZE_REFUND_RATE,
            admin="owner1", reason="reviewed", now=NOW)
        self.assertTrue(res["cleared"])
        q = RAdmin.review_queue(self.conn, now=NOW)
        self.assertEqual(len(q["flagged"][0]["flags"]), 1)
        # Clearing an inactive flag reports cleared=False, no error.
        res = RAdmin.admin_clear_flag(
            self.conn, member="TSAP-REF", flag=RM.FLAG_FREEZE_REFUND_RATE,
            admin="owner1", reason="again", now=NOW)
        self.assertFalse(res["cleared"])
        with self.assertRaises(RL.LedgerError):
            RAdmin.admin_clear_flag(self.conn, member="TSAP-REF", flag="nope",
                                    admin="a", reason="r", now=NOW)


class TestKillSwitch(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_kill_pause_resume(self):
        self.assertFalse(RAdmin.rewards_killed(self.conn))
        r = RAdmin.set_rewards_kill(self.conn, killed=True, admin="owner1", now=NOW)
        self.assertTrue(r["killed"])
        self.assertTrue(RAdmin.rewards_killed(self.conn))
        r = RAdmin.set_rewards_kill(self.conn, killed=False, admin="owner1", now=NOW)
        self.assertFalse(r["killed"])
        self.assertFalse(RAdmin.rewards_killed(self.conn))

    def test_wire_webhook_killed(self):
        import referral_webhook as RW
        import json as _json
        os.environ["MANA_VIVAHA_REFERRAL_REWARDS_ENABLED"] = "1"
        os.environ["RAZORPAY_WEBHOOK_SECRET"] = "whsec"
        try:
            RAdmin.set_rewards_kill(self.conn, killed=True, admin="owner1", now=NOW)
            payload = _json.dumps({
                "event": "payment.captured",
                "payload": {"payment": {"entity": {
                    "id": "pay_k1", "method": "upi", "vpa": "x@okhdfc",
                    "amount": 9900, "captured_at": int(NOW.timestamp()),
                    "order_id": "order_k1"}}}})
            import hmac, hashlib
            sig = hmac.new(b"whsec", payload.encode(), hashlib.sha256).hexdigest()
            users = [{"tsap_id": "TSAP-M-K", "phone": "9000000007",
                      "phone_verified": True, "dob": "1990-01-01",
                      "referred_by": "RCODEK", "status": "active"},
                     {"tsap_id": "TSAP-REFK", "phone": "9000000006",
                      "referral_code": "RCODEK", "status": "active"}]
            orders = [{"tsap_id": "TSAP-M-K", "ref": "S_99", "purpose": "credits",
                       "final_amount": 99, "status": "paid", "payment_id": "pay_k1"}]
            res = RB.wire_webhook(payload.encode(), sig, "evt_k1", users=users,
                                  orders=orders, payouts=[], ledger_path=self.path,
                                  now=NOW)
            self.assertTrue(res["ok"])
            self.assertEqual(res["drained"], "killed_admin")
            self.assertIsNone(res["consumed"])
            self.assertEqual(RL.balance_paise(self.conn, "TSAP-REFK", now=NOW)["pending_paise"], 0)
            # Unkill + redeliver (same event id is already consumed? no: the
            # cursor never moved while killed) -> mints.
            RAdmin.set_rewards_kill(self.conn, killed=False, admin="owner1", now=NOW)
            res2 = RB.wire_webhook(payload.encode(), sig, "evt_k1", users=users,
                                   orders=orders, payouts=[], ledger_path=self.path,
                                   now=NOW)
            self.assertTrue(res2["ok"])
        finally:
            os.environ.pop("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", None)
            os.environ.pop("RAZORPAY_WEBHOOK_SECRET", None)


class TestBudgetStatus(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_budget_and_pending_summary(self):
        mint(self.conn, "pay_1")
        st = RAdmin.budget_status(self.conn, now=NOW)
        self.assertEqual(st["month_used_paise"], 5000)
        self.assertEqual(st["day_used_paise"], 5000)
        self.assertEqual(st["month_cap_paise"], 5_000_000)
        self.assertEqual(st["day_cap_paise"], 500_000)
        ps = RAdmin.pending_summary(self.conn, now=NOW)
        self.assertEqual(ps["pending_count"], 1)
        self.assertEqual(ps["pending_paise"], 5000)


if __name__ == "__main__":
    unittest.main()


class TestAmountConfig(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_set_config_validation(self):
        # Unknown key, zero, negative, bool: rejected.
        for bad_key in ("commission", "achievement:7", "achievement:abc"):
            with self.assertRaises(RL.LedgerError):
                RAdmin.set_config(self.conn, key=bad_key, value_paise=100,
                                  reason="r", admin="a", now=NOW)
        for bad_val in (0, -5, True, "100"):
            with self.assertRaises(RL.LedgerError):
                RAdmin.set_config(self.conn, key="commission_paise",
                                  value_paise=bad_val, reason="r", admin="a", now=NOW)
        # Not lower than the current effective value: rejected.
        with self.assertRaises(RL.LedgerError):
            RAdmin.set_config(self.conn, key="commission_paise", value_paise=5000,
                              reason="r", admin="a", now=NOW)
        with self.assertRaises(RL.LedgerError):
            RAdmin.set_config(self.conn, key="commission_paise", value_paise=6000,
                              reason="r", admin="a", now=NOW)

    def test_lower_only_effective_next_day(self):
        DAY2 = datetime(2026, 12, 4, 0, 0, 1, tzinfo=timezone.utc)
        r = RAdmin.set_config(self.conn, key="commission_paise", value_paise=4000,
                              reason="margin", admin="owner1", now=NOW)
        self.assertEqual(r["previous_paise"], 5000)
        self.assertEqual(r["effective_day"], "2026-12-04")
        # Today's mint still uses the code constant.
        mint(self.conn, "pay_1")
        bal = RL.balance_paise(self.conn, "TSAP-REF", now=NOW)
        self.assertEqual(bal["pending_paise"], 5000)
        # Tomorrow's mint uses the override.
        mint(self.conn, "pay_2", referred="TSAP-M-2", settled="2026-12-04T00:00:00+00:00", now=DAY2)
        bal2 = RL.balance_paise(self.conn, "TSAP-REF", now=DAY2)
        self.assertEqual(bal2["pending_paise"], 9000)   # 5000 + 4000
        # Raising back toward the cap is rejected (lower-only).
        with self.assertRaises(RL.LedgerError):
            RAdmin.set_config(self.conn, key="commission_paise", value_paise=4500,
                              reason="up", admin="owner1", now=DAY2)

    def test_achievement_override_and_thresholds_fixed(self):
        DAY2 = datetime(2026, 12, 4, 0, 0, 1, tzinfo=timezone.utc)
        RAdmin.set_config(self.conn, key="achievement:5", value_paise=5000,
                          reason="trim", admin="owner1", now=NOW)
        for i in range(5):
            mint(self.conn, "pay_%d" % i, referred="TSAP-M-%d" % i,
                 settled="2026-12-04T00:00:00+00:00", now=DAY2)
        bal = RL.balance_paise(self.conn, "TSAP-REF", now=DAY2)
        self.assertEqual(bal["pending_paise"], 5 * 5000 + 5000)   # new bonus amount
        # Cannot configure a threshold that does not exist.
        with self.assertRaises(RL.LedgerError):
            RAdmin.set_config(self.conn, key="achievement:7", value_paise=100,
                              reason="new tier", admin="owner1", now=NOW)

    def test_get_config_reports_effective_and_scheduled(self):
        RAdmin.set_config(self.conn, key="commission_paise", value_paise=4000,
                          reason="margin", admin="owner1", now=NOW)
        cfg = RAdmin.get_config(self.conn, now=NOW)
        self.assertEqual(cfg["effective_today_paise"]["commission_paise"], 5000)
        self.assertEqual(cfg["hard_caps_paise"]["commission_paise"], 5000)
        self.assertEqual(len(cfg["scheduled"]), 1)
        self.assertEqual(cfg["scheduled"][0]["value_paise"], 4000)
        DAY2 = datetime(2026, 12, 4, 0, 0, 1, tzinfo=timezone.utc)
        cfg2 = RAdmin.get_config(self.conn, now=DAY2)
        self.assertEqual(cfg2["effective_today_paise"]["commission_paise"], 4000)
        self.assertEqual(cfg2["scheduled"], [])

    def test_refund_first_reversal_uses_effective_constant(self):
        # A refund arrives BEFORE the capture (refund-first). With a lower
        # commission effective today, the provisional reversal is sized by
        # the effective constant, and the eventual mint nets out.
        import referral_webhook as RW
        DAY2 = datetime(2026, 12, 4, 0, 0, 1, tzinfo=timezone.utc)
        RAdmin.set_config(self.conn, key="commission_paise", value_paise=4000,
                          reason="margin", admin="owner1", now=NOW)
        self.conn.execute(
            "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,"
            "order_id,refund_id,amount_paise,payload,received_at) VALUES"
            " ('razorpay','evt_rf','refund.processed','pay_rf','order_rf','rfnd_rf',9900,'{}',?)",
            (RL._now_iso(NOW),))
        rev = RW.post_pending_reversals(self.conn, now=DAY2)
        self.assertEqual(rev["reversed"], 1)
        row = RL.get_by_key(self.conn, RL.reversal_key("rfnd_rf"))
        self.assertEqual(row["amount_paise"], -4000)


class TestAmountConfigR1Fixes(unittest.TestCase):
    def setUp(self):
        self.conn, self.path = fresh_conn()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.path)

    def test_same_day_reset_replaces_upward_and_downward(self):
        # Arena R1 finding 1: a same-day re-set must REPLACE the scheduled
        # row, including upward toward (never above) the code cap.
        RAdmin.set_config(self.conn, key="commission_paise", value_paise=4000,
                          reason="margin", admin="owner1", now=NOW)
        r = RAdmin.set_config(self.conn, key="commission_paise", value_paise=4500,
                              reason="corrected", admin="owner1", now=NOW)
        self.assertEqual(r["previous_paise"], 5000)   # base excludes the replaced row
        self.assertEqual(r["value_paise"], 4500)
        rows = [x for x in RAdmin.get_config(self.conn, now=NOW)["scheduled"]]
        self.assertEqual(len(rows), 1)                # replaced, not duplicated
        self.assertEqual(rows[0]["value_paise"], 4500)
        # Downward re-set the same day also replaces.
        r2 = RAdmin.set_config(self.conn, key="commission_paise", value_paise=3000,
                               reason="corrected again", admin="owner1", now=NOW)
        self.assertEqual(r2["value_paise"], 3000)
        rows = RAdmin.get_config(self.conn, now=NOW)["scheduled"]
        self.assertEqual(len(rows), 1)
        # Above the base cap still rejected.
        with self.assertRaises(RL.LedgerError):
            RAdmin.set_config(self.conn, key="commission_paise", value_paise=5000,
                              reason="too high", admin="owner1", now=NOW)

    def test_refund_first_reversal_capped_at_later_lower_mint(self):
        # Arena R1 finding 2 (documented behavior): a refund-first reversal
        # sized at the OLD amount, followed by a mint at the NEW lower
        # amount, leaves a larger reversal ROW, but the fold caps the
        # applied reversal at the credit - balances stay correct.
        import referral_webhook as RW
        DAY2 = datetime(2026, 12, 4, 0, 0, 1, tzinfo=timezone.utc)
        # Refund-first while commission is still 5000.
        self.conn.execute(
            "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,"
            "order_id,refund_id,amount_paise,payload,received_at) VALUES"
            " ('razorpay','evt_rf2','refund.processed','pay_rf2','order_rf2','rfnd_rf2',9900,'{}',?)",
            (RL._now_iso(NOW),))
        rev = RW.post_pending_reversals(self.conn, now=NOW)
        self.assertEqual(rev["reversed"], 1)
        row = RL.get_by_key(self.conn, RL.reversal_key("rfnd_rf2"))
        self.assertEqual(row["amount_paise"], -5000)
        # Lower the commission effective tomorrow; the later mint is 4000.
        RAdmin.set_config(self.conn, key="commission_paise", value_paise=4000,
                          reason="margin", admin="owner1", now=NOW)
        mint(self.conn, "pay_rf2", settled="2026-12-04T00:00:00+00:00", now=DAY2)
        bal = RL.balance_paise(self.conn, "TSAP-REF", now=DAY2)
        # 4000 minted, reversal capped at 4000: nothing pending, nothing negative.
        self.assertEqual(bal["pending_paise"], 0)
        self.assertEqual(bal["available_paise"], 0)

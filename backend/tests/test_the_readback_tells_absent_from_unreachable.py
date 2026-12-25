"""Slice 3: after the steps ran, ask each store that holds a person whether it still does.

Three answers, not two. Absent means the store was read and the person is not in it. Present
means the store was read and the person is still in it. Unreachable means the store could not
be read, and it is never the same answer as absent: the surface exists because those two were
collapsed once already, and a verifier that answers "gone" for a store it could not open would
rebuild the same lie one layer up.

The stores in scope are the six that hold a person: identity, enterprise, ecosystem, spotlight,
referral payouts, stories. Nothing wider.
"""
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
isolate_test_stores("erasure-readback")
import advanced11 as A11
import ecosystem3 as ECO
import enterprise_sql as ESQL
import identity_repo as IDENTITY
import referral as REFERRAL
import spotlight as SPOT
import main as M

PERSON = "MV-RB-ONE"
PHONE = "9100109001"
NAME = "Synthetic Readback"
STORES = ("identity_sql", "enterprise_sql", "ecosystem", "spotlight",
          "referral_payouts", "stories")


def member(tid, phone, name, **extra):
    row = {"tsap_id": tid, "full_name": name, "phone": phone, "gender": "Bride",
           "age": 29, "status": "approved", "is_approved": True, "is_active": True,
           "credits": 1, "plan": "FREE", "photo_status": "approved",
           "created_at": "2026-12-01T00:00:00"}
    row.update(extra)
    return row


def plant_every_store(user):
    """Put one row for this member into each of the six stores, then save each one."""
    IDENTITY.upsert_member_from_dict(user)
    ESQL.record_idempotent_registration("idem-rb-1", user["phone"], user["tsap_id"],
                                        {"tsap_id": user["tsap_id"], "full_name": user["full_name"]})
    state = ECO._ensure_loaded()
    state.setdefault("verification_records", []).append(
        {"record_id": "VER-RB-1", "tsap_id": user["tsap_id"], "document_type": "aadhaar_offline",
         "summary": "synthetic document", "created_at": "2026-12-20T00:00:00"})
    ECO.save_state()
    SPOT._save_spotlights(SPOT._load_spotlights() + [{
        "promo_id": "SPOT-RB-1", "tsap_id": user["tsap_id"], "full_name": user["full_name"],
        "gender": "Bride", "age": 29, "district": "Hyderabad", "job": "Engineer",
        "headline": "synthetic headline", "photo_url": "", "plan": "SPOT_1", "amount": 99,
        "payment_status": "verified", "status": "active"}])
    REFERRAL.PAYOUTS.append({"id": "PAY-RB-1", "tsap_id": user["tsap_id"], "name": user["full_name"],
                             "code": "RBB001", "amount": 500, "method": "upi",
                             "upi_id": "synthetic@okhdfcbank", "bank": {}, "status": "requested",
                             "requested_at": "2026-12-20T00:00:00", "utr": "", "tier": "BRONZE"})
    REFERRAL.save_state()
    A11.STORIES.append({"story_id": "STORY-RB-1", "tsap_id": user["tsap_id"],
                        "couple_names": user["full_name"] + " & Synthetic Counterparty",
                        "text": "synthetic story", "status": "approved", "likes": 0,
                        "created_at": "2026-12-20T00:00:00"})
    A11.save_stories()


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


class TheReadback(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        self._readers = dict(M._ERASURE_READBACK_READERS)
        M._reindex_users()

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M._reindex_users()
        M._ERASURE_READBACK_READERS.clear()
        M._ERASURE_READBACK_READERS.update(self._readers)

    def _add(self, tid=PERSON, phone=PHONE, name=NAME, plant=True, **extra):
        row = member(tid, phone, name, **extra)
        M.DB_USERS.append(row)
        M._reindex_users()
        M._persist_core_state()
        if plant:
            plant_every_store(row)
        return row

    # 1. The happy path: the erase really did take the person out of all six, and says so
    #    store by store rather than asserting it in prose.
    def test_1_a_clean_erase_reads_every_store_back_as_absent(self):
        self._add()
        result = M._erase_account_now(PERSON, source="test")
        self.assertEqual(result["state"], "erased", result)
        readback = result["stores"].get("readback")
        self.assertIsInstance(readback, dict, result["stores"])
        self.assertEqual(sorted(readback), sorted(STORES), readback)
        for name in STORES:
            self.assertEqual(readback[name]["answer"], "absent",
                             "%s: %s" % (name, readback[name]))
        self.assertEqual(result["failed_stores"], [])

    # 2. A step that returns without doing the work is the shape this exists for: nothing
    #    raised, so the old erase called it done. The read-back has to catch it.
    def test_2_a_step_that_did_nothing_is_reported_present(self):
        self._add()
        original = ECO.erase_member_records
        ECO.erase_member_records = lambda tid: {"verification_records": 0}
        try:
            result = M._erase_account_now(PERSON, source="test")
        finally:
            ECO.erase_member_records = original
        readback = result["stores"]["readback"]
        self.assertEqual(readback["ecosystem"]["answer"], "present", readback["ecosystem"])
        self.assertIn("ecosystem", result["failed_stores"], result)
        self.assertEqual(result["state"], "erased_partial", result)
        self.assertIn("still", readback["ecosystem"]["detail"].lower(), readback["ecosystem"])

    # 3. The one the condition names: a store that cannot be read must not answer absent.
    def test_3_a_store_that_cannot_be_read_is_unreachable_never_absent(self):
        self._add()

        def boom(tid, phone=""):
            raise RuntimeError("identity store unreadable")

        M._ERASURE_READBACK_READERS["identity_sql"] = boom
        result = M._erase_account_now(PERSON, source="test")
        readback = result["stores"]["readback"]
        self.assertEqual(readback["identity_sql"]["answer"], "unreachable", readback["identity_sql"])
        self.assertNotEqual(readback["identity_sql"]["answer"], "absent")
        self.assertIn("identity store unreadable", readback["identity_sql"]["detail"])
        self.assertIn("identity_sql", result["failed_stores"], result)
        self.assertEqual(result["state"], "erased_partial", result)
        row = M._find_user(PERSON) or {}
        self.assertIn("identity_sql", row.get("erasure_failed_stores") or [], row)

    # 4. The retry used to drop a store the moment its step stopped raising. It may only
    #    drop it when a read says the person is not there.
    def test_4_the_retry_drops_a_store_only_when_the_readback_says_absent(self):
        self._add(erasure_state="erased", is_active=False, status="deleted")
        row = M._find_user(PERSON)
        row["erasure_failed_stores"] = ["stories"]
        M._persist_core_state()
        original = A11.erase_member_stories
        A11.erase_member_stories = lambda tid: {"stories": 0}
        try:
            first = M._retry_erasure_failed_stores()
        finally:
            A11.erase_member_stories = original
        pending = [r for r in first if r["tsap_id"] == PERSON]
        self.assertTrue(pending, first)
        self.assertEqual(pending[0]["state"], "stores_pending", pending[0])
        self.assertIn("stories", (M._find_user(PERSON) or {}).get("erasure_failed_stores") or [],
                      "a step that returned without removing the row must stay outstanding")

        second = M._retry_erasure_failed_stores()
        done = [r for r in second if r["tsap_id"] == PERSON]
        self.assertTrue(done, second)
        self.assertEqual(done[0]["state"], "stores_complete", done[0])
        self.assertNotIn("stories", (M._find_user(PERSON) or {}).get("erasure_failed_stores") or [])

    # 5. And a store the retry cannot read stays outstanding rather than being counted done.
    def test_5_the_retry_keeps_a_store_it_cannot_read(self):
        self._add(erasure_state="erased", is_active=False, status="deleted")
        row = M._find_user(PERSON)
        row["erasure_failed_stores"] = ["identity_sql"]
        M._persist_core_state()

        def boom(tid, phone=""):
            raise RuntimeError("identity store unreadable")

        M._ERASURE_READBACK_READERS["identity_sql"] = boom
        results = M._retry_erasure_failed_stores()
        mine = [r for r in results if r["tsap_id"] == PERSON]
        self.assertTrue(mine, results)
        self.assertEqual(mine[0]["state"], "stores_pending", mine[0])
        row = M._find_user(PERSON) or {}
        self.assertIn("identity_sql", row.get("erasure_failed_stores") or [], row)
        stats = row.get("erasure_retry_stats") or {}
        self.assertGreaterEqual(int((stats.get("identity_sql") or {}).get("attempts") or 0), 1, stats)


    # 6. A rule the store keeps on purpose is not a failure. A payout that has already been paid
    #    keeps the payee's name because it is a completed financial record, so a paid row must
    #    read absent and must not make every erasure with a payout permanently outstanding.
    def test_6_a_paid_payout_that_keeps_the_name_by_design_reads_absent(self):
        row = self._add(plant=False)
        REFERRAL.PAYOUTS.append({"id": "PAY-RB-PAID", "tsap_id": PERSON, "name": NAME,
                                 "code": "RBB001", "amount": 300, "method": "upi",
                                 "upi_id": "synthetic@okhdfcbank", "bank": {},
                                 "status": "paid", "requested_at": "2026-11-01T00:00:00",
                                 "utr": "UTR-RB-PAID", "tier": "BRONZE"})
        REFERRAL.save_state()
        self.assertTrue(row)
        result = M._erase_account_now(PERSON, source="test")
        readback = result["stores"]["readback"]
        self.assertEqual(readback["referral_payouts"]["answer"], "absent",
                         readback["referral_payouts"])
        self.assertEqual(result["state"], "erased", result["failed_stores"])
        kept = [p for p in REFERRAL.PAYOUTS if p.get("id") == "PAY-RB-PAID"]
        self.assertTrue(kept, "the paid row is the financial record and stays")
        self.assertEqual(kept[0]["name"], NAME, "money that moved keeps the name by design")
        self.assertEqual(kept[0]["upi_id"], "", "the destination still goes")


if __name__ == "__main__":
    unittest.main(verbosity=2)

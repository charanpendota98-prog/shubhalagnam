"""A save that lands and a store that does not follow it are two different facts, and the caller
must be able to name the second.

_persist_core_state used to wrap the identity mirror, the enterprise rows, the search projection and
the public status in one bare except and return the snapshot's result. Every mutation in the app
reads that bool and believed the four derived stores agreed with it. An erasure measured the cost:
with the projection rebuild raising, the member left the row and stayed in the projection search
reads.

So: one try per store, and a result that says which one lagged. Five sync calls, four stores, and
each is forced to raise here in turn - a test that forces one of them proves the mechanism exists,
not that it names the right thing.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
from test_storage import isolate_test_stores
isolate_test_stores("derived-store-names")
import main as M

# The five sync calls behind the four derived stores, in the order the save makes them.
STEPS = (
    ("identity_mirror", lambda: M.IDENTITY_REPO.sync_from_users),
    ("enterprise_interests_blocks", lambda: M.ESQL.sync_interests_and_blocks),
    ("enterprise_payment_orders", lambda: M.ESQL.sync_payment_orders),
    ("search_projection", lambda: M.ESQL.rebuild_search_projection),
    ("public_status", lambda: M.EOPS.refresh_public_status),
)


class Raising:
    def __init__(self):
        self.calls = 0

    def __call__(self, *a, **k):
        self.calls += 1
        raise RuntimeError("synthetic failure")


class DerivedStoreIsNamed(unittest.TestCase):
    def setUp(self):
        M.DB_USERS[:] = [{"tsap_id": "MV-DERIVED-1", "full_name": "Synthetic Derived",
                          "phone": "9100109901", "gender": "Bride", "age": 29,
                          "status": "approved", "is_approved": True, "is_active": True,
                          "credits": 1, "plan": "FREE", "photo_status": "approved"}]

    def test_every_store_that_raises_is_named_and_only_that_one(self):
        for name, getter in STEPS:
            with self.subTest(store=name):
                original = getter()
                stub = Raising()
                owner = M.IDENTITY_REPO if name == "identity_mirror" else (
                    M.ESQL if name.startswith("enterprise") or name == "search_projection" else M.EOPS)
                attr = original.__name__
                setattr(owner, attr, stub)
                try:
                    result = M._persist_core_state_result()
                finally:
                    setattr(owner, attr, original)
                self.assertTrue(result["saved"], "%s: the save itself must still be reported as saved" % name)
                self.assertEqual(result["lagging"], [name],
                                 "%s: expected exactly this store to be named, got %r" % (name, result["lagging"]))
                self.assertIn(name, result["errors"])
                self.assertIn("synthetic failure", result["errors"][name])

    def test_a_clean_save_names_nothing(self):
        result = M._persist_core_state_result()
        self.assertTrue(result["saved"])
        self.assertEqual(result["lagging"], [])
        self.assertEqual(result["errors"], {})

    def test_a_lagging_store_does_not_turn_the_save_into_a_failure(self):
        # The 178 call sites read the bool. A transient mirror error must not make a profile edit
        # report a failed write, so the wrapper stays True while the result carries the name.
        original = M.ESQL.rebuild_search_projection
        M.ESQL.rebuild_search_projection = Raising()
        try:
            self.assertTrue(M._persist_core_state())
            self.assertEqual(M._persist_core_state_result()["lagging"], ["search_projection"])
        finally:
            M.ESQL.rebuild_search_projection = original

    def test_a_save_that_fails_reports_unsaved_and_names_no_store(self):
        original = M.DBSTORE.save
        M.DBSTORE.save = Raising()
        try:
            result = M._persist_core_state_result()
            self.assertFalse(result["saved"])
            self.assertEqual(result["lagging"], [], "a save that never landed has no derived stores to blame")
            self.assertFalse(M._persist_core_state())
        finally:
            M.DBSTORE.save = original

    def test_two_failing_stores_are_both_named(self):
        a, b = M.IDENTITY_REPO.sync_from_users, M.EOPS.refresh_public_status
        M.IDENTITY_REPO.sync_from_users = Raising()
        M.EOPS.refresh_public_status = Raising()
        try:
            result = M._persist_core_state_result()
            self.assertEqual(result["lagging"], ["identity_mirror", "public_status"])
        finally:
            M.IDENTITY_REPO.sync_from_users = a
            M.EOPS.refresh_public_status = b


if __name__ == "__main__":
    unittest.main(verbosity=2)

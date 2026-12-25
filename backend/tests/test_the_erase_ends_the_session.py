"""An erase must end the member's session itself, not inherit an earlier revoke.

Two conditions, one cause each:

  * every store healthy - the erase is the last thing that touches the account, so it
    is the last thing that can end the session. A restore that replays the ledger
    brings a pre-deletion snapshot back, and the token version the delete bumped can
    come back with it; the replay is then the only barrier left, and it must hold.
  * the identity store raising - the step that owns the session registry is swallowed,
    so nothing ends the session and the erase still reports itself done.

The routes asserted are ones that answer 200 for a live member, including the block
call, which writes a row against another member.
"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_storage import isolate_test_stores
isolate_test_stores("erase-ends-the-session")
import hardening
import main as M
import identity_repo as IDR
from fastapi.testclient import TestClient

c = TestClient(M.app)
TID, OTHER = "MV-ERASE-SESS-A", "MV-ERASE-SESS-B"


def member(tid, phone, name):
    return {"tsap_id": tid, "full_name": name, "phone": phone, "gender": "Bride",
            "age": 29, "status": "approved", "is_approved": True, "is_active": True,
            "credits": 2, "plan": "FREE", "photo_status": "approved",
            "photo_url": "/photos/%s.jpg" % tid}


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


class TheEraseEndsTheSession(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        M.DB_USERS.clear()
        M.DB_USERS.append(member(TID, "9100106801", "Synthetic Erased"))
        M.DB_USERS.append(member(OTHER, "9100106802", "Synthetic Other"))
        M._reindex_users()
        self.token = hardening.sign_token(TID)
        self.headers = {"Authorization": "Bearer " + self.token}

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M._reindex_users()

    def assert_live_member_session_works(self):
        """Control: this token and these routes are what a live member has."""
        self.assertEqual(c.get("/api/profile/%s" % TID, headers=self.headers).status_code, 200)
        self.assertEqual(c.get("/api/interest/sent/%s" % TID, headers=self.headers).status_code, 200)
        blocked = c.post("/api/block", headers=self.headers,
                         json={"tsap_id": TID, "block_id": OTHER})
        self.assertEqual(blocked.status_code, 200, blocked.text)
        M.DB_BLOCKS[:] = [b for b in M.DB_BLOCKS
                          if (b.get("tsap_id") or b.get("owner")) != TID]

    def assert_refused_everywhere(self, condition):
        for label, call in (
            ("profile", lambda: c.get("/api/profile/%s" % TID, headers=self.headers)),
            ("interest sent", lambda: c.get("/api/interest/sent/%s" % TID, headers=self.headers)),
            ("block", lambda: c.post("/api/block", headers=self.headers,
                                     json={"tsap_id": TID, "block_id": OTHER})),
        ):
            r = call()
            self.assertEqual(r.status_code, 401,
                             "%s still authorises a closed account (%s): %s" % (label, condition, r.status_code))
        self.assertEqual(M.DB_BLOCKS, [],
                         "a block row was written against another member by an erased account")

    def test_a_session_issued_before_the_erase_is_refused_after_it(self):
        self.assert_live_member_session_works()
        result = M._erase_account_now(TID, source="test")
        self.assertEqual(result.get("state"), "erased", result)
        self.assert_refused_everywhere("all stores healthy")

    def test_a_session_is_refused_even_when_the_identity_store_fails(self):
        self.assert_live_member_session_works()
        original = IDR.erase_member_rows
        IDR.erase_member_rows = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("identity store down"))
        try:
            M._erase_account_now(TID, source="test")
        finally:
            IDR.erase_member_rows = original
        self.assert_refused_everywhere("identity store raising")


if __name__ == "__main__":
    unittest.main(verbosity=2)

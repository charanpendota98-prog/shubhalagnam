"""After an erasure, no read that returns a member returns this one.

The erase can blank the row, delete the derived rows and report success, and still leave the
member visible in one list - and a member who believes they are deleted but appears in someone's
matches is worse off than one who was never offered the delete. So this asserts the reads a
person actually sees through, not the stores behind them: search by id, search by name, the
counterparty's match list, the member's own profile, the admin CSV, and the public stories.

Each read is checked BEFORE the erasure as well, so a read that is empty for an unrelated reason
cannot make the after-check pass for the wrong reason.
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
isolate_test_stores("erasure-every-read")
from fastapi.testclient import TestClient
from hardening import ADMIN_KEY, sign_token
import advanced11 as A11
import identity_repo as IDENTITY
import main as M
import spotlight as SPOT

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": ADMIN_KEY}

PERSON = "MV-READ-ONE"
NAME = "Every Read Probe Person"
PHONE = "9100555501"
VIEWER = "MV-READ-TWO"
VIEWER_NAME = "Synthetic Viewer Person"


def member(tid, phone, name, **extra):
    row = {"tsap_id": tid, "full_name": name, "phone": phone, "email": tid.lower() + "@test.invalid",
           "gender": "Bride", "age": 29, "district": "Hyderabad", "status": "approved", "public_preview_consent": True,
           "is_approved": True, "is_active": True, "credits": 2, "plan": "FREE",
           "photo_status": "approved", "created_at": "2026-12-01T00:00:00"}
    row.update(extra)
    return row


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


class TheMemberIsGoneFromEveryRead(unittest.TestCase):
    def setUp(self):
        self._users = list(M.DB_USERS)
        self._interests = list(M.DB_INTERESTS)
        self._stories = list(A11.STORIES)
        self._spotlights = list(SPOT._load_spotlights())
        M.DB_USERS[:] = [member(PERSON, PHONE, NAME),
                         member(VIEWER, "9100555502", VIEWER_NAME, gender="Groom", age=31)]
        M.DB_INTERESTS[:] = [{"request_id": "INT-READ-1", "from_id": VIEWER, "to_id": PERSON,
                              "status": "accepted", "created_at": "2026-12-03T00:00:00"}]
        A11.STORIES.append({"story_id": "STORY-READ-1", "tsap_id": PERSON,
                            "couple_names": NAME + " & " + VIEWER_NAME, "text": "synthetic story",
                            "status": "approved", "public_preview_consent": True, "likes": 0, "created_at": "2026-12-03T00:00:00"})
        A11.save_stories()
        SPOT._save_spotlights(SPOT._load_spotlights() + [{
            "promo_id": "SPOT-READ-1", "tsap_id": PERSON, "full_name": NAME, "gender": "Bride",
            "headline": "synthetic headline", "plan": "SPOT_1", "amount": 99,
            "payment_status": "verified", "status": "approved", "public_preview_consent": True}])
        M._reindex_users()
        M._persist_core_state()
        IDENTITY.upsert_member_from_dict(M._find_user(PERSON))
        self.own = {"Authorization": "Bearer " + sign_token(PERSON)}
        self.viewer = {"Authorization": "Bearer " + sign_token(VIEWER)}

    def tearDown(self):
        _forget_ledger_lines()
        M.DB_USERS[:] = self._users
        M.DB_INTERESTS[:] = self._interests
        A11.STORIES[:] = self._stories
        SPOT._save_spotlights(self._spotlights)
        M._reindex_users()

    def _reads(self):
        """The six reads, as (label, response) pairs, in the order a member would meet them."""
        return [
            ("search by id", client.get("/api/search/" + PERSON)),
            ("search by name", client.get("/api/search", params={"q": NAME})),
            ("the counterparty's matches", client.get("/api/matches/" + VIEWER, headers=self.viewer)),
            ("own profile", client.get("/api/profile/" + PERSON, headers=self.own)),
            ("admin users.csv", client.get("/api/admin/export/users.csv", headers=ADMIN)),
            ("public stories", client.get("/api/stories")),
        ]

    def _shows_the_member(self, label, response):
        """Whether this read answers with the member at all.

        The public search teaser deliberately carries no name, so for that read "shows the
        member" means it returns a profile; for search by name it means the index matched them.
        Every other read is judged on the name or the id appearing in the body.
        """
        if response.status_code != 200:
            return False
        if label == "search by id":
            return bool(response.json().get("profile"))
        if label == "search by name":
            return int(response.json().get("total") or 0) > 0
        body = response.text.lower()
        return NAME.lower() in body or PERSON.lower() in body

    def test_every_read_shows_the_member_before_and_none_after(self):
        for label, response in self._reads():
            self.assertEqual(response.status_code, 200, "%s before: %s" % (label, response.text[:200]))
            self.assertTrue(self._shows_the_member(label, response),
                            "%s must show the member before the erasure, or this test proves nothing: %s"
                            % (label, response.text[:200]))

        result = M._erase_account_now(PERSON, source="test")
        self.assertEqual(result["state"], "erased", result)

        after = dict(self._reads())
        search_by_id, search_by_name = after["search by id"], after["search by name"]
        matches, profile = after["the counterparty's matches"], after["own profile"]
        csv, stories = after["admin users.csv"], after["public stories"]
        # Search by id stops answering at all: the profile is not approved and active any more.
        self.assertEqual(search_by_id.status_code, 404, search_by_id.text[:200])
        # Search by name finds nothing.
        self.assertEqual(search_by_name.json().get("total"), 0, search_by_name.text[:200])
        # The counterparty's match list no longer carries the member.
        self.assertFalse(self._shows_the_member("matches", matches), matches.text[:300])
        self.assertEqual(matches.json().get("total_found"), 0, matches.text[:300])
        # The member's own token is dead, and a signed-in stranger is refused the record.
        self.assertEqual(profile.status_code, 401, profile.text[:200])
        stranger = client.get("/api/profile/" + PERSON, headers=self.viewer)
        self.assertIn(stranger.status_code, (403, 404), stranger.text[:200])
        self.assertFalse(self._shows_the_member("stranger profile", stranger), stranger.text[:200])
        # The staff export carries neither the name nor the id.
        self.assertFalse(self._shows_the_member("users.csv", csv), csv.text[:300])
        # The public stories list no longer prints their story.
        self.assertFalse(self._shows_the_member("stories", stories), stories.text[:300])


if __name__ == "__main__":
    unittest.main(verbosity=2)

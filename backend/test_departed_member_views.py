"""Every member-facing list uses the same approved-member visibility predicate."""
from __future__ import annotations

import os
import sys
import unittest
from copy import deepcopy
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "departed-member-views-test-secret")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("departed-member-views")

import advanced11 as A11  # noqa: E402
import main as M  # noqa: E402
import smart12 as S12  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
ACTIVE = "TSAP-VIEW-ACTIVE-0001"
DEPARTED = "TSAP-VIEW-BANNED-0002"
ERASING = "TSAP-VIEW-ERASING-0003"


def auth(tsap_id: str) -> dict:
    return {"X-Tsap-Token": M.sign_token(tsap_id)}


def member(tsap_id: str, name: str, **changes) -> dict:
    row = {
        "tsap_id": tsap_id, "full_name": name, "gender": "Bride", "age": 28,
        "status": "approved", "is_approved": True, "is_active": True,
        "photo_status": "approved", "photo_url": f"/photos/{tsap_id}_photo.jpg",
        "photo_urls": [f"/photos/{tsap_id}_photo.jpg"], "phone": "9100000001",
        "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "created_at": "2026-01-01T00:00:00",
    }
    row.update(changes)
    return row


class DepartedMemberViews(unittest.TestCase):
    def setUp(self):
        self.snapshots = {
            "users": list(M.DB_USERS), "views": list(M.DB_VIEWS), "saves": list(M.DB_SAVES),
            "interests": list(M.DB_INTERESTS), "blocks": list(M.DB_BLOCKS),
            "stories": list(A11.STORIES), "unlocks": deepcopy(S12.UNLOCKS),
        }
        M.DB_USERS.clear()
        M.DB_VIEWS.clear()
        M.DB_SAVES.clear()
        M.DB_INTERESTS.clear()
        M.DB_BLOCKS.clear()
        A11.STORIES.clear()
        S12.UNLOCKS.clear()
        self.active = member(
            ACTIVE, "Active Person", plan="S_299", plan_expiry="2999-01-01T00:00:00",
            referral_stats={"leaderboard_opt_in": True, "registrations": 1},
        )
        self.departed = member(
            DEPARTED, "Departed Person", status="banned", is_approved=False,
            # This is the real ban shape: status + approval change, no legacy is_banned flag.
            is_active=True,
            referral_stats={"leaderboard_opt_in": True, "registrations": 1},
        )
        self.erasing = member(
            ERASING, "Erasure Grace Person", status="deleted", is_approved=False,
            is_active=False, erasure_state=M.ERASURE.STATE_PENDING,
            erasure_requested_at="2026-12-20T20:00:00", erasure_due_at="2027-01-03T20:00:00",
            referral_stats={"leaderboard_opt_in": True, "registrations": 1},
        )
        M.DB_USERS.extend([self.active, self.departed, self.erasing])
        M._reindex_users()
        M.DB_VIEWS.extend([
            {"tsap_id": DEPARTED, "viewer_id": ACTIVE, "at": "2026-12-20T00:00:00"},
            {"tsap_id": ERASING, "viewer_id": ACTIVE, "at": "2026-12-20T00:00:30"},
            {"tsap_id": ACTIVE, "viewer_id": DEPARTED, "at": "2026-12-20T00:01:00"},
            {"tsap_id": ACTIVE, "viewer_id": ERASING, "at": "2026-12-20T00:01:30"},
        ])
        M.DB_SAVES.extend([
            {"tsap_id": ACTIVE, "saved_id": DEPARTED, "at": "2026-12-20T00:00:00"},
            {"tsap_id": ACTIVE, "saved_id": ERASING, "at": "2026-12-20T00:00:30"},
        ])
        M.DB_INTERESTS.extend([
            {"request_id": "R-IN", "from_id": DEPARTED, "to_id": ACTIVE, "from_name": "Departed Person",
             "status": "withdrawn", "created_at": "2026-12-20T00:00:00", "note": "private note"},
            {"request_id": "R-IN-ERASING", "from_id": ERASING, "to_id": ACTIVE, "from_name": "Erasure Grace Person",
             "status": "withdrawn", "created_at": "2026-12-20T00:00:30", "note": "private note"},
            {"request_id": "R-OUT", "from_id": ACTIVE, "to_id": DEPARTED, "to_name": "Departed Person",
             "status": "revoked", "created_at": "2026-12-20T00:01:00", "note": "private note"},
            {"request_id": "R-OUT-ERASING", "from_id": ACTIVE, "to_id": ERASING, "to_name": "Erasure Grace Person",
             "status": "revoked", "created_at": "2026-12-20T00:01:30", "note": "private note"},
            {"request_id": "R-UNLOCK", "from_id": ACTIVE, "to_id": DEPARTED,
             "status": "accepted", "contact_shared": True, "created_at": "2026-12-20T00:02:00"},
            {"request_id": "R-UNLOCK-ERASING", "from_id": ACTIVE, "to_id": ERASING,
             "status": "accepted", "contact_shared": True, "created_at": "2026-12-20T00:02:30"},
        ])
        S12.UNLOCKS[ACTIVE] = {
            DEPARTED: {"via": "mutual_consent", "at": "2026-12-20T00:02:00"},
            ERASING: {"via": "mutual_consent", "at": "2026-12-20T00:02:30"},
        }
        A11.STORIES.extend([
            {"story_id": "STORY-TEST-1", "tsap_id": DEPARTED,
             "couple_names": "Departed Person and Partner", "text": "Synthetic story", "status": "approved"},
            {"story_id": "STORY-TEST-2", "tsap_id": ERASING,
             "couple_names": "Erasure Grace Person and Partner", "text": "Synthetic erasure story", "status": "approved"},
        ])

    def tearDown(self):
        M.DB_USERS[:] = self.snapshots["users"]
        M.DB_VIEWS[:] = self.snapshots["views"]
        M.DB_SAVES[:] = self.snapshots["saves"]
        M.DB_INTERESTS[:] = self.snapshots["interests"]
        M.DB_BLOCKS[:] = self.snapshots["blocks"]
        A11.STORIES[:] = self.snapshots["stories"]
        S12.UNLOCKS.clear()
        S12.UNLOCKS.update(self.snapshots["unlocks"])
        M._reindex_users()

    def test_recent_views_saved_and_unlock_lists_do_not_show_banned_member(self):
        self.active["whoviewed_until"] = "2999-01-01T00:00:00"
        r = client.get(f"/api/recently-viewed/{ACTIVE}", headers=auth(ACTIVE))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn(DEPARTED, {p.get("tsap_id") for p in r.json().get("profiles", [])})
        self.assertNotIn(ERASING, {p.get("tsap_id") for p in r.json().get("profiles", [])})

        r = client.get(f"/api/views/{ACTIVE}", headers=auth(ACTIVE))
        self.assertEqual(r.status_code, 200, r.text)
        viewer_ids = {p.get("tsap_id") for p in r.json().get("viewers", [])}
        self.assertNotIn(DEPARTED, viewer_ids)
        self.assertNotIn(ERASING, viewer_ids)

        r = client.get(f"/api/saved/{ACTIVE}", headers=auth(ACTIVE))
        self.assertEqual(r.status_code, 200, r.text)
        saved_ids = {p.get("profile", {}).get("tsap_id") for p in r.json().get("saved", [])}
        self.assertNotIn(DEPARTED, saved_ids)
        self.assertNotIn(ERASING, saved_ids)

        r = client.get(f"/api/unlocks/{ACTIVE}", headers=auth(ACTIVE))
        self.assertEqual(r.status_code, 200, r.text)
        unlock_ids = {p.get("tsap_id") for p in r.json().get("profiles", [])}
        self.assertNotIn(DEPARTED, unlock_ids)
        self.assertNotIn(ERASING, unlock_ids)

    def test_interest_name_snapshots_are_masked_for_banned_counterparts(self):
        r = client.get(f"/api/interest/inbox/{ACTIVE}", headers=auth(ACTIVE))
        self.assertEqual(r.status_code, 200, r.text)
        inbox = r.json()["received"]
        self.assertNotIn("Departed Person", str(inbox))
        self.assertEqual(next(x for x in inbox if x["request_id"] == "R-IN")["from_name"], "Unavailable member")
        self.assertEqual(next(x for x in inbox if x["request_id"] == "R-IN-ERASING")["from_name"], "Unavailable member")

        r = client.get(f"/api/interest/sent/{ACTIVE}", headers=auth(ACTIVE))
        self.assertEqual(r.status_code, 200, r.text)
        sent = r.json()["sent"]
        self.assertNotIn("Departed Person", str(sent))
        self.assertEqual(next(x for x in sent if x["request_id"] == "R-OUT")["to_name"], "Unavailable member")
        self.assertEqual(next(x for x in sent if x["request_id"] == "R-OUT-ERASING")["to_name"], "Unavailable member")

    def test_public_story_and_referral_leaderboard_hide_banned_member(self):
        r = client.get("/api/stories")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn("STORY-TEST-1", r.text)
        self.assertNotIn("STORY-TEST-2", r.text)
        self.assertNotIn("Departed Person", r.text)
        self.assertNotIn("Erasure Grace Person", r.text)

        r = client.get("/api/referral/leaderboard")
        self.assertEqual(r.status_code, 200, r.text)
        names = {row.get("name") for row in r.json().get("leaderboard", [])}
        self.assertNotIn("D***", names)
        self.assertNotIn("E***", names)
        self.assertIn("A***", names)

    def test_guna_route_rejects_departed_member_without_saying_so(self):
        # Anonymous callers are told to sign in before either id is read, so the
        # answer cannot depend on whether a member exists.
        anonymous = client.get(f"/api/astro/guna?bride_id={DEPARTED}&groom_id={ACTIVE}")
        self.assertEqual(anonymous.status_code, 401, anonymous.text)
        self.assertEqual(
            anonymous.content,
            client.get(f"/api/astro/guna?bride_id={DEPARTED}&groom_id=NO-SUCH-ID").content)
        # Signed in, the departed member's id answers exactly as an id with no
        # record at all: a different body would say that the member exists.
        r = client.get(f"/api/astro/guna?bride_id={DEPARTED}&groom_id={ACTIVE}", headers=auth(ACTIVE))
        self.assertEqual(r.status_code, 404, r.text)
        absent = client.get(f"/api/astro/guna?bride_id=NO-SUCH-ID&groom_id={ACTIVE}", headers=auth(ACTIVE))
        self.assertEqual(absent.status_code, 404, absent.text)
        self.assertEqual(r.content, absent.content)


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""A story id is never reissued, and a story belongs to a member who exists.

Two defects, one file, because both are about what a story row is allowed to be.

1. ``STORY-{len(STORIES) + 1}`` derived the id from the length of the list, so deleting any
   story made the next submission take an id that had already been published and reviewed.
   The review queue keys on that id, which turns a reissued id into a decision about the
   wrong story - the same class as the erasure ledger's reissued-id refusal.

2. ``submit_story`` accepted any tsap_id. The HTTP route already refuses an unknown member
   (main.py, POST /api/stories/submit, 404), but the engine is called directly by tests and
   by anything else that imports it, and it did not check.

Run with ``python test_story_ids_and_members.py``.
"""

import os
import sys
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "story-ids-test-secret")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("story-ids-and-members")

import advanced11 as A11  # noqa: E402
import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from fastapi import HTTPException  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

MEMBER = "TSAP-S-2026-000123"
STORY_TEXT = ("We met through this platform in March and both families agreed after two "
              "meetings. The conversations were comfortable for both of us.")


class StoryIdsAndMembers(unittest.TestCase):
    def setUp(self):
        self._users = list(main.DB_USERS)
        self._stories = list(A11.STORIES)
        self._seq = dict(A11.STORY_SEQ)
        A11.STORIES.clear()
        A11.STORY_SEQ["issued"] = 0
        if not any(u.get("tsap_id") == MEMBER for u in main.DB_USERS):
            main.DB_USERS.append({
                "tsap_id": MEMBER, "full_name": "Synthetic Story Member", "phone": "926000000123",
                "gender": "Bride", "status": "approved", "is_approved": True,
            })

    def tearDown(self):
        main.DB_USERS[:] = self._users
        A11.STORIES[:] = self._stories
        A11.STORY_SEQ.clear()
        A11.STORY_SEQ.update(self._seq)

    def test_a_deleted_storys_id_is_never_issued_again(self):
        first = A11.submit_story(MEMBER, STORY_TEXT)
        used = {first["story_id"]}
        # A story removed from the store is exactly what used to make the next id collide.
        A11.STORIES.remove(first)
        second = A11.submit_story(MEMBER, STORY_TEXT)
        self.assertNotIn(second["story_id"], used, "a deleted story's id came back")
        used.add(second["story_id"])
        # Emptying the list entirely must not restart the numbering either.
        A11.STORIES.clear()
        third = A11.submit_story(MEMBER, STORY_TEXT)
        self.assertNotIn(third["story_id"], used, "an id came back after the list was emptied")
        self.assertGreater(third["story_id"], second["story_id"])

    def test_no_two_stories_share_an_id(self):
        for _ in range(3):
            A11.submit_story(MEMBER, STORY_TEXT)
            A11.STORIES.pop()  # submit, delete, submit again: the shape that used to collide
        A11.submit_story(MEMBER, STORY_TEXT)
        ids = [s["story_id"] for s in A11.STORIES]
        self.assertEqual(len(ids), len(set(ids)), ids)

    def test_an_id_already_in_the_store_is_never_reissued(self):
        # A store written before the counter existed: the number must clear the ids it holds.
        A11.STORIES.append({"story_id": "STORY-0042", "tsap_id": MEMBER, "status": "approved"})
        A11.STORY_SEQ["issued"] = 0
        story = A11.submit_story(MEMBER, STORY_TEXT)
        self.assertEqual(story["story_id"], "STORY-0043")

    def test_a_submission_from_a_member_who_does_not_exist_is_refused(self):
        with self.assertRaises(HTTPException) as caught:
            A11.submit_story("TSAP-NOBODY-000000", STORY_TEXT)
        self.assertEqual(caught.exception.status_code, 400)
        self.assertEqual(A11.STORIES, [], "a refused submission must not leave a row behind")

    def test_the_route_refuses_an_unknown_member_before_the_engine_runs(self):
        r = client.post("/api/stories/submit", json={"tsap_id": "TSAP-NOBODY-000000", "text": STORY_TEXT})
        self.assertIn(r.status_code, (401, 403, 404), r.text)
        self.assertEqual(A11.STORIES, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)

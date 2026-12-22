"""A save and reload must keep every story, not just a newest-row window."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("story-persistence")

import advanced11 as A11  # noqa: E402


class StoryPersistence(unittest.TestCase):
    def test_save_and_reload_keeps_more_than_2000_stories(self):
        prior_stories = list(A11.STORIES)
        prior_file = A11.STORIES_FILE
        try:
            with tempfile.TemporaryDirectory() as state_dir:
                A11.STORIES_FILE = os.path.join(state_dir, "stories.json")
                expected = [
                    {"story_id": f"STORY-{number:04d}", "text": f"story-{number}"}
                    for number in range(1, 2002)
                ]
                A11.STORIES[:] = expected

                self.assertTrue(A11.save_stories())
                A11.STORIES.clear()
                A11.load_stories()

                self.maxDiff = 300
                self.assertEqual(A11.STORIES, expected)
        finally:
            A11.STORIES_FILE = prior_file
            A11.STORIES[:] = prior_stories


if __name__ == "__main__":
    unittest.main(verbosity=2)

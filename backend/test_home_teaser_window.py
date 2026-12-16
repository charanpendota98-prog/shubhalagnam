"""The home teaser strip must not be a random sampler of the member base.

It used to shuffle the whole approved pool on every request, so repeated anonymous
calls sampled every member a few rows at a time (main, 2026-12-16). The window is
now stable for a day and rotates on the calendar, which is the exposure the daily
curated strip already has.
"""
import os
import unittest

os.environ.setdefault("WA_TEST_FAST", "1")

import main as app_main  # noqa: E402


def _member(index: int):
    return {
        "tsap_id": f"MV{index:04d}",
        "approved_at": f"2026-12-{1 + (index % 20):02d}T10:00:00",
        "created_at": f"2026-11-{1 + (index % 20):02d}T10:00:00",
        "gender": "Bride" if index % 2 else "Groom",
        "age": 24 + (index % 10),
        "district": "Hyderabad",
        "state": "TS",
        "photo_status": "approved",
    }


class DailyTeaserWindowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pool = [_member(i) for i in range(40)]

    def test_ten_calls_in_a_row_return_the_same_rows(self) -> None:
        first = [row["tsap_id"] for row in app_main._daily_teaser_window(self.pool, 12, "2026-12-16")]
        self.assertEqual(len(first), 12)
        for _ in range(9):
            again = [row["tsap_id"] for row in app_main._daily_teaser_window(self.pool, 12, "2026-12-16")]
            self.assertEqual(again, first, "the strip changed between two calls on the same day")

    def test_the_window_is_capped_at_twelve_whatever_is_asked_for(self) -> None:
        self.assertEqual(len(app_main._daily_teaser_window(self.pool, 500, "2026-12-16")), 12)
        self.assertEqual(len(app_main._daily_teaser_window(self.pool, 0, "2026-12-16")), 1)

    def test_a_new_day_is_allowed_to_change_the_window(self) -> None:
        today = [row["tsap_id"] for row in app_main._daily_teaser_window(self.pool, 12, "2026-12-16")]
        tomorrow = [row["tsap_id"] for row in app_main._daily_teaser_window(self.pool, 12, "2026-12-17")]
        self.assertNotEqual(today, tomorrow, "the window never rotates, so the same twelve are exposed forever")

    def test_walking_the_days_does_not_return_the_whole_base_at_once(self) -> None:
        seen = set()
        for day in range(1, 6):
            seen.update(row["tsap_id"] for row in app_main._daily_teaser_window(self.pool, 12, f"2026-12-{day:02d}"))
        self.assertLessEqual(len(seen), 12 * 5)
        self.assertGreater(len(seen), 12, "the rotation should move the window, not repeat it")

    def test_an_empty_pool_returns_nothing(self) -> None:
        self.assertEqual(app_main._daily_teaser_window([], 12, "2026-12-16"), [])


if __name__ == "__main__":
    unittest.main()

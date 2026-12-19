"""The Telugu community label map holds one answer per community.

Two keys were declared twice in channel_content.CASTE_TELUGU and Python keeps the
last one silently, so the file carried two spellings for the same community and
nothing said which one it meant - one pair differing by a halant, the other by being
two names joined with a bullet. Both were found by counting, which means the next one
would be found the same way or not at all, so this reads the source rather than the
parsed dict: a dict cannot see its own duplicates.

Run: python backend/test_caste_label_map.py
"""
from __future__ import annotations

import re
import sys
import unittest
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

SOURCE = (BACKEND_DIR / "channel_content.py").read_text(encoding="utf-8")


def map_body() -> str:
    start = SOURCE.index("CASTE_TELUGU: Dict[str, str] = {")
    return SOURCE[start:].split("\n}", 1)[0]


class CasteLabelMapTests(unittest.TestCase):
    def test_no_community_is_declared_twice(self) -> None:
        keys = re.findall(r'"([^"]+)"\s*:', map_body())
        duplicates = sorted(k for k, n in Counter(keys).items() if n > 1)
        self.assertEqual(duplicates, [],
                         "declared more than once in CASTE_TELUGU: %s" % duplicates)

    def test_the_two_collapsed_pairs_still_answer_what_is_live(self) -> None:
        """The collapse kept the live value; this pins it so an edit cannot move a card."""
        import channel_content as C
        self.assertEqual(C.CASTE_TELUGU["goud"], "గౌడ")
        self.assertEqual(C.CASTE_TELUGU["mudiraj"], "ముదిరాజ • తెనుగొల్ల")

    def test_the_map_is_not_empty_and_every_label_is_telugu(self) -> None:
        import channel_content as C
        self.assertGreaterEqual(len(C.CASTE_TELUGU), 50)
        telugu = re.compile(r"[\u0C00-\u0C7F]")
        for key, value in C.CASTE_TELUGU.items():
            self.assertTrue(telugu.search(value), "%s has no Telugu label: %r" % (key, value))


if __name__ == "__main__":
    unittest.main(verbosity=2)

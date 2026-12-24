"""Every place that prints a height passes the language, so a Telugu page reads Telugu units.

heightLabel used to return "5 ft 6 in (168 cm)" and nothing could ask it for anything else, so every
Telugu page printed English unit words. The register page passes the language now; this test is the
sweep that carries the same one word to the other eight call sites, and it fails while any caller
still takes the English default.

A height is the one field a member reads to check a number rather than a word, which is why the unit
words are held to the same standard as the labels.

Run: python backend/test_height_units.py
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "src"
DEFINITION = "export function heightLabel"
CALL = re.compile(r"heightLabel\(([^()]*(?:\([^()]*\)[^()]*)*)\)")


class EveryHeightCallSitePassesTheLanguage(unittest.TestCase):
    def _call_sites(self) -> list[tuple[Path, int, str]]:
        found = []
        for path in sorted(FRONTEND.rglob("*.tsx")) + sorted(FRONTEND.rglob("*.ts")):
            text = path.read_text(encoding="utf-8")
            for line_no, line in enumerate(text.splitlines(), 1):
                if DEFINITION in line:
                    continue
                for match in CALL.finditer(line):
                    found.append((path, line_no, match.group(1).strip()))
        return found

    def test_no_call_site_takes_the_english_default(self) -> None:
        offenders = [
            "%s:%d heightLabel(%s)" % (path.relative_to(FRONTEND), line_no, args)
            for path, line_no, args in self._call_sites()
            if not re.search(r",\s*te\s*$", args)
        ]
        self.assertEqual(offenders, [],
                         "call sites that print English units on a Telugu page: %s" % offenders)

    def test_there_are_call_sites_to_check(self) -> None:
        """A sweep that finds nothing is a sweep that proves nothing."""
        self.assertGreaterEqual(len(self._call_sites()), 10,
                                "the call sites disappeared; this test is no longer sweeping anything")

    def test_the_helper_can_say_it_in_telugu(self) -> None:
        data = (FRONTEND / "lib" / "telugu-data.ts").read_text(encoding="utf-8")
        self.assertRegex(data, r"export function heightLabel\(h: string, te = false\): string")
        for word in ("అడుగులు", "అంగుళాలు", "సెం.మీ"):
            self.assertIn(word, data, "heightLabel has no Telugu unit word %r" % word)


if __name__ == "__main__":
    unittest.main(verbosity=2)

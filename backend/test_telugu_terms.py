"""The vocabulary decisions are a file, and this is what holds the code to it.

docs/telugu-term-decisions.json is the source of truth for the words this site has
decided. It is not documentation of a decision taken somewhere else: the browser spec
that checks the rendered pages reads its banned list from this file, and this test fails
when the frontend carries a word the file bans, or when a word the file says was replaced
comes back.

WHY A FILE AND NOT A LIST IN EACH TEST: on 23 December a pull request carried a term
table that existed nowhere on main, and a reader treated it as the standard. A list that
lives inside the change that depends on it is a proposal, not a source of truth. The
vocabulary was being enforced by a hardcoded array in one Playwright spec and by nothing
else, so a term banned there was free everywhere the spec did not render.

WHAT THIS DOES NOT DO: it does not know whether a word is good Telugu. It knows which
words were decided against, and it knows the file that says so.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = ROOT / "docs" / "telugu-term-decisions.json"
FRONTEND = ROOT / "frontend" / "src"

#: Words that contain a banned term without being it. పరిశోధన is research, not search.
NOT_THE_TERM = {
    "శోధన": ("పరిశోధన",),
}

LINE_COMMENT = re.compile(r"//[^\n]*")
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


def decisions() -> dict:
    return json.loads(DECISIONS.read_text(encoding="utf-8"))


def source_text(path: Path) -> str:
    """The file with its comments removed: a banned word in a comment harms nobody."""
    text = path.read_text(encoding="utf-8")
    return BLOCK_COMMENT.sub("", LINE_COMMENT.sub("", text))


def frontend_files():
    for path in FRONTEND.rglob("*"):
        if path.suffix in (".ts", ".tsx") and path.is_file():
            yield path


class TeluguTermTests(unittest.TestCase):
    def test_the_decisions_file_has_the_shape_the_checkers_read(self) -> None:
        data = decisions()
        for key in ("rules", "terms", "banned_telugu", "updated"):
            self.assertIn(key, data, "docs/telugu-term-decisions.json has no %r" % key)
        self.assertGreaterEqual(len(data["banned_telugu"]), 1)
        for term in data["banned_telugu"]:
            self.assertIsInstance(term, str)
            self.assertTrue(term.strip(), "an empty banned term bans everything")

    def test_no_banned_term_appears_in_the_frontend(self) -> None:
        """The check the hardcoded array could not make: everywhere, not three pages."""
        banned = decisions()["banned_telugu"]
        failures = []
        for path in frontend_files():
            text = source_text(path)
            for term in banned:
                if term not in text:
                    continue
                stripped = text
                for allowed in NOT_THE_TERM.get(term, ()):
                    stripped = stripped.replace(allowed, "")
                if term in stripped:
                    failures.append("%s carries %r" % (path.relative_to(ROOT), term))
        self.assertEqual(failures, [], "\n".join(failures))

    def test_a_replaced_word_stays_replaced(self) -> None:
        """The count in the file is the claim; the frontend is the evidence."""
        for term in decisions()["terms"]:
            replaced = term.get("replaces")
            if not replaced:
                continue
            # "వెతుకుడు and its inflections" -> the stem to look for.
            stem = replaced.split(" and ")[0].strip()
            hits = [str(p.relative_to(ROOT)) for p in frontend_files() if stem in source_text(p)]
            self.assertEqual(hits, [], "%r was replaced by %r and is back in: %s"
                             % (stem, term["decision"], hits))

    def test_the_browser_spec_reads_this_file_rather_than_its_own_list(self) -> None:
        """A second hardcoded list is how the two drift apart again."""
        spec = ROOT / "frontend" / "tests" / "te-vocabulary-surfaces.spec.ts"
        text = spec.read_text(encoding="utf-8")
        self.assertIn("telugu-term-decisions.json", text,
                      "the vocabulary spec no longer reads the decisions file")
        self.assertNotIn("const GONE = [/", text,
                         "the vocabulary spec is back to a hardcoded banned list")


if __name__ == "__main__":
    unittest.main(verbosity=2)

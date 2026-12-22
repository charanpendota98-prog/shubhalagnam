#!/usr/bin/env python3
"""Fail when a copy change leaves a test pinning the wording it removed.

A copy patch is a patch that changes what a page renders, and the tests that render
that page are part of the patch. Twice in one night a Telugu string was improved and
a suite still expected the old words: once as a Playwright locator, once as a matrix
grep. Both went red in CI, which is the expensive place to find out.

This finds those pins before the patch leaves. It diffs the changed copy-bearing files
against the merge base, takes the quoted strings that are genuinely GONE, and greps
every spec and matrix script for them.

What "genuinely gone" means, and why it is not simply "appears on a removed line":
a string counts as removed only when it is present in a removed line AND absent from
both the added lines and the file's current text. Without that filter the first
version of this tool reported 45 hits, nearly all of them the common word ప్రొఫైల్ and
reason codes like TOO_BRIGHT that the patch never touched. A tool that cries wolf gets
switched off, and reporting 45 pins when the truth was zero is worse than not sweeping
at all.

Both halves of the comparison have to be right: git runs against the repository root,
because pathspecs are repo-relative and a run from frontend/ matched nothing, and a
removed sentence is also searched clause by clause, because a spec often pins one clause
of it.

The base is the merge base, not main's tip: a patch cut from an old base must not
report pins for strings main already changed, because those are not this patch's.

Usage:
    python3 scripts/copy-string-sweep.py                 # merge base vs HEAD
    python3 scripts/copy-string-sweep.py --base <rev> [--files a b c]
Exit status: 0 clean (or skipped with a loud reason), 1 pins found.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

COPY_SUFFIXES = (".py", ".ts", ".tsx")
# Directories whose files render copy. Tests are never sources of copy.
COPY_PREFIXES = ("backend/", "frontend/src/")
TEST_PREFIXES = ("backend/tests/", "frontend/tests/")
MIN_STRING = 10

# A removed string is not always copy. The /requests page stopped calling
# '/api/wa/status' and nine test files still name that endpoint, because they call it
# and assert its payload - a path that a page stopped using is a coincidence between
# the change and the tests, not copy anyone pinned. Eight of the nine pins reported on
# the WhatsApp patch were exactly that. So a URL or an absolute path is not copy, and
# the pin match skips it.
#
# The shape is deliberately narrow. A copy string that merely CONTAINS a slash is not
# path-shaped: it has a space, or letters outside the path alphabet, or it does not
# start with a slash. Excluding real copy would be a silent hole in the one check that
# exists to stop silent holes, so both directions have a test.
PATH_SHAPED = re.compile(r"^(?:https?://\S+|/[A-Za-z0-9._~%\-/{}\[\]=&?]*)$")


def is_path_shaped(text: str) -> bool:
    """True for a URL or an absolute path, and only for those."""
    return bool(PATH_SHAPED.match(text))


ROOT: Path | None = None


def _git(args: list[str], cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False).stdout


def git(*args: str) -> str:
    """Every git call runs against the repository root.

    Pathspecs are repo-relative. Running them from a subdirectory - which is what
    `npm run check:copy-pins` does, from frontend/ - matched nothing, so the diff came
    back empty and the sweep reported a clean result after examining no strings at all.
    That is the failure mode this whole tool exists to prevent, so the cwd is pinned
    here rather than left to the caller.
    """
    return _git(list(args), cwd=ROOT)


def repo_root() -> Path:
    out = _git(["rev-parse", "--show-toplevel"]).strip()
    return Path(out) if out else Path.cwd()


def resolve_base(explicit: str | None) -> str | None:
    """The merge base with the branch this work targets, never its tip."""
    candidates = []
    if explicit:
        candidates.append(explicit)
    base_ref = os.environ.get("GITHUB_BASE_REF", "").strip()
    if base_ref:
        candidates.append(f"origin/{base_ref}")
        candidates.append(base_ref)
    candidates.extend(["origin/main", "origin/master", "main", "master"])
    for ref in candidates:
        if not git("rev-parse", "--verify", "--quiet", ref).strip():
            continue
        merge_base = git("merge-base", ref, "HEAD").strip()
        if merge_base:
            return merge_base
    return None


def changed_copy_files(base: str) -> list[str]:
    # base against the working tree, not base...HEAD: a patch that has not been
    # committed yet is exactly the patch that most needs the sweep.
    out = git("diff", "--name-only", base)
    files = []
    for line in out.splitlines():
        path = line.strip()
        if not path or not path.endswith(COPY_SUFFIXES):
            continue
        if not path.startswith(COPY_PREFIXES) or path.startswith(TEST_PREFIXES):
            continue
        files.append(path)
    return files


# A spec often pins one clause of a sentence rather than the whole literal: the
# te-vocabulary spec asserted "రివ్యూ చేసే వరకు ఏదీ publish కాదు" while the page string
# carried a second clause in front of it. Comparing whole literals missed that, so a
# removed string is also searched clause by clause.
CLAUSE_SPLIT = re.compile(r"[;.,!?\u2014\n]")


def fragments(text: str) -> list[str]:
    return [part.strip() for part in CLAUSE_SPLIT.split(text) if len(part.strip()) >= MIN_STRING]


# A run of text between two quotes is not automatically copy: the same regex also
# matches the code BETWEEN two literals on one line, so `querySelector("h2")?.textContent
# || ""` yielded the "string" `)?.textContent || ` and every spec containing that idiom
# was reported as pinning a removed sentence. Real copy does not carry code operators,
# so a candidate that does is dropped here rather than at the reporting end.
# A run of text between two quotes is not automatically copy. Two bugs came from
# pairing quotes with a single regex over a raw line: it matched the CODE between two
# literals (`querySelector("h2")?.textContent || ""` yielded `)?.textContent || `, so
# seven specs were reported as pinning a sentence they never mention), and where a line
# carried another quoted attribute first, the pairing shifted and a real Telugu sentence
# was not extracted at all - a false negative, which is the worse of the two.
# This scans a line left to right, honouring backslash escapes, so the first quote opens
# and the next closes. A candidate that still reads like code is dropped.
CODE_SHAPED = re.compile(r"\|\||\?\?|\?\.|=>|&&|===|!==|==|!=")


def _quoted_on_line(line: str) -> list[str]:
    out: list[str] = []
    current: list[str] | None = None
    escaped = False
    for ch in line:
        if current is None:
            if ch == '"':
                current = []
            continue
        if escaped:
            current.append(ch)
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == '"':
            out.append("".join(current))
            current = None
            continue
        current.append(ch)
    return out


def quoted_strings(lines: list[str]) -> set[str]:
    found = set()
    for line in lines:
        for text in _quoted_on_line(line):
            if len(text) < MIN_STRING or "\\" in text or CODE_SHAPED.search(text):
                continue
            found.add(text)
    return found


COMMENT_PREFIXES = ("//", "#", "*", "/*", "*/", "--", "<!--")


def without_comments(text: str) -> str:
    """The file's code and copy, without comment lines.

    A sentence that survives only in a comment is not copy a reader can see, so naming
    that file as evidence would be a false reassurance. Comments are dropped before the
    survival search for that reason.
    """
    return "\n".join(line for line in text.splitlines()
                     if not line.strip().startswith(COMMENT_PREFIXES))

def removed_strings(root: Path, base: str, files: list[str]) -> tuple[list[str], list[str], int, dict[str, str]]:
    diff = git("diff", base, "--", *files)
    removed: list[str] = []
    added: list[str] = []
    for line in diff.splitlines():
        if line.startswith(("---", "+++")):
            continue
        if line.startswith("-"):
            removed.extend(quoted_strings([line]))
        elif line.startswith("+"):
            added.extend(quoted_strings([line]))
    current = ""
    for path in files:
        try:
            current += (root / path).read_text()
        except OSError:
            continue
    # The filter described in the docstring: gone means gone from the new tree too.
    # It applies to clauses exactly as it applies to whole strings - a clause that is
    # still on the page was never removed, and reporting it would flag every spec that
    # mentions a common word like పాస్‌వర్డ్.
    added_set = set(added)
    survivors: dict[str, str] = {}

    def where_still(text: str) -> str | None:
        """The first file that still contains the string: the change, then the source.

        This is evidence, not a verdict: a sentence extracted from a member-facing page
        into a shared component still reaches a member, and a pin on it is valid; the same
        sentence moved into an admin-only file does not. The sweep cannot tell those apart,
        so it names the file and leaves the judgement to the reader.
        """
        for rel in files:
            try:
                if text in without_comments((root / rel).read_text()):
                    return rel
            except OSError:
                continue
        for path in source_files(root, set(files)):
            try:
                if text in without_comments(path.read_text()):
                    return str(path.relative_to(root))
            except OSError:
                continue
        return None

    def gone(text: str) -> bool:
        if text in added_set or text in current:
            # Rewritten in place, or present in the change: not a removal. Record where it
            # survives so the run can name it if a test still expects it.
            where = where_still(text)
            if where:
                survivors[text] = where
            return False
        # A string that still exists somewhere in the source was moved, not removed.
        where = where_still(text)
        if where:
            survivors[text] = where
            return False
        return True

    whole_all = sorted(s for s in set(removed) if gone(s))
    # A path-shaped string is dropped BEFORE its clauses are derived, not after. A URL
    # with a query string splits into '/api/x' and 'scope=admin' on the '?', and the
    # second fragment is not path-shaped on its own: filtering after the split would
    # report half a URL as a pinned sentence, which is the same false positive wearing
    # a smaller coat.
    whole = [text for text in whole_all if not is_path_shaped(text)]
    skipped = len(whole_all) - len(whole)
    clauses = set()
    for text in whole:
        for part in fragments(text):
            if part not in set(whole) and gone(part):
                clauses.add(part)
    return whole, sorted(c for c in clauses if not is_path_shaped(c)), skipped, survivors


def test_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for pattern in ("frontend/tests/**/*.ts", "backend/tests/*.py", "backend/test_*.py"):
        found.extend(p for p in root.glob(pattern) if p.is_file())
    return found


def source_files(root: Path, exclude: set[str]) -> list[Path]:
    """Every copy-bearing source file except the ones this change already read.

    A string that left one file and arrived in another was not removed from the site.
    The sweep used to judge "gone" against the changed files alone, so an extraction -
    moving a sentence out of a page into a shared component - read as a deletion, and
    every spec still asserting that sentence was reported as a pin.
    """
    found: list[Path] = []
    for prefix in COPY_PREFIXES:
        base = root / prefix
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix not in COPY_SUFFIXES:
                continue
            rel = str(path.relative_to(root))
            if rel in exclude or rel.startswith(TEST_PREFIXES):
                continue
            found.append(path)
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="Find tests pinning copy this change removed.")
    parser.add_argument("--base", help="base revision; defaults to the merge base with the target branch")
    parser.add_argument("--files", nargs="*", help="copy-bearing files; defaults to every changed one")
    parser.add_argument("--require-base", action="store_true",
                        help="treat an unresolvable base as a failure, not a skip: a gate must not "
                             "report clean when it compared nothing")
    args = parser.parse_args()

    global ROOT
    ROOT = repo_root()
    root = ROOT
    base = resolve_base(args.base)
    if not base:
        # Loud, and not a pass: nothing was checked. CI with a base ref never lands here.
        print("SKIPPED copy-string-sweep: no merge base could be resolved, so nothing was checked.")
        if args.require_base:
            print("FAILED copy-string-sweep: --require-base was set, so an unresolvable base is a "
                  "failure rather than a pass.")
            return 2
        return 0

    files = args.files or changed_copy_files(base)
    if not files:
        print(f"copy-string-sweep: no copy-bearing files changed against {base[:12]}; nothing to sweep.")
        return 0

    gone, clauses, skipped, survivors = removed_strings(root, base, files)
    needles: list[tuple[str, bool]] = [(text, False) for text in gone] + [(part, True) for part in clauses]
    tests = test_files(root)
    hits = 0
    for text, is_fragment in needles:
        for path in tests:
            try:
                if text in path.read_text():
                    hits += 1
                    kind = " (one clause of a longer sentence)" if is_fragment else ""
                    print(f"PINNED: {text[:70]!r}{kind} still expected by {path.relative_to(root)}")
            except OSError:
                continue
    skipped_note = f", {skipped} path-shaped string(s) skipped as not copy" if skipped else ""
    # Named, not suppressed: a string a test still expects, that this change did not
    # remove from the site, is reported with the file that still carries it. The reader
    # decides whether the pin still asserts something a member sees; the sweep does not
    # pretend to know, and it does not stay quiet either.
    moved = {text: where for text, where in survivors.items()
             if any(text in path.read_text(errors="ignore") for path in tests)}
    for text, where in sorted(moved.items()):
        print(f"MOVED: {text[:70]!r} left a changed file and is still in {where} - "
              f"not counted as a removal, so any pin naming it may still be valid")
    print(f"copy-string-sweep: {len(files)} file(s), {len(gone)} removed string(s), "
          f"{len(moved)} moved string(s), "
          f"{len(clauses)} removed clause(s){skipped_note}, {len(tests)} test file(s) scanned, "
          f"{hits} pin(s)")
    if hits:
        print("Update the assertion to accept the old and new wording, or stop pinning copy and "
              "find the control by a stable handle. Do not loosen the check.")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())

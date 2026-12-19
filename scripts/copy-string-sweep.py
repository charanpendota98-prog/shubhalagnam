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


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False).stdout


def repo_root() -> Path:
    out = git("rev-parse", "--show-toplevel").strip()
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


def quoted_strings(lines: list[str]) -> set[str]:
    found = set()
    for line in lines:
        for match in re.finditer(r'"([^"\\]{%d,})"' % MIN_STRING, line):
            found.add(match.group(1))
    return found


def removed_strings(root: Path, base: str, files: list[str]) -> list[str]:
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
    return sorted(s for s in set(removed) if s not in set(added) and s not in current)


def test_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for pattern in ("frontend/tests/**/*.ts", "backend/tests/*.py", "backend/test_*.py"):
        found.extend(p for p in root.glob(pattern) if p.is_file())
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="Find tests pinning copy this change removed.")
    parser.add_argument("--base", help="base revision; defaults to the merge base with the target branch")
    parser.add_argument("--files", nargs="*", help="copy-bearing files; defaults to every changed one")
    args = parser.parse_args()

    root = repo_root()
    base = resolve_base(args.base)
    if not base:
        # Loud, and not a pass: nothing was checked. CI with a base ref never lands here.
        print("SKIPPED copy-string-sweep: no merge base could be resolved, so nothing was checked.")
        return 0

    files = args.files or changed_copy_files(base)
    if not files:
        print(f"copy-string-sweep: no copy-bearing files changed against {base[:12]}; nothing to sweep.")
        return 0

    gone = removed_strings(root, base, files)
    tests = test_files(root)
    hits = 0
    for text in gone:
        for path in tests:
            try:
                if text in path.read_text():
                    hits += 1
                    print(f"PINNED: {text[:70]!r} still expected by {path.relative_to(root)}")
            except OSError:
                continue
    print(f"copy-string-sweep: {len(files)} file(s), {len(gone)} removed string(s), "
          f"{len(tests)} test file(s) scanned, {hits} pin(s)")
    if hits:
        print("Update the assertion to accept the old and new wording, or stop pinning copy and "
              "find the control by a stable handle. Do not loosen the check.")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())

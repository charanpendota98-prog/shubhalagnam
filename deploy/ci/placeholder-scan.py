#!/usr/bin/env python3
"""Fail when a prerendered page carries the loading placeholder.

On 2026-12-19 the box built with BACKEND_URL pointing at a port that did not exist yet, the
prerender fetches failed, and "Load అవుతుంది" was baked into /safety and /en/safety in the
first HTML. A guard that only requires BACKEND_URL to be set passes that build, so this
reads the built pages themselves.

It is deliberately independent of the backend wait: even when the backend answered, a page
that carries the placeholder fails the job.

Usage:
  placeholder-scan.py <dir-with-prerendered-html>
  placeholder-scan.py --self-test
"""
from __future__ import annotations

import glob
import os
import shutil
import sys
import tempfile

NEEDLE = "Load అవుతుంది"


def scan(root: str) -> tuple[list[str], list[str]]:
    files = sorted(glob.glob(os.path.join(root, "**", "*.html"), recursive=True))
    hits = []
    for path in files:
        with open(path, encoding="utf-8", errors="replace") as fh:
            if NEEDLE in fh.read():
                hits.append(path)
    return files, hits


def self_test() -> int:
    root = tempfile.mkdtemp(prefix="placeholder-selftest-")
    try:
        good = os.path.join(root, "good")
        os.makedirs(good)
        with open(os.path.join(good, "safety.html"), "w", encoding="utf-8") as fh:
            fh.write("<html><body>tips</body></html>")
        files, hits = scan(good)
        if not files or hits:
            print("SELF-TEST FAILED: a clean page was reported as carrying the placeholder")
            return 1
        print("SELF-TEST: a clean page -> passes, as it must")

        bad = os.path.join(root, "bad")
        os.makedirs(bad)
        with open(os.path.join(bad, "safety.html"), "w", encoding="utf-8") as fh:
            fh.write("<html><body>%s</body></html>" % NEEDLE)
        files, hits = scan(bad)
        if not hits or not any("safety.html" in h for h in hits):
            print("SELF-TEST FAILED: a page carrying the placeholder was not reported")
            return 1
        print("SELF-TEST: a page carrying the placeholder -> fails and names it, as it must")

        empty = os.path.join(root, "empty")
        os.makedirs(empty)
        files, hits = scan(empty)
        if files:
            print("SELF-TEST FAILED: an empty tree reported pages")
            return 1
        print("SELF-TEST: no prerendered pages at all -> reports zero pages, which the caller treats as a failure")
        print("SELF-TEST PASS")
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] == "--self-test":
        return self_test()
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 64
    files, hits = scan(argv[1])
    print("prerendered html files scanned: %d" % len(files))
    if not files:
        print("::error::no prerendered HTML found - the build prerendered nothing, which is itself a failure")
        return 1
    if hits:
        print("PLACEHOLDER FOUND in %d page(s):" % len(hits))
        for path in hits:
            print("  " + path)
        return 1
    print("PLACEHOLDER_ABSENT_IN_ALL_PAGES")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

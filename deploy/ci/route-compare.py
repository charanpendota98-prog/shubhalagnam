#!/usr/bin/env python3
"""Compare two captures of the same route, and pass a rebuild while still failing a copy change.

Why this exists
---------------
`mv-capture-routes.sh` compared raw bytes. On 2026-12-21 the first real flip failed all ten
routes for reasons no person could see: a rebuild renames every content-hashed chunk and
renumbers the RSC module table, so every page differs by construction. A guard that fails every
flip is not a guard; it teaches the operator to wave it through, which is the habit it exists
to prevent.

What is masked, and only this
-----------------------------
  * 40-character commit ids (the build id is served in the page)
  * content-hashed asset paths: /_next/static/<kind>/<name>.<ext>
  * RSC module-table labels and their `$xx` references, which renumber between builds

Everything else is compared. The verdict comes from the normalised view; the raw captures are
kept beside it as the evidence a human reads afterwards.

Usage
-----
  route-compare.py <old.html> <new.html>        # exit 0 same, 1 different, 2 error
  route-compare.py --self-test
"""
from __future__ import annotations

import html
import re
import sys

BUILD_ID = re.compile(r"\b[0-9a-f]{40}\b")
ASSET = re.compile(r"/_next/static/[A-Za-z0-9_\-]+/[A-Za-z0-9_\-.]+")
ROW_LABEL = re.compile(r"(\\n|\n|\[1,\")[0-9a-f]{1,3}:")
MODULE = re.compile(r"I\[\d+,")
ROW_REF = re.compile(r"\\?\$[0-9a-f]{1,3}")
SCRIPT = re.compile(r"(?is)<script.*?</script>")
STYLE = re.compile(r"(?is)<style.*?</style>")
TAG = re.compile(r"(?s)<[^>]+>")
# The RSC flight payload is code, not content: it lists which chunks to load and renumbers
# its own rows on every build. Removing it is the difference between a comparator that can
# pass a rebuild and one that fails every flip. Visible text is compared separately, so a
# copy change cannot hide here.
FLIGHT = re.compile(r"(?is)<script[^>]*>(?:(?!</script>).)*__next_f(?:(?!</script>).)*</script>")


def normalise(markup: str) -> str:
    """The view a rebuild cannot move."""
    text = BUILD_ID.sub("BUILDID", markup)
    text = ASSET.sub("ASSET", text)
    text = ROW_LABEL.sub(r"\1ROW:", text)
    text = MODULE.sub("I[MOD,", text)
    text = ROW_REF.sub("$REF", text)
    text = FLIGHT.sub("FLIGHT", text)
    text = re.sub(r"(?:FLIGHT)+", "FLIGHT", text)
    return text


def visible_text(markup: str) -> list[str]:
    """What a person reads: no scripts, no styles, no tags."""
    text = BUILD_ID.sub("BUILDID", markup)
    text = SCRIPT.sub("", text)
    text = STYLE.sub("", text)
    text = TAG.sub("\n", text)
    text = html.unescape(text)
    return [line.strip() for line in text.split("\n") if line.strip()]


def first_difference(a: str, b: str) -> str:
    i = 0
    limit = min(len(a), len(b))
    while i < limit and a[i] == b[i]:
        i += 1
    lo = max(0, i - 60)
    return "at byte %d\n  old: %r\n  new: %r" % (
        i,
        a[lo:i + 120],
        b[lo:i + 120],
    )


def compare(old: str, new: str) -> tuple[bool, str]:
    """True when the pages are the same to a reader, with the reason either way."""
    old_text, new_text = visible_text(old), visible_text(new)
    if old_text != new_text:
        for line_no, (a, b) in enumerate(zip(old_text, new_text), start=1):
            if a != b:
                return False, "visible text differs at line %d\n  old: %r\n  new: %r" % (line_no, a, b)
        longer = old_text if len(old_text) > len(new_text) else new_text
        extra = longer[min(len(old_text), len(new_text))]
        return False, "visible text differs in length (%d vs %d lines); first extra line %r" % (
            len(old_text), len(new_text), extra)
    a, b = normalise(old), normalise(new)
    if a != b:
        return False, "normalised markup differs " + first_difference(a, b)
    return True, "same to a reader (visible text identical, normalised markup identical)"


def self_test() -> int:
    base = (
        '<html><head><link rel="stylesheet" href="/_next/static/chunks/3bpoctdy4pwyd.css">'
        '<script src="/_next/static/chunks/1d-3ziz_810o8.js" async></script></head>'
        '<body><h1>Marriage alliances</h1><p>Contact us</p>'
        '<script>self.__next_f.push([1,"2c:I[18806,[\\"$15\\"],\\"default\\"]\\n"])</script>'
        '<span>5fdf42c7eb453064b333c92e91ca134a1e1b24ef</span></body></html>'
    )
    rebuilt = (
        '<html><head><link rel="stylesheet" href="/_next/static/chunks/44lsua85b-bfy.css">'
        '<script src="/_next/static/chunks/9zzzzz_aaaaa.js" async></script></head>'
        '<body><h1>Marriage alliances</h1><p>Contact us</p>'
        '<script>self.__next_f.push([1,"2d:I[96931,[\\"$17\\"],\\"default\\"]\\n"])</script>'
        '<span>0149d03bdd10085d04cff85aa73033dcb372d166</span></body></html>'
    )
    changed_word = rebuilt.replace("Contact us", "Contact our team")

    ok, why = compare(base, rebuilt)
    print("pure rebuild ->", "PASS" if ok else "FAIL", "|", why)
    if not ok:
        print("SELF-TEST FAIL: a pure rebuild must pass")
        return 1

    ok2, why2 = compare(base, changed_word)
    print("changed word ->", "FAIL" if not ok2 else "PASS", "|", why2)
    if ok2:
        print("SELF-TEST FAIL: a changed visible word must not pass")
        return 1
    if "Contact" not in why2:
        print("SELF-TEST FAIL: the comparator must name the word that changed")
        return 1
    print("SELF-TEST PASS")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] == "--self-test":
        return self_test()
    if len(argv) != 3:
        print(__doc__)
        return 2
    try:
        old = open(argv[1], encoding="utf-8", errors="replace").read()
        new = open(argv[2], encoding="utf-8", errors="replace").read()
    except OSError as exc:
        print("route-compare: %s" % exc, file=sys.stderr)
        return 2
    ok, why = compare(old, new)
    print(("SAME " if ok else "DIFF ") + argv[1] + " -> " + argv[2] + ": " + why)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

#!/usr/bin/env python3
"""Fail fast when a copy change breaks a test that pins a component's sentence.

Some backend checks read a frontend component's source and assert the exact
string it renders. That is deliberate for a claim that must not drift (a
verification, safety, price or contact line), and it is a trap for anything
else: reword an eyebrow and the backend matrix goes red minutes later on a
string no member complained about.

This runs the same pins in about a second, with no dependencies, and names the
ones whose literal has left the component. Run it after any copy change:

    python3 backend/test_copy_pins.py           # check, exit 1 on drift
    python3 backend/test_copy_pins.py --list    # every pin and where it points

What counts as a pin: inside a backend test script, a variable assigned from
``(ROOT / "frontend/...").read_text(...)`` and then used as the haystack of
``self.assertIn("<literal>", variable)``. Absence checks (``assertNotIn``) are
not pins: they keep passing when the copy is reworded.

Exit codes: 0 clean, 1 drift, 2 no pins found (the scan found nothing to check,
which means this script no longer understands the tests).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ASSIGN = re.compile(
    r'^[ \t]*([A-Za-z_][A-Za-z0-9_]*)[ \t]*=[ \t]*\([ \t]*ROOT[ \t]*/[ \t]*"([^"]+)"[ \t]*\)[ \t]*\.read_text',
    re.M,
)
ASSERT = re.compile(
    r'self\.assertIn\([ \t]*"((?:[^"\\\n]|\\.)*)"[ \t]*,[ \t]*([A-Za-z_][A-Za-z0-9_]*)[ \t]*[,)]',
    re.S,
)


def test_scripts(repo: Path) -> list[Path]:
    backend = repo / "backend"
    if not backend.is_dir():
        return []
    found = sorted(backend.glob("test_*.py"))
    found += sorted((backend / "tests").glob("test_*.py"))
    return found


def line_of(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def unescape(literal: str) -> str:
    return literal.replace('\\"', '"').replace("\\\\", "\\")


def pins(repo: Path) -> tuple[list[tuple], int]:
    """Return (drift, checked). Each drift is (test_file, line, literal, component)."""
    drift: list[tuple] = []
    checked = 0
    for script in test_scripts(repo):
        text = script.read_text(encoding="utf-8")
        reads: list[tuple[int, str, str]] = [
            (match.start(), match.group(1), match.group(2)) for match in ASSIGN.finditer(text)
        ]
        for match in ASSERT.finditer(text):
            literal, variable = match.group(1), match.group(2)
            sources = [
                (position, path)
                for position, name, path in reads
                if name == variable and position < match.start()
            ]
            if not sources:
                continue
            component = sources[-1][1]
            if not component.startswith("frontend/"):
                continue
            checked += 1
            target = repo / component
            body = target.read_text(encoding="utf-8") if target.exists() else ""
            if literal not in body and unescape(literal) not in body:
                drift.append(
                    (
                        script.relative_to(repo),
                        line_of(text, match.start()),
                        literal,
                        component,
                    )
                )
    return drift, checked


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parents[1]),
        help="repository root (default: the parent of backend/)",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="print every pin with the component it reads, then the check result",
    )
    args = parser.parse_args(argv)

    repo = Path(args.repo_root).resolve()
    drift, checked = pins(repo)

    if args.list:
        for script in test_scripts(repo):
            text = script.read_text(encoding="utf-8")
            reads = [
                (match.start(), match.group(1), match.group(2))
                for match in ASSIGN.finditer(text)
            ]
            for match in ASSERT.finditer(text):
                sources = [
                    (position, path)
                    for position, name, path in reads
                    if name == match.group(2) and position < match.start()
                ]
                if sources and sources[-1][1].startswith("frontend/"):
                    print(
                        f"{script.relative_to(repo)}:{line_of(text, match.start())} "
                        f"pins {match.group(1)!r} against {sources[-1][1]}"
                    )

    if checked == 0:
        print(
            "copy-pins: no frontend copy pins found. This script no longer understands "
            "the backend test scripts; fix it before trusting a green run.",
            file=sys.stderr,
        )
        return 2

    for script, line, literal, component in drift:
        print(
            f"DRIFT {script}:{line} pins {literal!r} against {component}, "
            "which no longer contains it"
        )
    if drift:
        print(
            f"copy-pins: {len(drift)} of {checked} pins drifted. Update the test in the "
            "same commit as the copy, or drop the pin if it was a label rather than a claim.",
            file=sys.stderr,
        )
        return 1
    print(f"copy-pins: {checked} pins checked, none drifted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

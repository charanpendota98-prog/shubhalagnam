"""Every surface name the code logs against must be a name someone chose.

The read log answers "who saw what, and where". Its rows carry a surface, and
until this test existed nothing enumerated the legal ones - so a scorer could
invent "score_match", write two phantom rows per comparison for a screen nobody
opened, and no test could object because there was no list to be wrong against.
That is not a typo class. A typo is caught by review; an invention is caught by
nothing.

So: profile_grants.KNOWN_SURFACES names every surface the code passes today, and
this test scans the source for surface="..." literals and fails on any name that
is not in the set. Adding a seventh surface is then a deliberate act - edit the
set in the same commit that passes the new name - and the failure IS the review.

Run: python3 test_read_log_surfaces.py
"""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import profile_grants as GRANTS

SURFACE_LITERAL = re.compile(r'surface\s*=\s*"([^"]+)"')


def _backend_root() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parent


def _scan() -> dict[str, list[str]]:
    """surface name -> the places it is passed, excluding test files."""
    found: dict[str, list[str]] = {}
    for path in _backend_root().rglob("*.py"):
        name = path.name
        if name.startswith("test_") or name.endswith("_test.py"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for surface in SURFACE_LITERAL.findall(line):
                found.setdefault(surface, []).append(
                    f"{path.relative_to(_backend_root())}:{number}")
    return found


def test_every_surface_the_code_passes_is_registered():
    found = _scan()
    assert found, "the scan found no surface literals at all; it is looking in the wrong place"
    unknown = {surface: where for surface, where in found.items() if surface not in GRANTS.KNOWN_SURFACES}
    assert not unknown, (
        "these surface names are passed to a visibility check or the read log but are not in "
        "profile_grants.KNOWN_SURFACES: "
        + "; ".join(f"{surface} at {', '.join(where[:3])}" for surface, where in sorted(unknown.items()))
    )


def test_the_registry_is_not_empty_and_has_no_duplicates():
    assert len(GRANTS.KNOWN_SURFACES) >= 10, "the registry shrank; a surface was removed without this test noticing"
    assert len(set(GRANTS.KNOWN_SURFACES)) == len(GRANTS.KNOWN_SURFACES)


def test_an_invented_name_is_actually_caught():
    """The guard must fail on the thing it exists for, not just pass on today's code.

    This is the check that makes the other two worth having: a scan that silently
    found nothing would pass both of them.
    """
    invented = "score_match"
    assert invented not in GRANTS.KNOWN_SURFACES, "the invented name is now legal; pick a different canary"
    probe = 'x = check(a, b, surface="' + invented + '")'
    assert SURFACE_LITERAL.findall(probe) == [invented], "the scanner cannot see a keyword surface argument"


def main() -> int:
    failures = 0
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {name}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"ERROR {name}: {type(exc).__name__}: {exc}")
    found = _scan()
    print(f"--- {len(found)} surface names in use, {len(GRANTS.KNOWN_SURFACES)} registered")
    print("all passed" if not failures else f"{failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

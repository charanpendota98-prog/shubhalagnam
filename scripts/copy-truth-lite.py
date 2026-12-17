#!/usr/bin/env python3
"""Run the copy-truth pins without importing the backend stack.

backend/test_copy_truth.py imports the app at module level, which pulls pydantic
and the data layer, so in a checkout without those installed its pinned-copy
assertions cannot run at all. The four things that matter are literal constants
in that file, and the assertions over them are file-text checks. This reads the
same constants out with ast and runs the same three loops, so the person
changing page copy can see a broken pin in about a tenth of a second instead of
after a CI cycle.

    python3 scripts/copy-truth-lite.py .

The real suite stays the authority. This mirrors three loops of it, not the
file, and it is deliberately not wired into `npm run test:static`: the frontend
chain is node, and CI already runs the real test in the backend job.

Why it exists: on 17 December a rewrite moved a page's description out of the
file the pin named, and the pin still passed while the promise it held was gone.
"""
import ast
import sys
from pathlib import Path

CONSTANTS = {"PAGE_OFFER_FILES", "PAGE_FORBIDDEN", "OUTBOUND_FORBIDDEN", "PINNED_OFFER_COPY"}


def constants(test_file: Path) -> dict:
    found = {}
    for node in ast.parse(test_file.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in CONSTANTS:
                try:
                    found[target.id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
    return found


def main(root: Path) -> int:
    found = constants(root / "backend" / "test_copy_truth.py")
    failures = []
    checks = 0
    for rel in found.get("PAGE_OFFER_FILES", {}):
        text = (root / rel).read_text(encoding="utf-8")
        for claim in found.get("PAGE_FORBIDDEN", ()):
            checks += 1
            if claim in text:
                failures.append(f"{rel}: forbidden claim present: {claim!r}")
    for rel, claims in found.get("OUTBOUND_FORBIDDEN", {}).items():
        text = (root / rel).read_text(encoding="utf-8")
        for claim in claims:
            checks += 1
            if claim in text:
                failures.append(f"{rel}: forbidden outbound claim present: {claim!r}")
    for rel, phrases in found.get("PINNED_OFFER_COPY", {}).items():
        text = (root / rel).read_text(encoding="utf-8")
        for phrase in phrases:
            checks += 1
            if phrase not in text:
                failures.append(f"{rel}: pinned phrase missing: {phrase!r}")
    print(
        f"{checks} checks across {len(found.get('PAGE_OFFER_FILES', {}))} page files, "
        f"{len(found.get('PINNED_OFFER_COPY', {}))} pinned files"
    )
    for failure in failures:
        print("  FAIL", failure)
    print("copy-truth-lite:", "FAIL" if failures else "PASS")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()))

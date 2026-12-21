"""Guard: no NEW naive timestamp is written into the backend.

The response-boundary middleware (timestamp_boundary.py) makes the wire correct,
but it cannot stop the next person writing `datetime.utcnow().isoformat()` into
the store. That value is then naive everywhere it is read inside the process, and
any consumer that parses it with `new Date()` in IST shows it 5h30m early - the
vendor kit expiry problem, one field at a time.

This guard freezes today's occurrences in a checked-in baseline and fails on any
NEW one, naming its file and line. The baseline is a deliberate debt record, not
an approval: the existing sites are not fixed here (mixing zoned and naive values
in one store is a bigger change than this), and the number is not allowed to grow.

What it deliberately does NOT fire on: `datetime.now(timezone.utc).isoformat()`
and any `isoformat()` whose result is given a zone (`+ "Z"`, `+ "+00:00"`). A
guard that fails on correct code gets switched off, so those are pinned by a
test of their own below.
"""
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
BASELINE = HERE / "timestamp_naive_baseline.txt"

# A naive UTC/local serialisation: no tz argument, no zone appended.
NAIVE_PATTERNS = (
    re.compile(r"utcnow\(\)\s*\.\s*isoformat\(\)"),
    re.compile(r"datetime\.now\(\)\s*\.\s*isoformat\(\)"),
    re.compile(r"utcnow\(\)\s*\.\s*strftime\("),
)
# Correct forms: must never match the patterns above.
SAFE_SAMPLES = (
    'datetime.now(timezone.utc).isoformat()',
    'datetime.now(timezone.utc).isoformat() + "Z"',
    'datetime.utcnow().isoformat() + "Z"',
)


def _is_naive(line: str) -> bool:
    if 'datetime.now(timezone.utc)' in line:
        return False
    if re.search(r'isoformat\(\)\s*\+\s*["\']', line):
        return False
    return any(pattern.search(line) for pattern in NAIVE_PATTERNS)


def scan(root=HERE):
    found = []
    for path in sorted(root.glob("*.py")):
        if path.name == pathlib.Path(__file__).name:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if _is_naive(line):
                found.append((path.name, number, line.strip()))
    return found


def load_baseline():
    if not BASELINE.exists():
        return set()
    rows = set()
    for line in BASELINE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, _, source = line.partition("\t")
        rows.add((name, source))
    return rows


def test_no_new_naive_timestamp_serialisation():
    baseline = load_baseline()
    new = [(f, n, s) for (f, n, s) in scan() if (f, s) not in baseline]
    assert not new, "new naive timestamp serialisation(s):\n" + "\n".join(
        "  %s:%d  %s" % (f, n, s) for (f, n, s) in new)


def test_the_guard_does_not_fire_on_a_zoned_serialisation():
    for sample in SAFE_SAMPLES:
        assert not _is_naive(sample), "guard would fail on correct code: %s" % sample


def test_the_guard_can_fail():
    # A guard that cannot fail is not a guard.
    assert _is_naive('"at": datetime.utcnow().isoformat(),')
    assert _is_naive('"at": datetime.now().isoformat(),')
    assert _is_naive('"at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S"),')


def test_no_zoned_serialisation_in_the_tree_is_flagged():
    """The other direction: real correct code in this tree must never match.

    The samples above are synthetic. This walks the actual files for the two
    zoned forms - an explicit UTC clock and an explicit zone appended - and
    asserts the matcher leaves every one of them alone, so the guard cannot be
    switched off because it cries wolf on code that is already right.
    """
    zoned = 0
    for path in sorted(HERE.glob("*.py")):
        if path.name == pathlib.Path(__file__).name:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "datetime.now(timezone.utc)" in line or re.search(r'isoformat\(\)\s*\+\s*["\']', line):
                assert not _is_naive(line), "%s:%d wrongly flagged: %s" % (path.name, number, line.strip())
                zoned += 1
    assert zoned > 0, "expected the tree to contain zoned serialisations to test against"

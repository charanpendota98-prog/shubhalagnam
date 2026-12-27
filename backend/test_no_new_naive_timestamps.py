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
from collections import Counter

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
    """{(file, source text): how many occurrences the freeze recorded}.

    The third column is a COUNT, and it is the whole point of this file. The
    baseline used to be a set of (file, source) pairs, so a second copy of a line
    that was already frozen matched the set and passed: the guard was green for
    four days while blind in eleven places covering seventeen occurrences. A row
    with no count (an older file) is read as one, which is what a set meant.
    """
    if not BASELINE.exists():
        return {}
    rows = {}
    for line in BASELINE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        name, source = parts[0], parts[1]
        count = int(parts[2]) if len(parts) > 2 and parts[2].strip().isdigit() else 1
        rows[(name, source)] = count
    return rows


def violations(scanned, baseline):
    """Rows whose occurrences in the tree exceed what the baseline froze.

    Pure so it can be tested with a fabricated scan: the proof that this guard
    catches a second copy of a frozen line is a unit test, not a temporary edit to
    a real module. Returns (file, source, frozen, found) sorted.
    """
    tree = Counter((f, s) for (f, _number, s) in scanned)
    return sorted(
        (f, s, baseline.get((f, s), 0), found)
        for (f, s), found in tree.items()
        if found > baseline.get((f, s), 0)
    )


def test_the_baseline_records_no_row_the_tree_has_left_behind():
    """A frozen row that matches nothing is a hole, not tidiness.

    The baseline is keyed by (file, source text), so a row whose line no longer exists in the tree
    still exempts that exact line if someone writes it again. Two rows were in that state when this
    check was added - `u["password_changed_at"] = datetime.utcnow().isoformat()` and
    `u["email_verified_at"] = ...` in main.py - so re-introducing either would have passed a guard
    written to stop exactly that. Removing them is the fix; this check is what keeps the record
    honest, because otherwise the baseline can only ever get looser.
    """
    baseline = load_baseline()
    present = {(name, source) for (name, _number, source) in scan()}
    stale = sorted(set(baseline) - present)
    assert not stale, "baseline rows that no longer match anything in the tree:\n" + "\n".join(
        "  %s\t%s" % (name, source) for (name, source) in stale)


def test_no_new_naive_timestamp_serialisation():
    baseline = load_baseline()
    new = violations(scan(), baseline)
    assert not new, "new naive timestamp serialisation(s):\n" + "\n".join(
        "  %s  %s  frozen %d, found %d" % (f, s, frozen, found) for (f, s, frozen, found) in new)


def test_the_guard_does_not_fire_on_a_zoned_serialisation():
    for sample in SAFE_SAMPLES:
        assert not _is_naive(sample), "guard would fail on correct code: %s" % sample


def test_a_second_copy_of_a_frozen_line_is_a_new_occurrence():
    """The hole this closes, proved with a fabricated scan.

    The guard used to compare (file, source) MEMBERSHIP: a line that was already
    frozen matched the set, so a second, third or fifth copy of it in the same
    file passed. That is why it was green for four days while blind in eleven
    places covering seventeen occurrences. This is the same input the old guard
    accepted, and the new one must reject it.
    """
    pair = ("main.py", '"at": datetime.utcnow().isoformat(),')
    baseline = {pair: 5}
    scanned = [("main.py", number, pair[1]) for number in range(1, 7)]
    # The old guard would have passed this: the pair is in the baseline.
    assert pair in baseline
    assert violations(scanned, baseline) == [(pair[0], pair[1], 5, 6)]
    # And it stays green at exactly the frozen count, which is the other half.
    assert violations(scanned[:5], baseline) == []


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


# ── script entry point ────────────────────────────────────────────────────────
# The backend regression matrix runs every test_*.py AS A SCRIPT and requires a
# result line on stdout. Without this block the file defines four test functions,
# calls none of them, prints nothing, and the matrix reports "produced no output;
# this script did not report its result" - which is how this guard spent its first
# hour in CI looking green in a pytest sandbox and being invisible to the gate.
if __name__ == "__main__":
    import sys as _sys

    _tests = [
        ("1 no new naive timestamp serialisation", test_no_new_naive_timestamp_serialisation),
        ("2 the guard does not fire on a zoned serialisation", test_the_guard_does_not_fire_on_a_zoned_serialisation),
        ("3 the guard can fail", test_the_guard_can_fail),
        ("4 no zoned serialisation in the tree is flagged", test_no_zoned_serialisation_in_the_tree_is_flagged),
        ("5 the baseline records no row the tree has left behind", test_the_baseline_records_no_row_the_tree_has_left_behind),
    ]
    _fail = []
    for _name, _fn in _tests:
        try:
            _fn()
            print("  ✅ " + _name)
        except AssertionError as _exc:
            print("  ❌ " + _name + " :: " + str(_exc)[:400])
            _fail.append(_name)
    _rows = list(scan())
    _baseline = load_baseline()
    # The counts are printed because a guard that says PASS without saying how many rows it
    # examined cannot be told from a guard that examined nothing.
    #
    # AND THEY ARE PRINTED IN COMPARABLE UNITS, which they were not before. The old line put
    # OCCURRENCES next to BASELINE ROWS and so printed "146 found, 131 frozen" on a green run,
    # which reads as fifteen new naive serialisations that nobody failed on. The two numbers were
    # never the same quantity: the baseline is keyed by (file, source text), so repeated identical
    # lines collapse into one row. At the time this was fixed the real figures were 146
    # occurrences, 129 distinct (file, source) rows, and 131 baseline rows of which 2 matched
    # nothing in the tree at all - so the guard was correct and its own output was not.
    _distinct = {(name, source) for (name, _number, source) in _rows}
    _present = _distinct
    _stale = sorted(_baseline - _present)
    print("  naive serialisations: %d occurrences, %d distinct (file, source) rows" % (len(_rows), len(_distinct)))
    print("  frozen in the baseline: %d rows, %d of them matching nothing in the tree"
          % (len(_baseline), len(_stale)))
    if _stale:
        print("  baseline rows the tree has left behind: %s"
              % ", ".join("%s %r" % (name, source[:60]) for (name, source) in _stale))
    if _fail:
        print("RESULT: FAILED %d of %d :: %s" % (len(_fail), len(_tests), _fail))
        _sys.exit(1)
    print("RESULT: %d checks passed, %d naive occurrences over %d distinct rows against a %d-row baseline"
          % (len(_tests), len(_rows), len(_distinct), len(_baseline)))

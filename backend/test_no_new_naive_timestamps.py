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
import io
import pathlib
import re
import tokenize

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


def _code_view(text: str):
    """The file's lines with COMMENT text blanked, columns kept.

    The guard matched raw lines, so it fired on PROSE: a comment naming the pattern failed a
    guard that exists to catch a value written into a store, and the punishment landed hardest
    on whoever documented the rule for the next reader. A comment writes nothing.

    This view is used ONLY to decide whether a line matches. The baseline KEY stays the raw
    line, because blanking changes the text and every row already frozen was keyed on it.
    Blanked with spaces rather than truncated so anything after a comment start on the same
    line keeps its column.

    tokenize rather than splitting on '#', because a '#' inside a string literal is code.

    WHAT IS NOT BLANKED, and why: a plain string literal, which also covers the docstring. A
    string cannot serialise anything by itself, so blanking it would be safe in principle, but
    two things break when it is blanked - the baseline key for every row whose line contains a
    literal (146 rows became 41 real matches and 20 false "new" ones in the attempt), and the
    safe-form exclusion for a line that ends `+ "Z"`, whose literal IS the evidence that the
    value is zoned (paypro.py:1485 went false-positive). A docstring that names the pattern in
    prose therefore still trips this guard. That is the remaining false-positive class, it is
    known, and the exact fix is to match on the AST rather than on lines.
    """
    lines = text.splitlines()
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return lines
    out = list(lines)
    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        first_row, first_col = tok.start
        last_row, last_col = tok.end
        for row in range(first_row, last_row + 1):
            if not 1 <= row <= len(out):
                continue
            line = out[row - 1]
            start = first_col if row == first_row else 0
            end = last_col if row == last_row else len(line)
            out[row - 1] = line[:start] + " " * max(0, end - start) + line[end:]
    return out


def scan(root=HERE):
    found = []
    for path in sorted(root.glob("*.py")):
        if path.name == pathlib.Path(__file__).name:
            continue
        text = path.read_text(encoding="utf-8")
        raw_lines = text.splitlines()
        for number, (raw, code) in enumerate(zip(raw_lines, _code_view(text)), 1):
            if _is_naive(code):
                found.append((path.name, number, raw.strip()))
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
        text = path.read_text(encoding="utf-8")
        for number, (raw, code) in enumerate(zip(text.splitlines(), _code_view(text)), 1):
            if "datetime.now(timezone.utc)" in code or re.search(r'isoformat\(\)\s*\+\s*["\']', code):
                assert not _is_naive(code), "%s:%d wrongly flagged: %s" % (path.name, number, raw.strip())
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
    # The count is printed because a guard that says PASS without saying how many
    # rows it examined cannot be told from a guard that examined nothing.
    print("  naive serialisations found: %d, frozen in the baseline: %d" % (len(_rows), len(_baseline)))
    if _fail:
        print("RESULT: FAILED %d of %d :: %s" % (len(_fail), len(_tests), _fail))
        _sys.exit(1)
    print("RESULT: %d checks passed, %d naive rows examined against a %d-row baseline" % (len(_tests), len(_rows), len(_baseline)))

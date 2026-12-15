"""Every test file the gate runs must execute the tests it declares.

The gate runs each `backend/test_*.py` as `python test_x.py`. A file that defines
pytest-style or unittest tests but never calls a runner is imported, defines its
functions, exits 0, and reports on nothing. Five files did that for months and
twenty-one tests never ran.

This is the static half of that check: it does not run the suites, it reads them,
so it costs milliseconds and cannot be skipped by a slow machine. The shell loop in
ci.yml is the dynamic half - it fails a file that produces no output at all.
"""
from __future__ import annotations

import ast
import pathlib

BACKEND = pathlib.Path(__file__).resolve().parents[1]
HELPERS = BACKEND / "gate-helper-modules.txt"


def _declared_helpers():
    if not HELPERS.exists():
        return {}
    declared = {}
    for line in HELPERS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        name = parts[0]
        reason = parts[1].strip() if len(parts) > 1 else ""
        declared[name] = reason
    return declared


def _declared_tests(tree):
    """Names of test functions and TestCase test methods the file declares."""
    names = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            names.append(node.name)
        if isinstance(node, ast.ClassDef):
            bases = [ast.unparse(base) for base in node.bases]
            if any("TestCase" in base for base in bases):
                names.extend(
                    child.name
                    for child in node.body
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name.startswith("test")
                )
    return names


def _has_runner(tree):
    # A hand-written main block counts when it calls a function this file defines:
    # run_tests(), main(), or the test functions themselves. A block that only
    # prints does not count, and a file with no main block never runs anything.
    defined = {
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    for node in tree.body:
        if not isinstance(node, ast.If) or "__main__" not in ast.unparse(node.test):
            continue
        for call in (call for statement in node.body for call in ast.walk(statement)):
            if not isinstance(call, ast.Call):
                continue
            if (isinstance(call.func, ast.Attribute) and call.func.attr == "main"
                    and isinstance(call.func.value, ast.Name)
                    and call.func.value.id in {"pytest", "unittest"}):
                return True
            name = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
            if name in defined or (name or "").startswith("test"):
                return True
    return False


def test_every_declared_test_has_a_runner():
    helpers = _declared_helpers()
    offenders = []
    files = sorted(BACKEND.glob("test_*.py"))
    assert len(files) > 100, f"expected the backend test scripts, found {len(files)}"
    for path in files:
        if path.name in helpers:
            continue
        source = path.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            offenders.append(f"{path.name}: does not parse: {exc}")
            continue
        declared = _declared_tests(tree)
        if declared and not _has_runner(tree):
            offenders.append(
                f"{path.name}: declares {len(declared)} test(s) and never calls a runner, "
                "so the gate's `python test_x.py` executes none of them"
            )
    assert not offenders, "\n".join(offenders)


def test_declared_helpers_are_real_files_and_carry_a_reason():
    helpers = _declared_helpers()
    problems = []
    for name, reason in helpers.items():
        if not (BACKEND / name).exists():
            problems.append(f"{name} is declared as a helper but does not exist")
        if len(reason) < 10:
            problems.append(f"{name} is declared as a helper without a reason")
    assert not problems, "\n".join(problems)


def test_no_helper_is_also_a_test_file():
    """A file that declares tests may not hide behind the helper list."""
    helpers = _declared_helpers()
    problems = []
    for name in helpers:
        path = BACKEND / name
        if not path.exists():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        declared = _declared_tests(tree)
        if declared:
            problems.append(f"{name} is declared a helper but declares {len(declared)} test(s)")
    assert not problems, "\n".join(problems)


def test_a_stdout_banner_does_not_count_as_a_runner():
    tree = ast.parse("""
def test_example():
    assert False

if __name__ == '__main__':
    print('All checks passed')
""")
    assert _declared_tests(tree) == ["test_example"]
    assert not _has_runner(tree)

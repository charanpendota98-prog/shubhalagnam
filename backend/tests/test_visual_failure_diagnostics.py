"""The step that answers "which test failed" must answer with a test, or say it cannot.

On run 53089236167, shard 3 of 8 (job 164396669861), the runner printed "1 failed" and
the diagnostics step printed "The visual suite failed without a serialised test failure".
The failing test was in visual-results.json the whole time, under
`register-summary-census.spec.ts > quick mode`: Playwright nests one suite per file and
one more per describe block, and the step read only the top-level suites' specs. So it
looked at 31 file suites, found nothing, and called a real failure unexplained.

These tests run the step's own bytes, lifted out of .github/workflows/ci.yml, so the
thing under test is the thing CI runs. The fixtures are cut down from that job's artefact
rather than invented: same nesting, same spec file and line, same assertion text.

A red shard must always name something. The last two tests are the half that makes the
silence impossible: when the report cannot explain the failure, the step has to say the
runner reported one and the report did not explain it, not print nothing.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
STEP_NAME = "Surface responsive failure diagnostics"
JOB_NAME = "browser-visual"


def _step_body() -> str:
    """The python the workflow runs for this step, as it runs it."""
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = ((document.get("jobs") or {}).get(JOB_NAME) or {}).get("steps") or []
    matching = [step for step in steps if step.get("name") == STEP_NAME]
    assert matching, f"{WORKFLOW.name} has no step named {STEP_NAME!r} in job {JOB_NAME!r}"
    lines = (matching[0].get("run") or "").splitlines()
    openers = [index for index, line in enumerate(lines) if line.strip() == "python3 - <<'PY'"]
    assert openers, f"the step {STEP_NAME!r} no longer runs its python through a heredoc, so this test cannot lift it"
    start = openers[0]
    closers = [index for index, line in enumerate(lines) if index > start and line.strip() == "PY"]
    assert closers, f"the step {STEP_NAME!r} has an unterminated heredoc"
    return "\n".join(lines[start + 1 : closers[0]]) + "\n"


def _run(tmp_path, body: str, report) -> str:
    """Run the step in a directory shaped like the frontend job's, and return its stdout."""
    script = tmp_path / "diagnostics.py"
    script.write_text(body, encoding="utf-8")
    if report is not None:
        (tmp_path / "artifacts").mkdir(exist_ok=True)
        raw = report if isinstance(report, str) else json.dumps(report)
        (tmp_path / "artifacts" / "visual-results.json").write_text(raw, encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed.returncode == 0, f"the diagnostics step exited {completed.returncode}: {completed.stderr}"
    return completed.stdout


def _passing_suite(title: str, spec_title: str = "a test that passed") -> dict:
    return {
        "title": title,
        "file": title,
        "column": 0,
        "line": 0,
        "specs": [
            {
                "title": spec_title,
                "ok": True,
                "file": title,
                "line": 38,
                "column": 5,
                "tests": [
                    {
                        "status": "expected",
                        "expectedStatus": "passed",
                        "projectName": "chromium",
                        "results": [{"status": "passed", "errors": []}],
                    }
                ],
            }
        ],
    }


def _failing_test(spec_title: str, line: int, message: str) -> dict:
    return {
        "title": spec_title,
        "ok": False,
        "file": "register-summary-census.spec.ts",
        "line": line,
        "column": 9,
        "tests": [
            {
                "status": "unexpected",
                "expectedStatus": "passed",
                "projectName": "chromium",
                "results": [
                    {
                        "status": "failed",
                        "retry": 0,
                        "errors": [{"message": message}],
                    }
                ],
            }
        ],
    }


REAL_MESSAGE = (
    "Error: expect(locator).toBeVisible() failed\n\n"
    "Locator: locator('[data-summary-field]').first()\n"
    "Expected: visible\n"
    "Timeout: 10000ms\n"
    "Error: element(s) not found"
)
REAL_SPEC = "/en/register: every line reaches its element, and every invalid control has a line"


def _report(suites, stats=None, errors=None) -> dict:
    return {
        "config": {"rootDir": "tests"},
        "suites": suites,
        "errors": errors if errors is not None else [],
        "stats": stats or {"expected": 259, "skipped": 2, "unexpected": 1, "flaky": 0},
    }


def test_a_failure_inside_a_describe_block_is_named(tmp_path):
    """The exact shape that produced "nothing to report" over a real failure.

    A file suite with no specs of its own, a describe suite under it, and the failing
    test in that describe. This is the case that was silent: reading only the top-level
    suites' specs sees an empty list and reports no failure.
    """
    report = _report(
        [
            _passing_suite("account-email-panel.spec.ts"),
            {
                "title": "register-summary-census.spec.ts",
                "file": "register-summary-census.spec.ts",
                "column": 0,
                "line": 0,
                "specs": [],
                "suites": [
                    {
                        "title": "quick mode",
                        "file": "register-summary-census.spec.ts",
                        "line": 100,
                        "column": 1,
                        "specs": [_failing_test(REAL_SPEC, 106, REAL_MESSAGE)],
                    }
                ],
            },
        ]
    )

    out = _run(tmp_path, _step_body(), report)

    assert "::error" in out, f"the step stayed silent over a failure it could name: {out!r}"
    assert "register-summary-census.spec.ts:106" in out, out
    assert "quick mode" in out, f"the describe block the test sits in is missing from {out!r}"
    assert REAL_SPEC in out, out
    assert "toBeVisible" in out, f"the assertion the test failed on is missing from {out!r}"
    assert "without a serialised test failure" not in out, out


def test_a_failure_three_suites_deep_is_named(tmp_path):
    """One level of recursion is not the fix; every level is."""
    inner = {
        "title": "inner",
        "file": "register-summary-census.spec.ts",
        "line": 1,
        "column": 1,
        "specs": [_failing_test(REAL_SPEC, 106, REAL_MESSAGE)],
    }
    report = _report(
        [
            {
                "title": "register-summary-census.spec.ts",
                "file": "register-summary-census.spec.ts",
                "column": 0,
                "line": 0,
                "specs": [],
                "suites": [{"title": "quick mode", "file": "register-summary-census.spec.ts", "line": 2, "column": 1, "specs": [], "suites": [inner]}],
            }
        ]
    )

    out = _run(tmp_path, _step_body(), report)

    assert "register-summary-census.spec.ts:106" in out, out
    assert "quick mode > inner" in out, out


def test_a_top_level_failure_is_still_named(tmp_path):
    """The case the old walk did handle, kept so the fix is a fix and not a swap.

    It asserts the spec title, which is what the old step printed for a top-level
    failure. The location is asserted in the nested cases, where the old step printed
    nothing at all.
    """
    report = _report(
        [
            _passing_suite("account-email-panel.spec.ts"),
            {
                "title": "register-summary-census.spec.ts",
                "file": "register-summary-census.spec.ts",
                "column": 0,
                "line": 0,
                "specs": [_failing_test(REAL_SPEC, 106, REAL_MESSAGE)],
            },
        ]
    )

    out = _run(tmp_path, _step_body(), report)

    assert REAL_SPEC in out, out
    assert "toBeVisible" in out, out


def test_a_failure_the_report_does_not_explain_is_still_reported(tmp_path):
    """The other half of the outcome: a failure this file cannot name must still be named.

    The runner said a test failed and the report carries no test that failed. The step
    has to say so, with the counts and any error the report does carry, rather than
    leaving a message that reads the same as a pass.
    """
    report = _report(
        [_passing_suite("account-email-panel.spec.ts")],
        stats={"expected": 259, "skipped": 2, "unexpected": 1, "flaky": 0},
        errors=[{"message": "Process from config.webServer was not able to start"}],
    )

    out = _run(tmp_path, _step_body(), report)

    assert "::error" in out, out
    assert "does not explain" in out, out
    assert "unexpected 1" in out, f"the counts the report does carry are missing from {out!r}"
    assert "config.webServer" in out, f"the report's own error is missing from {out!r}"


def test_a_missing_report_is_an_error_not_silence(tmp_path):
    out = _run(tmp_path, _step_body(), None)

    assert "::error" in out, out
    assert "visual-results.json" in out, out


def test_an_unreadable_report_is_an_error_not_silence(tmp_path):
    out = _run(tmp_path, _step_body(), "{not json")

    assert "::error" in out, out
    assert "visual-results.json" in out, out


@pytest.mark.parametrize("shape", ["missing", "unreadable", "unexplained"])
def test_the_step_never_runs_and_prints_no_error(tmp_path, shape):
    """A step whose silence is indistinguishable from a pass is the defect family.

    It only runs when the visual step already failed, so every path through it owes at
    least one error annotation.
    """
    reports = {
        "missing": None,
        "unreadable": "]]",
        "unexplained": _report([_passing_suite("account-email-panel.spec.ts")]),
    }

    out = _run(tmp_path, _step_body(), reports[shape])

    assert "::error" in out, f"the step printed no error for the {shape} report: {out!r}"

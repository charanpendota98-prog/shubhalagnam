"""The steps that answer "which test failed" must answer with a test, or say they cannot.

Both browser jobs carry one. They read a Playwright JSON report, and both used to read
only the top-level suites' specs. Playwright nests one suite per file and one more per
describe block, so a test inside a describe sits two levels down and was invisible:

* Responsive, live: run 53089236167 shard 3 of 8 (job 164396669861) printed "1 failed"
  while the step printed "The visual suite failed without a serialised test failure".
  The failing test was in that shard's own visual-results.json, under
  register-summary-census.spec.ts > quick mode. 12 of the 43 suites in that report are
  nested.
* Accessibility, latent: the axe job runs one spec that has no describe blocks today, so
  its step could not miss one yet. Adding a describe to a scratch copy of tests/a11y.spec.ts
  and running it for real - axe against a page with an image that has no alt text, a
  critical violation - produced a report with the failure at depth 1 and the step printed
  "The axe suite failed without a serialised test failure" over it.

These tests run each step's own bytes, lifted out of .github/workflows/ci.yml by job and
step name, so the thing under test is the thing CI runs. The fixtures are cut down from
those two reports rather than invented: same nesting, same spec file and line, same
assertion text.

A red job must always name something. The last tests are the half that makes the silence
impossible: when the report cannot explain the failure, the step has to say the runner
reported one and the report did not explain it, with the counts it does carry.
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

# (job, step name, annotation title, report file) - one entry per diagnostics step.
STEPS = [
    ("browser-visual", "Surface responsive failure diagnostics", "Responsive QA", "visual-results.json"),
    ("browser-axe", "Surface accessibility failure diagnostics", "Accessibility QA", "axe-results.json"),
]
STEP_IDS = [entry[1] for entry in STEPS]


def _step_body(job: str, step_name: str) -> str:
    """The python the workflow runs for this step, as it runs it."""
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = ((document.get("jobs") or {}).get(job) or {}).get("steps") or []
    matching = [step for step in steps if step.get("name") == step_name]
    assert matching, f"{WORKFLOW.name} has no step named {step_name!r} in job {job!r}"
    lines = (matching[0].get("run") or "").splitlines()
    openers = [index for index, line in enumerate(lines) if line.strip() == "python3 - <<'PY'"]
    assert openers, f"the step {step_name!r} no longer runs its python through a heredoc, so this test cannot lift it"
    start = openers[0]
    closers = [index for index, line in enumerate(lines) if index > start and line.strip() == "PY"]
    assert closers, f"the step {step_name!r} has an unterminated heredoc"
    return "\n".join(lines[start + 1 : closers[0]]) + "\n"


def _run(tmp_path, body: str, report_name: str, report) -> str:
    """Run the step in a directory shaped like the frontend job's, and return its stdout."""
    script = tmp_path / "diagnostics.py"
    script.write_text(body, encoding="utf-8")
    if report is not None:
        (tmp_path / "artifacts").mkdir(exist_ok=True)
        raw = report if isinstance(report, str) else json.dumps(report)
        (tmp_path / "artifacts" / report_name).write_text(raw, encoding="utf-8")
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


def _failing_test(spec_title: str, line: int, message: str, file: str = "register-summary-census.spec.ts") -> dict:
    return {
        "title": spec_title,
        "ok": False,
        "file": file,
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


# The responsive failure's own words, from that shard's report.
REAL_MESSAGE = (
    "Error: expect(locator).toBeVisible() failed\n\n"
    "Locator: locator('[data-summary-field]').first()\n"
    "Expected: visible\n"
    "Timeout: 10000ms\n"
    "Error: element(s) not found"
)
REAL_SPEC = "/en/register: every line reaches its element, and every invalid control has a line"

# The accessibility failure's own words, from the scratch axe run: a critical violation.
AXE_MESSAGE = (
    "Error: axe violations on /: [\n  {\n    \"id\": \"image-alt\",\n"
    "    \"impact\": \"critical\",\n    \"nodes\": 1,\n    \"targets\": [\n      [\n        \"img\"\n"
    "      ]\n    ]\n  }\n]"
)
AXE_SPEC = "/ has no serious or critical axe violations"


def _report(suites, stats=None, errors=None) -> dict:
    return {
        "config": {"rootDir": "tests"},
        "suites": suites,
        "errors": errors if errors is not None else [],
        "stats": stats or {"expected": 259, "skipped": 2, "unexpected": 1, "flaky": 0},
    }


@pytest.mark.parametrize("job,step,title,report_name", STEPS, ids=STEP_IDS)
def test_a_failure_inside_a_describe_block_is_named(tmp_path, job, step, title, report_name):
    """The exact shape that produced "nothing to report" over a real failure.

    A file suite with no specs of its own, a describe suite under it, and the failing
    test in that describe. Reading only the top-level suites' specs sees an empty list.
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

    out = _run(tmp_path, _step_body(job, step), report_name, report)

    assert f"title={title}::" in out, f"the annotation does not carry the {title} title: {out!r}"
    assert "register-summary-census.spec.ts:106" in out, out
    assert "quick mode" in out, f"the describe block the test sits in is missing from {out!r}"
    assert REAL_SPEC in out, out
    assert "toBeVisible" in out, f"the assertion the test failed on is missing from {out!r}"
    assert "without a serialised test failure" not in out, out


@pytest.mark.parametrize("job,step,title,report_name", STEPS, ids=STEP_IDS)
def test_a_failure_three_suites_deep_is_named(tmp_path, job, step, title, report_name):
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
                "suites": [
                    {
                        "title": "quick mode",
                        "file": "register-summary-census.spec.ts",
                        "line": 2,
                        "column": 1,
                        "specs": [],
                        "suites": [inner],
                    }
                ],
            }
        ]
    )

    out = _run(tmp_path, _step_body(job, step), report_name, report)

    assert "register-summary-census.spec.ts:106" in out, out
    assert "quick mode > inner" in out, out


@pytest.mark.parametrize("job,step,title,report_name", STEPS, ids=STEP_IDS)
def test_a_top_level_failure_is_still_named(tmp_path, job, step, title, report_name):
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

    out = _run(tmp_path, _step_body(job, step), report_name, report)

    assert REAL_SPEC in out, out
    assert "toBeVisible" in out, out


def test_the_axe_step_names_a_critical_violation_under_a_describe(tmp_path):
    """The accessibility half with its own words: a real axe violation, nested.

    Taken from a real Playwright run of a scratch copy of tests/a11y.spec.ts with the
    route loop wrapped in a describe, against a page whose image has no alt text.
    """
    report = _report(
        [
            {
                "title": "a11y-describe.spec.ts",
                "file": "a11y-describe.spec.ts",
                "column": 0,
                "line": 0,
                "specs": [],
                "suites": [
                    {
                        "title": "scratch wcag",
                        "file": "a11y-describe.spec.ts",
                        "line": 8,
                        "column": 1,
                        "specs": [
                            _failing_test(
                                AXE_SPEC,
                                12,
                                AXE_MESSAGE,
                                file="a11y-describe.spec.ts",
                            )
                        ],
                    }
                ],
            }
        ],
        stats={"expected": 1, "skipped": 0, "unexpected": 1, "flaky": 0},
    )

    out = _run(
        tmp_path,
        _step_body("browser-axe", "Surface accessibility failure diagnostics"),
        "axe-results.json",
        report,
    )

    assert "title=Accessibility QA::" in out, out
    assert "a11y-describe.spec.ts:12" in out, out
    assert "scratch wcag" in out, out
    assert "image-alt" in out, f"the violation id is missing from {out!r}"
    assert "without a serialised test failure" not in out, out


@pytest.mark.parametrize("job,step,title,report_name", STEPS, ids=STEP_IDS)
def test_a_failure_the_report_does_not_explain_is_still_reported(tmp_path, job, step, title, report_name):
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

    out = _run(tmp_path, _step_body(job, step), report_name, report)

    assert f"title={title}::" in out, out
    assert "does not explain" in out, out
    assert "unexpected 1" in out, f"the counts the report does carry are missing from {out!r}"
    assert "config.webServer" in out, f"the report's own error is missing from {out!r}"


@pytest.mark.parametrize("job,step,title,report_name", STEPS, ids=STEP_IDS)
def test_a_missing_report_is_an_error_not_silence(tmp_path, job, step, title, report_name):
    out = _run(tmp_path, _step_body(job, step), report_name, None)

    assert f"title={title}::" in out, out
    assert report_name in out, out


@pytest.mark.parametrize("job,step,title,report_name", STEPS, ids=STEP_IDS)
def test_an_unreadable_report_is_an_error_not_silence(tmp_path, job, step, title, report_name):
    out = _run(tmp_path, _step_body(job, step), report_name, "{not json")

    assert f"title={title}::" in out, out
    assert report_name in out, out


@pytest.mark.parametrize("job,step,title,report_name", STEPS, ids=STEP_IDS)
@pytest.mark.parametrize("shape", ["missing", "unreadable", "unexplained"])
def test_the_step_never_runs_and_prints_no_error(tmp_path, job, step, title, report_name, shape):
    """A step whose silence is indistinguishable from a pass is the defect family.

    It only runs when its test step already failed, so every path through it owes at
    least one error annotation.
    """
    reports = {
        "missing": None,
        "unreadable": "]]",
        "unexplained": _report([_passing_suite("account-email-panel.spec.ts")]),
    }

    out = _run(tmp_path, _step_body(job, step), report_name, reports[shape])

    assert "::error" in out, f"the step printed no error for the {shape} report: {out!r}"

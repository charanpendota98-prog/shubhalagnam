"""Static limits on the workflow itself.

A step timeout longer than its job timeout is dead code: the job is killed first,
so the step setting can never fire. That is how a change written against an older
workflow reads as a fix and does nothing (PR #359 added an 80-minute step timeout
inside a 40-minute job). This test fails such a change before it merges, instead of
relying on a reviewer noticing.
"""
from __future__ import annotations

import pathlib
import subprocess

import pytest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


def _workflows():
    files = sorted(WORKFLOWS.glob("*.yml")) + sorted(WORKFLOWS.glob("*.yaml"))
    assert files, f"no workflow files found under {WORKFLOWS}"
    return [(path, yaml.safe_load(path.read_text(encoding="utf-8"))) for path in files]


def _minutes(value):
    if value is None:
        return None
    return int(str(value).strip())


def test_no_step_timeout_exceeds_its_job_timeout():
    offenders = []
    for path, document in _workflows():
        for job_name, job in (document.get("jobs") or {}).items():
            job_limit = _minutes(job.get("timeout-minutes"))
            for step in job.get("steps") or []:
                step_limit = _minutes(step.get("timeout-minutes"))
                if step_limit is None:
                    continue
                label = step.get("name") or step.get("uses") or "<unnamed step>"
                if job_limit is None:
                    offenders.append(
                        f"{path.name}:{job_name}:{label} sets {step_limit}m but the job has no timeout-minutes, "
                        "so the step is the only limit and the job can run unbounded"
                    )
                elif step_limit > job_limit:
                    offenders.append(
                        f"{path.name}:{job_name}:{label} sets {step_limit}m, above the job's {job_limit}m: "
                        "the step timeout can never fire"
                    )
    assert not offenders, "\n".join(offenders)


def test_no_job_can_be_skipped_by_a_label():
    """A skipped required check reads as satisfied, so a job that carries the
    gate's name must not be skippable. The label condition that skipped the
    browser jobs is gone, and no label event starts a run any more.
    """
    offenders = []
    for path, document in _workflows():
        triggers = document.get("on") or document.get(True) or {}
        types = (triggers.get("pull_request") or {}).get("types") if isinstance(triggers, dict) else None
        if types and "labeled" in types:
            offenders.append(f"{path.name}: pull_request still triggers on 'labeled', which starts a run whose jobs can skip")
        for job_name, job in (document.get("jobs") or {}).items():
            condition = str(job.get("if") or "")
            if "label" in condition:
                offenders.append(f"{path.name}:{job_name} can be skipped by a label condition: {condition}")
    assert not offenders, "\n".join(offenders)


def test_every_aggregator_always_runs_and_asserts_its_needs():
    """An aggregator that is skipped, or that runs but does not check its inputs,
    reports green while a leg is missing. Each one must run with always() and name
    every job it needs.
    """
    offenders = []
    seen = 0
    for path, document in _workflows():
        for job_name, job in (document.get("jobs") or {}).items():
            needs = job.get("needs") or []
            if isinstance(needs, str):
                needs = [needs]
            if not needs:
                continue
            seen += 1
            condition = str(job.get("if") or "")
            if "always()" not in condition:
                offenders.append(f"{path.name}:{job_name} has needs but no always(), so a failed or cancelled leg leaves it grey instead of red")
            body = "\n".join(str(step.get("run") or "") + str(step.get("env") or "") for step in job.get("steps") or [])
            for needed in needs:
                if needed not in body:
                    offenders.append(f"{path.name}:{job_name} never inspects needs.{needed}, so its result is not part of the verdict")
    assert seen >= 2, f"expected the aggregators, found {seen} job(s) with needs"
    assert not offenders, "\n".join(offenders)


def test_the_backend_matrix_limit_clears_its_observed_worst_case():
    """2027-01-02: the backend matrix ran 35 minutes while the account was running the
    other gates of the same queue, reached a 30-minute limit and concluded CANCELLED.
    A job that reaches timeout-minutes concludes CANCELLED, which downstream reads the
    same as a human cancelling a run, so a ceiling that is too tight does not look like
    a ceiling at all - it looks like someone gave up.

    The limit must clear the observed worst case with room. If 45 is ever reached as
    well, the answer is serialising the gates rather than raising this number again:
    the cost is the shared runner, and a bigger ceiling only hides it.
    """
    limits = {}
    for path, document in _workflows():
        for job in (document.get("jobs") or {}).values():
            if job.get("name") == "Backend regression matrix":
                limits[path.name] = _minutes(job.get("timeout-minutes"))
    assert limits, "no job named 'Backend regression matrix' in any workflow"
    for workflow, limit in sorted(limits.items()):
        assert limit is not None, f"{workflow}: the backend matrix has no timeout-minutes"
        assert limit >= 45, (
            f"{workflow}: the backend matrix allows {limit}m. 35 minutes was observed on "
            "2027-01-02 under the queue's own load, and a job that reaches its limit "
            "concludes CANCELLED, not FAILED. Raise the limit or serialise the gates."
        )


def test_the_browser_jobs_carry_a_bounded_timeout():
    for path, document in _workflows():
        for job_name in ("browser-visual", "browser-axe", "browser-qa"):
            job = (document.get("jobs") or {}).get(job_name)
            if job is None:
                continue
            limit = _minutes(job.get("timeout-minutes"))
            assert limit is not None, (
                f"{path.name}:{job_name} has no timeout-minutes, so a stall runs to the global cap"
            )
            assert limit <= 40, (
                f"{path.name}:{job_name} allows {limit}m; a stalled shard should be visible in well under that"
            )


_VERDICT_ENV = {
    "backend": "BACKEND",
    "frontend": "FRONTEND",
    "containers": "CONTAINERS",
    "supply-chain": "SUPPLY",
    "browser-visual": "VISUAL",
    "browser-axe": "AXE",
    "browser-qa": "AGGREGATE",
}


@pytest.mark.parametrize("event", ["push", "pull_request"])
@pytest.mark.parametrize(
    ("leg", "conclusion"),
    [(None, "success")] + [
        (leg, result)
        for leg in _VERDICT_ENV
        for result in ("failure", "cancelled", "skipped", "")
    ],
)
def test_gate_completeness_verdict_requires_every_leg(tmp_path, event, leg, conclusion):
    """Run the actual verdict script with no checkout or changed-file list."""
    workflow = yaml.safe_load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"))
    job = workflow["jobs"]["gate-completeness"]
    assert set(job["needs"]) == set(_VERDICT_ENV)
    step = next(s for s in job["steps"] if s.get("name") == "Every gate job must have run and passed")
    env = {key: "success" for key in _VERDICT_ENV.values()}
    env["EVENT"] = event
    if leg:
        key = _VERDICT_ENV[leg]
        if conclusion:
            env[key] = conclusion
        else:
            del env[key]
    run = subprocess.run(["bash", "-c", step["run"]], cwd=tmp_path, env=env,
                         capture_output=True, text=True, timeout=5)
    if leg is None:
        assert run.returncode == 0, run.stdout + run.stderr
    else:
        assert run.returncode == 1, run.stdout + run.stderr
        assert f"{leg}={conclusion or 'missing'}" in run.stdout
    for name, key in _VERDICT_ENV.items():
        expression = step["env"].get(key, "").replace(f"['{name}']", f".{name}")
        assert expression == f"${{{{ needs.{name}.result }}}}"

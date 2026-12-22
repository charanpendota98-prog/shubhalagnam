"""A pipeline into `head` under `set -o pipefail` aborts the whole script on SIGPIPE.

`find ... | sort -nr | head -1` looks correct and is not: `head` exits as soon as it has its line,
the writer upstream is still writing, the write lands on a closed pipe, the writer dies with a
non-zero status, and `set -o pipefail` turns that into the script's status. That is exactly how
mv-backup-watchdog.service failed at 2026-12-22T17:22:10Z ("sort: fflush failed: 'standard output':
Broken pipe") while the backup it was watching was healthy - a watcher firing on its own machinery.

This scans the deploy scripts the box runs, so the class cannot come back through a new script.
The repo has no shellcheck pass in CI (checked .github/workflows/ci.yml), so this is the guard.
"""
import re
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIRS = [d for d in (ROOT / "deploy", ROOT / "ops") if d.is_dir()]
SCRIPTS = sorted(p for d in DIRS for p in d.rglob("*.sh"))

PIPE_INTO_HEAD = re.compile(r"\|\s*head\b")


def test_there_is_at_least_one_script_to_scan():
    # A glob that matches nothing returns an empty list and every assertion below passes vacuously.
    assert SCRIPTS, "no deploy scripts found under %s" % ", ".join(str(d) for d in DIRS)


def test_no_pipe_into_head_under_pipefail():
    offenders = []
    for path in SCRIPTS:
        text = path.read_text(encoding="utf-8", errors="replace")
        if "pipefail" not in text:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if PIPE_INTO_HEAD.search(line):
                offenders.append("%s:%d: %s" % (path.relative_to(ROOT), number, line.strip()[:120]))
    assert not offenders, (
        "a pipeline into `head` under `set -o pipefail` aborts on SIGPIPE; "
        "write to a file and read the first line from it instead:\n" + "\n".join(offenders)
    )


def test_the_backup_watchdog_is_tracked():
    watchdog = ROOT / "deploy" / "oci" / "mv-backup-watchdog.sh"
    assert watchdog.is_file(), "the backup watchdog the box runs must be in the repo, not only on the box"
    assert "pipefail" in watchdog.read_text(encoding="utf-8")

"""The status page's backup fact: fresh, stale, or unknown - never a guess.

The backup runs on an hourly timer and the watchdog writes a small JSON summary next to
the archives. The status page reports the newest archive's age from that summary as a
FACT, not as site health: a stale backup must not make the site report itself unhealthy,
because that pages for the wrong thing and teaches people to ignore the signal that
means the site is down.

Three states, never two. "Nobody can see the backups" is a different problem from "the
backups stopped", so an unreadable summary is UNKNOWN with the reason, not healthy and
not broken.

Runs both ways, because the backend matrix runs every test_*.py AS A SCRIPT:
    python3 backend/test_status_backup_fact.py
    python3 -m pytest backend/test_status_backup_fact.py -q
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import enterprise_ops  # noqa: E402


def _with_summary(payload, check):
    root = tempfile.mkdtemp(prefix="backup-fact-")
    path = os.path.join(root, "backup-status.json")
    old = enterprise_ops.BACKUP_STATUS_FILE
    try:
        if payload is not None:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(payload if isinstance(payload, str) else json.dumps(payload))
        enterprise_ops.BACKUP_STATUS_FILE = path
        check(enterprise_ops.read_backup_fact())
    finally:
        enterprise_ops.BACKUP_STATUS_FILE = old
        shutil.rmtree(root, ignore_errors=True)


def _checks(check):
    """check(name, ok). One implementation, two runners."""
    got = {}

    def grab(fact):
        got["fact"] = fact

    _with_summary({"newest": "data-20261222T151621Z.tar.gz.enc", "age_minutes": 10,
                   "written_at": "2026-12-22T15:31:00Z"}, grab)
    f = got["fact"]
    check("a ten-minute-old archive is fresh", f["state"] == "fresh")
    check("and reports its age in hours", f["age_hours"] == 0.17)
    check("and names the archive", f["newest_archive"] == "data-20261222T151621Z.tar.gz.enc")

    _with_summary({"newest": "data-20261222T091621Z.tar.gz.enc", "age_minutes": 300}, grab)
    f = got["fact"]
    check("a five-hour-old archive is stale", f["state"] == "stale")
    check("and still reports the age rather than hiding it", f["age_hours"] == 5.0)

    _with_summary({"newest": "x.enc", "age_minutes": enterprise_ops.BACKUP_STALE_HOURS * 60}, grab)
    check("exactly at the limit is still fresh, not stale",
          got["fact"]["state"] == "fresh")

    _with_summary(None, grab)
    f = got["fact"]
    check("a missing summary is unknown", f["state"] == "unknown")
    check("and says why", "no backup summary" in (f["reason"] or ""))
    check("and is not reported as fresh", f["state"] != "fresh")

    _with_summary("{not json", grab)
    check("an unreadable summary is unknown with the reason",
          got["fact"]["state"] == "unknown" and "unreadable" in (got["fact"]["reason"] or ""))

    _with_summary({"newest": "x.enc"}, grab)
    check("a summary without age_minutes is unknown",
          got["fact"]["state"] == "unknown" and "age_minutes" in (got["fact"]["reason"] or ""))

    _with_summary({"newest": "x.enc", "age_minutes": "not-a-number"}, grab)
    check("a non-numeric age is unknown rather than zero",
          got["fact"]["state"] == "unknown")

    # the fact is wired into the report, not just defined beside it
    src = open(enterprise_ops.__file__, encoding="utf-8").read()
    start = src.find("def build_public_status_report(")
    body = src[start:start + 4000]
    wired = '"backup": read_backup_fact()' in body
    check("the public report carries the fact", wired)
    # when it is missing, say so once and fail the second check too rather than raising:
    # a test that crashes on the defect it exists to catch reports nothing usable.
    tail = body.split('"backup": read_backup_fact()')[1].split("\n")[0] if wired else ""
    check("and site health does not depend on it", wired and "overall" not in tail)


def main_run():
    passed, failed = [], []

    def check(name, ok):
        print(("PASS " if ok else "FAIL ") + name)
        (passed if ok else failed).append(name)

    _checks(check)
    print("status-backup-fact: %d passed, %d failed" % (len(passed), len(failed)))
    return 0 if not failed else 1


def test_status_backup_fact():
    results = []
    _checks(lambda name, ok: results.append((name, ok)))
    failed = [n for n, ok in results if not ok]
    assert not failed, "failed: %s" % failed


if __name__ == "__main__":
    sys.exit(main_run())

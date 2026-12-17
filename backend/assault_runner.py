"""Entry point for the assault / live-regression scripts that nothing else runs.

Why this exists: assault27_part2.py, assault28_live.py and e2e_referral_r12.py are
security storms whose names imply coverage, and until now no job executed any of
them. They were "verified statically" by another suite, which proves they parse and
nothing more. A test nobody runs is worse than no test, because it appears in the
file listing and makes the surface look covered.

Design rules, learned the hard way in this repo:
  * Nothing runs by default. --all or --only is required; a bare invocation prints
    usage and exits 2, so a misconfigured gate cannot report success for doing nothing.
  * A script that cannot run here is reported as SKIPPED with the reason and makes the
    exit code 2, which is distinct from 0 (everything that ran passed) and 1 (something
    failed). Skipping is never counted as passing.
  * The verdict comes from the script's exit code AND its own summary line. A script
    that prints failures but exits 0, or exits 0 without printing a verdict, counts as
    a failure here, because that is exactly the shape of a green that means nothing.

Usage (from backend/):
    python3 assault_runner.py --all
    python3 assault_runner.py --only assault27_part2
    python3 assault_runner.py --all --allow-live-writes   # needs :8000 and :3000 up
    python3 assault_runner.py --self-test                 # proves failure propagates
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional

BACKEND = os.path.dirname(os.path.abspath(__file__))

# name -> (file, needs_live_servers, verdict pattern over stdout)
SCRIPTS: Dict[str, Dict[str, object]] = {
    "assault27_part2": {
        "file": "assault27_part2.py",
        "live": False,
        "verdict": re.compile(r"\[p2\] REPORT total_cases=(\d+) fails=(\d+)"),
        "timeout": 900,
    },
    "assault28_live": {
        "file": "assault28_live.py",
        "live": True,
        "verdict": re.compile(r"(?:RESULT|REPORT).*?fails?[=: ]\s*(\d+)", re.IGNORECASE),
        "timeout": 900,
    },
    "e2e_referral_r12": {
        "file": "e2e_referral_r12.py",
        "live": True,
        "verdict": re.compile(r"=== RESULT: (\d+) pass / (\d+) fail ==="),
        "timeout": 900,
    },
}


def _servers_up() -> bool:
    import socket

    for port in (8000, 3000):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                pass
        except OSError:
            return False
    return True


def run_script(name: str, allow_live: bool) -> Dict[str, object]:
    spec = SCRIPTS[name]
    path = os.path.join(BACKEND, str(spec["file"]))
    if spec["live"] and not allow_live:
        return {"name": name, "status": "skipped",
                "detail": "live storm: needs disposable servers on :8000 and :3000 and "
                          "MANA_VIVAHA_ALLOW_LIVE_TEST_WRITES=1; pass --allow-live-writes"}
    if spec["live"] and not _servers_up():
        return {"name": name, "status": "skipped",
                "detail": "live storm: nothing listening on :8000 and :3000"}
    env = dict(os.environ)
    env.setdefault("WA_TEST_FAST", "1")
    if spec["live"]:
        env["MANA_VIVAHA_ALLOW_LIVE_TEST_WRITES"] = "1"
    # A private store per run, so a storm cannot touch whatever the caller had open.
    env["TSAP_DB_FILE"] = os.path.join(tempfile.mkdtemp(prefix="assault-store-"), "db.json")
    try:
        finished = subprocess.run([sys.executable, path], cwd=BACKEND, env=env,
                                  capture_output=True, text=True, timeout=int(spec["timeout"]))
    except subprocess.TimeoutExpired:
        return {"name": name, "status": "failed",
                "detail": "timed out after %ss" % spec["timeout"]}
    output = (finished.stdout or "") + (finished.stderr or "")
    match = spec["verdict"].search(output)
    tail = output.strip().splitlines()[-3:]
    if match is None:
        return {"name": name, "status": "failed", "exit": finished.returncode,
                "detail": "printed no verdict line, so this run proves nothing", "tail": tail}
    numbers = [int(g) for g in match.groups()]
    failures = numbers[-1]
    if finished.returncode != 0 or failures:
        return {"name": name, "status": "failed", "exit": finished.returncode,
                "detail": "verdict says %d failing case(s)" % failures, "tail": tail}
    return {"name": name, "status": "passed", "exit": finished.returncode,
            "detail": "verdict: %s" % match.group(0)[:80]}


def self_test() -> int:
    """Prove the wiring: a failing script must be reported as a failure, not a pass."""
    checks = []

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as handle:
        handle.write("print('[p2] REPORT total_cases=1 fails=0')\n")  # exits 0, no failures
        clean = handle.name
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as handle:
        handle.write("print('[p2] REPORT total_cases=1 fails=1')\n")  # prints a failure, exits 0
        dirty = handle.name
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as handle:
        handle.write("print('nothing to report')\n")  # no verdict at all
        mute = handle.name

    for label, script, expected in (("clean script passes", clean, "passed"),
                                    ("printed failure is a failure even at exit 0", dirty, "failed"),
                                    ("no verdict is a failure", mute, "failed")):
        SCRIPTS["__self__"] = {"file": os.path.basename(script), "live": False,
                               "verdict": SCRIPTS["assault27_part2"]["verdict"], "timeout": 60}
        # run_script joins BACKEND with the file name, so copy the fixture in for the test
        target = os.path.join(BACKEND, "__self_fixture__.py")
        with open(script, encoding="utf-8") as source, open(target, "w", encoding="utf-8") as out:
            out.write(source.read())
        SCRIPTS["__self__"]["file"] = "__self_fixture__.py"
        result = run_script("__self__", allow_live=False)
        os.unlink(target)
        ok = result["status"] == expected
        checks.append((label, ok, result["status"]))
    SCRIPTS.pop("__self__", None)
    for name in (clean, dirty, mute):
        try:
            os.unlink(name)
        except OSError:
            pass
    for label, ok, got in checks:
        print(("  ✅ " if ok else "  ❌ ") + label + (" (got %s)" % got if not ok else ""))
    return 0 if all(ok for _, ok, _ in checks) else 1


def main(argv: List[str]) -> int:
    only: List[str] = []
    run_all = "--all" in argv
    allow_live = "--allow-live-writes" in argv
    for index, item in enumerate(argv):
        if item == "--only" and index + 1 < len(argv):
            only.append(argv[index + 1])
    if "--self-test" in argv:
        return self_test()
    if not run_all and not only:
        print(__doc__)
        print("Refusing to run nothing and report success. Pass --all or --only <name>.")
        return 2
    unknown = [name for name in only if name not in SCRIPTS]
    if unknown:
        print("Unknown script(s): %s. Known: %s" % (", ".join(unknown), ", ".join(SCRIPTS)))
        return 2
    selected = list(SCRIPTS) if run_all else only
    results = [run_script(name, allow_live) for name in selected]
    width = max(len(str(r["name"])) for r in results)
    for result in results:
        print("%-*s %-8s %s" % (width, result["name"], result["status"].upper(), result["detail"]))
        for line in result.get("tail", []) or []:
            print("    | " + line[:160])
    failed = [r for r in results if r["status"] == "failed"]
    skipped = [r for r in results if r["status"] == "skipped"]
    print("\n%d ran and passed, %d failed, %d skipped (of %d)"
          % (len(results) - len(failed) - len(skipped), len(failed), len(skipped), len(results)))
    if failed:
        return 1
    if skipped:
        # Not zero: something that was meant to run did not, and that is not a pass.
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

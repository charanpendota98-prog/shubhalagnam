"""pw_fails.json must never ride in a backup bundle.

The login throttle's store is "<10-digit phone>|<client ip>" -> {fails,
locked_until}. Bundling it puts members' phone numbers in clear inside every
backup, in exchange for preserving fifteen-minute lockout counters across a
disaster - a bad trade, and one that only looks acceptable until somebody reads
the file. state_files() excludes it by name; these checks fail if the glob is
ever widened again.

TWO WAYS TO RUN IT, because the backend regression matrix runs every test_*.py
AS A SCRIPT: a file that only defines pytest functions imports, prints nothing
and exits 0, which is indistinguishable from a pass and is not a result.
    python3 backend/test_backup39_state_exclusions.py     # prints PASS/FAIL lines + a tally
    python3 -m pytest backend/test_backup39_state_exclusions.py -q
Both run the same checks through _checks(); only the reporting differs.
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backup39  # noqa: E402

PHONE_MARKER = "9876543210"


def _build_state(root):
    d = os.path.join(root, "state")
    os.makedirs(d)
    with open(os.path.join(d, "users_state.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"users": 21}))
    with open(os.path.join(d, "audit.jsonl"), "w", encoding="utf-8") as f:
        f.write('{"line": 1}\n')
    with open(os.path.join(d, "halfwritten.json.tmp"), "w", encoding="utf-8") as f:
        f.write("{}")
    with open(os.path.join(d, "pw_fails.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps({PHONE_MARKER + "|203.0.113.9": {"fails": 3, "locked_until": None}}))
    return d


def _checks(check):
    """Every check, reported through check(name, ok). One implementation, two runners."""
    root = tempfile.mkdtemp(prefix="pw-excl-")
    old = os.environ.get("MANA_VIVAHA_STATE_DIR")
    try:
        d = _build_state(root)
        os.environ["MANA_VIVAHA_STATE_DIR"] = d
        files = backup39.state_files()
        names = [os.path.basename(fp) for fp in files]

        check("pw_fails.json is not in the backup set", "pw_fails.json" not in names)
        # the exclusion is the reason, not an absent file: it is there, and the
        # glob state_files() uses would match it
        check("the throttle state really exists on disk",
              os.path.isfile(os.path.join(d, "pw_fails.json")))
        check("an ordinary JSON store still rides", "users_state.json" in names)
        check("an ordinary JSONL store still rides", "audit.jsonl" in names)
        check("a half-written .tmp is skipped", "halfwritten.json.tmp" not in names)

        blob = b""
        for fp in files:
            with open(fp, "rb") as f:
                blob += f.read()
        check("no member phone number from the throttle state is in the staged bytes",
              PHONE_MARKER.encode() not in blob)
    finally:
        if old is None:
            os.environ.pop("MANA_VIVAHA_STATE_DIR", None)
        else:
            os.environ["MANA_VIVAHA_STATE_DIR"] = old
        shutil.rmtree(root, ignore_errors=True)


def main_run():
    passed = []
    failed = []

    def check(name, ok):
        print(("PASS " if ok else "FAIL ") + name)
        (passed if ok else failed).append(name)

    _checks(check)
    print("state-exclusions: %d passed, %d failed" % (len(passed), len(failed)))
    return 0 if not failed else 1


def test_state_exclusions():
    """pytest form: same checks, asserts instead of printed lines."""
    results = []
    _checks(lambda name, ok: results.append((name, ok)))
    failed = [name for name, ok in results if not ok]
    assert not failed, "failed: %s" % failed


if __name__ == "__main__":
    sys.exit(main_run())

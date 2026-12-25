#!/usr/bin/env python3
"""The CSRF gate is real for a cookie-authenticated member, proved in both directions.

WHY THIS FILE EXISTS. ci.yml's backend job pins MEMBER_COOKIE_SESSIONS to "0", so every
member write in this suite runs with the CSRF gate switched off. That opt-out is deliberate and
temporary, and it is also the reason a whole class of defect could sit in the gate unnoticed:
nothing in CI exercises the refusal.

So this file does not test the suite's own configuration. It spawns a child process with the
opt-out REMOVED, so the flag is on, and proves both directions there:
  - a cookie-authenticated POST with no double-submit header is refused with csrf_required;
  - the same POST with a matching cookie and header is accepted.
A gate that refuses nothing would fail the first. A gate that refuses everything would fail the
second. One test, both directions, and it runs under CI's pinned opt-out without changing it.

THE COUNT OF FILES STILL OPTING OUT, recorded here so it does not quietly grow:
  2026-12-25: 1 file - .github/workflows/ci.yml, one line, MEMBER_COOKIE_SESSIONS: "0".
The test recomputes the count and fails if it has grown past the number recorded for today.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RECORDED_OPTING_OUT = 1
RECORDED_ON = "2026-12-25"

CHILD = r'''
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(%(here)r)))
import hardening
import main
from testutil_client import TestClient

if not hardening.MEMBER_COOKIE_SESSIONS:
    print("FAIL the child process still has the opt-out: the flag was not removed")
    raise SystemExit(1)

uid = "MV-CSRF-PROOF"
main.DB_USERS.append({
    "tsap_id": uid, "full_name": "CSRF Proof", "gender": "Bride", "profile_for": "Bride",
    "phone": "9876500123", "age": 27, "status": "approved", "is_approved": True,
    "credits": 3, "plan": "FREE", "marital_status": "Never married",
})
main._reindex_users()
token = hardening.sign_token(uid)

client = TestClient(main.app)
client.cookies.set(hardening.MEMBER_SESSION_COOKIE, token)
body = {"tsap_id": uid, "age_min": 25, "age_max": 40}

refused = client.post("/api/profile/preferences", json=body)
ok_refusal = refused.status_code == 403 and refused.json().get("error") == "csrf_required"
print("tokenless POST ->", refused.status_code, refused.json().get("error"))

client.cookies.set(hardening.MEMBER_CSRF_COOKIE, "proof-token-123")
accepted = client.post("/api/profile/preferences", json=body,
                       headers={"x-csrf-token": "proof-token-123"})
ok_accept = accepted.status_code == 200 and accepted.json().get("success") is not False
print("token-ful POST ->", accepted.status_code)

if not ok_refusal:
    print("FAIL a cookie session with no CSRF token was not refused with csrf_required")
    raise SystemExit(1)
if not ok_accept:
    print("FAIL a cookie session with a matching CSRF token was not accepted:", accepted.text[:200])
    raise SystemExit(1)
print("CSRF BOTH DIRECTIONS PASS")
'''


def _child_env():
    env = os.environ.copy()
    env.pop("MEMBER_COOKIE_SESSIONS", None)   # remove the opt-out, so the gate is on
    env["APP_ENV"] = "test"
    env["PYTHONPATH"] = HERE
    return env


def _opting_out_files():
    found = []
    for root, _dirs, files in os.walk(os.path.dirname(HERE)):
        parts = set(os.path.normpath(root).split(os.sep))
        if parts & {".git", "node_modules", "__pycache__"}:
            continue
        for name in files:
            if not name.endswith((".yml", ".yaml")):
                continue
            path = os.path.join(root, name)
            try:
                text = open(path, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for line in text.splitlines():
                if "MEMBER_COOKIE_SESSIONS" in line and not line.lstrip().startswith("#"):
                    if '"0"' in line or "'0'" in line or "=0" in line:
                        found.append(os.path.relpath(path, os.path.dirname(HERE)))
    return sorted(set(found))


def main_():
    print("=== 1. the count of files still opting out ===")
    files = _opting_out_files()
    print("opting out:", files or "none")
    if len(files) > RECORDED_OPTING_OUT:
        print("FAIL %d files opt out, and %d were recorded on %s"
              % (len(files), RECORDED_OPTING_OUT, RECORDED_ON))
        return 1

    print("=== 2. both directions, in a child process with the opt-out removed ===")
    done = subprocess.run([sys.executable, "-c", CHILD % {"here": HERE}],
                          cwd=HERE, env=_child_env(), capture_output=True, text=True, timeout=120)
    sys.stdout.write(done.stdout)
    sys.stderr.write(done.stderr)
    if done.returncode != 0:
        print("FAIL the child process failed; the gate is not proved in both directions")
        return 1
    print("CSRF ENFORCEMENT ON A MEMBER SESSION: 2 checks pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main_())

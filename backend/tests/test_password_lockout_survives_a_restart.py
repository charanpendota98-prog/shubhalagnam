"""The password lockout must survive a restart, and must stay keyed on the pair.

A lockout that lives only in the process's memory is not a lockout: every deploy,
restart and crash hands the attacker a fresh five attempts. The throttle state is
written to its own file (main.PW_STATE_PATH) precisely so it outlives the process,
and main._pw_load_state() at import is the only thing that makes the file mean
anything. Nothing in the suite mentioned that file, that loader or PW_PAIRS, so a
change that dropped the loader would have gone green everywhere.

Two assertions, and the second is the one a restart test can miss:

1. Take a lockout in one process, exit, start a fresh process against the same
   state files, and the sixth attempt is still refused (429), not a fresh 401.
2. The lock is keyed on (phone, client address), not on the phone alone. A
   different client address is NOT locked. If someone simplifies the key to the
   phone, assertion 1 still passes and the throttle becomes a denial weapon
   against the real member - the exact failure the comment above PW_FAIL_LIMIT
   was written to prevent.

Each process is real: the child exits and a new interpreter loads main, so an
in-memory-only throttle cannot pass by being the same process. Both children
share one state root, which is what makes the second process read the first
process's file.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
PHOTO = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()
PHONE = "9700011122"
PASSWORD = "isolated-test-only"
LOCKED_CLIENT = "203.0.113.7"
OTHER_CLIENT = "198.51.100.9"

CHILD = r'''
import json, os, shutil, sys, tempfile
root = os.environ["LOCKOUT_ROOT"]
os.makedirs(root, exist_ok=True)
# isolate_test_stores() makes a fresh mkdtemp per call and deletes it at exit. Both
# children must share ONE root, so the factory returns the fixed path and the exit
# hook is disabled: this child is the thing being tested, not a disposable suite.
tempfile.mkdtemp = lambda *a, **k: root
shutil.rmtree = lambda *a, **k: None
sys.path.insert(0, os.environ["LOCKOUT_BACKEND"])
os.chdir(os.environ["LOCKOUT_BACKEND"])
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                  WA_TEST_FAST="0", MEMBER_COOKIE_SESSIONS="0")
from test_storage import isolate_test_stores
isolate_test_stores("pw-lockout-restart")
import main
from fastapi.testclient import TestClient

PHONE = os.environ["LOCKOUT_PHONE"]
PASSWORD = os.environ["LOCKOUT_PASSWORD"]
PHOTO = open(os.environ["LOCKOUT_PHOTO"], "rb").read()
mode = sys.argv[1]

def client_for(addr):
    return TestClient(main.app, raise_server_exceptions=False, client=(addr, 50000))

def wrong(addr, attempt):
    return client_for(addr).post("/api/auth/login-password",
                                 json={"phone": PHONE, "password": "wrong-%s" % attempt}).status_code

out = {"pw_state_path": main.PW_STATE_PATH}
if mode == "lock":
    c = client_for(os.environ["LOCKOUT_CLIENT"])
    form = {"gender": "Bride", "full_name": "Lockout Probe", "dob": "1998-01-15",
            "password": PASSWORD, "religion": "Hindu", "caste": "Reddy",
            "state": "TS", "district": "Hyderabad", "phone": PHONE,
            "photo_private": "true", "photo_consent_confirmed": "true",
            "consent_confirmed": "true"}
    reg = c.post("/api/register", data=form,
                 files={"photo_file": ("portrait.jpg", PHOTO, "image/jpeg")})
    out["register_status"] = reg.status_code
    out["attempts"] = [wrong(os.environ["LOCKOUT_CLIENT"], i) for i in range(1, 7)]
    out["pw_state_exists"] = os.path.exists(main.PW_STATE_PATH)
else:
    out["same_client"] = wrong(os.environ["LOCKOUT_CLIENT"], "after-restart")
    out["other_client"] = wrong(os.environ["OTHER_CLIENT"], "after-restart")
    out["pw_state_exists_after"] = os.path.exists(main.PW_STATE_PATH)
print(json.dumps(out))
'''


def _run(mode: str, root: str, client_addr: str) -> dict:
    env = dict(os.environ)
    env.update(
        LOCKOUT_ROOT=root,
        LOCKOUT_BACKEND=str(BACKEND),
        LOCKOUT_PHONE=PHONE,
        LOCKOUT_PASSWORD=PASSWORD,
        LOCKOUT_PHOTO=str(Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg"),
        LOCKOUT_CLIENT=client_addr,
        OTHER_CLIENT=OTHER_CLIENT,
    )
    proc = subprocess.run([sys.executable, "-c", CHILD, mode], env=env,
                          capture_output=True, text=True, timeout=180, cwd=str(BACKEND))
    if proc.returncode != 0:
        raise AssertionError("child %s failed rc=%s\nstdout:\n%s\nstderr:\n%s"
                             % (mode, proc.returncode, proc.stdout[-2000:], proc.stderr[-2000:]))
    line = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
    if not line:
        raise AssertionError("child %s printed no result\nstdout:\n%s\nstderr:\n%s"
                             % (mode, proc.stdout[-2000:], proc.stderr[-2000:]))
    return json.loads(line[-1])


@pytest.fixture(scope="module")
def lockout_state():
    root = tempfile.mkdtemp(prefix="pw-lockout-restart-")
    locked = _run("lock", root, LOCKED_CLIENT)
    # A fresh interpreter, against the files the first one left behind.
    after = _run("check", root, LOCKED_CLIENT)
    return {"root": root, "locked": locked, "after": after}


def test_the_throttle_state_reaches_its_file(lockout_state):
    """The lock is only survivable if it was written at all."""
    locked = lockout_state["locked"]
    assert locked.get("register_status") == 200, locked
    assert locked.get("attempts", [])[-1] == 429, (
        "the fifth wrong password did not lock the pair, so this test cannot prove "
        "anything about a restart: attempts=%r" % (locked.get("attempts"),))
    assert locked.get("pw_state_exists") is True, (
        "no throttle state file was written at %s" % (locked.get("pw_state_path"),))


def test_a_lockout_survives_a_restart(lockout_state):
    """The sixth attempt, in a NEW process, is still refused."""
    after = lockout_state["after"]
    assert after.get("same_client") == 429, (
        "the lockout did not survive the restart: the same client address got %r after "
        "the process exited and a new one loaded the state file at %s. Five fresh "
        "guesses per restart is not a lockout."
        % (after.get("same_client"), after.get("pw_state_path")))


def test_the_lock_is_keyed_on_the_pair_not_the_phone(lockout_state):
    """Another address is not refused by this one's lockout."""
    after = lockout_state["after"]
    assert after.get("other_client") != 429, (
        "a different client address is refused too, so the lock is keyed on the phone "
        "alone - that is the denial weapon the throttle comment says it avoids: any "
        "stranger can lock the real member out of their own account with five POSTs")

"""A login lockout must survive a process restart, or a deploy is a free five attempts.

The counter and the 15-minute lock used to live only in a module dict, so every restart -
and this site deploys most days - cleared every lockout on the site. An attacker does not
have to beat the control; they have to wait for the next release.

This program proves it with two processes, not with an assertion:

  PHASE A  a fresh process takes one (phone, client) pair to its lock over HTTP
  PHASE B  a second, independent process is asked for the same pair
           - the same address must still be refused 429   (the lock survived)
           - another address must still get in          (the lock is still pair-scoped)

Red on the code that keeps the counter in memory: phase B answers 401, not 429.

Run:  python3 test_login_throttle_persistence.py        (from backend/)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
PHONE = "9876500777"
RIGHT = "correct horse 7"
WRONG = "not the password 1"
LOCKED_CLIENT = "203.0.113.50"
OTHER_CLIENT = "203.0.113.51"

PHASE = r'''
import os, socket, sys, threading, time
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["TRUSTED_PROXY_CIDRS"] = "127.0.0.1/32"
sys.path.insert(0, ".")
from test_storage import isolate_test_stores
isolate_test_stores("pw-persist")
import httpx, uvicorn
import main

PHONE, RIGHT, WRONG = "9876500777", "correct horse 7", "not the password 1"
LOCKED_CLIENT, OTHER_CLIENT = "203.0.113.50", "203.0.113.51"
if not any(u.get("phone") == PHONE for u in main.DB_USERS):
    main.DB_USERS.append({"tsap_id": "TSAP-PERSIST", "phone": PHONE, "full_name": "Persist Test",
                          "gender": "Male", "caste": "Test", "status": "active",
                          "password_hash": main._hash_password(RIGHT),
                          "dob": "1996-01-01", "district": "Hyderabad", "state": "Telangana"})

s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
base = "http://127.0.0.1:%d" % port
server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port,
                                       log_level="warning", access_log=False, workers=1))
threading.Thread(target=server.run, daemon=True).start()
deadline = time.time() + 90
while time.time() < deadline:
    try:
        if httpx.get(base + "/api/health", timeout=1.0).status_code == 200:
            break
    except Exception:
        time.sleep(0.3)

def login(password, client):
    return httpx.post(base + "/api/auth/login-password", json={"phone": PHONE, "password": password},
                      headers={"X-Forwarded-For": client}, timeout=30.0).status_code

phase = sys.argv[1]
if phase == "A":
    codes = [login(WRONG, LOCKED_CLIENT) for _ in range(5)]
    print("PHASE_A_WRONG", codes)
    print("PHASE_A_SIXTH", login(WRONG, LOCKED_CLIENT))
    print("STATE_FILE_EXISTS", os.path.exists(getattr(main, "PW_STATE_PATH", "")))
else:
    print("PHASE_B_SAME_ADDRESS", login(RIGHT, LOCKED_CLIENT))
    print("PHASE_B_OTHER_ADDRESS", login(RIGHT, OTHER_CLIENT))
server.should_exit = True
time.sleep(0.4)
'''


def run_phase(phase: str, state_file: Path, timeout: int = 120):
    env = os.environ.copy()
    env.update({
        "APP_ENV": "test",
        "OTP_DEV_MODE": "true",
        "TRUSTED_PROXY_CIDRS": "127.0.0.1/32",
        "TSAP_PW_FAIL_FILE": str(state_file),
        "PYTHONPATH": str(BACKEND) + os.pathsep + env.get("PYTHONPATH", ""),
    })
    result = subprocess.run([sys.executable, "-c", PHASE, phase], cwd=BACKEND, env=env,
                            capture_output=True, text=True, timeout=timeout)
    return result


PASS, FAIL, FAILED = 0, 0, []


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  FAIL  {name} :: {str(extra)[:400]}")


def main_run():
    with tempfile.TemporaryDirectory(prefix="pw-persist-test-") as folder:
        state_file = Path(folder) / "state" / "pw_fails.json"

        print("\n=== PHASE A  a fresh process takes the pair to its lock ===")
        a = run_phase("A", state_file)
        out_a = (a.stdout or "") + (a.stderr or "")
        check("phase A completed", a.returncode == 0, out_a[-400:])
        check("phase A locked the pair on the sixth attempt", "PHASE_A_SIXTH 429" in out_a,
              [line for line in out_a.splitlines() if line.startswith("PHASE_A")])
        check("phase A wrote a durable state file", "STATE_FILE_EXISTS True" in out_a,
              [line for line in out_a.splitlines() if line.startswith("STATE_FILE")])
        check("the state file is on disk", state_file.exists(), str(state_file))

        print("\n=== PHASE B  an independent process is asked for the same pair ===")
        b = run_phase("B", state_file)
        out_b = (b.stdout or "") + (b.stderr or "")
        check("phase B completed", b.returncode == 0, out_b[-400:])
        check("the lock survived the restart: the same address is still refused 429",
              "PHASE_B_SAME_ADDRESS 429" in out_b,
              [line for line in out_b.splitlines() if line.startswith("PHASE_B")])
        check("the lock is still pair-scoped: another address can sign in",
              "PHASE_B_OTHER_ADDRESS 200" in out_b,
              [line for line in out_b.splitlines() if line.startswith("PHASE_B")])


if __name__ == "__main__":
    main_run()
    print(f"\n{PASS} passed, {FAIL} failed")
    if FAILED:
        print("failed:", "; ".join(FAILED))
    sys.exit(1 if FAIL else 0)

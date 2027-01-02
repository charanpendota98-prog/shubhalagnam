"""The throttle's durable write must not run on the event loop.

_pw_fail() and _pw_clear() both end in _pw_save_state_locked(): an atomic replace with an
fsync that serialises the whole pair table. Measured in process on this tree, that write costs
0.33 ms with a handful of pairs and 57 ms median / 99 ms max at the table's cap, because it
rewrites a 2 MB file. The cap is not an edge case - it is the state a password flood creates -
so the throttle's durability used to land on the event loop precisely when the throttle
mattered most, blocking every other request on the worker for the duration.

  PART 1  a failed login through the real route
          -> the durable write does NOT run on the event-loop thread
  PART 2  a successful login through the real route
          -> the same, for the write _pw_clear() makes
  PART 3  the write still happens once per attempt, and still under _PW_LOCK, so mutation and
          write remain one step rather than two
  PART 4  the throttle still counts what it counted: five wrong, then a 429
  PART 5  structural: the route awaits the async wrappers instead of calling the sync ones
  PART 6  a write forced to take 300 ms does not make a cheap GET wait for it - the part that
          measures what a member feels, and the part that cannot pass on a quiet box

PARTs 1 and 2 were RED before the change: the write ran on the loop thread. PARTs 3-5 guard
the behaviour the move must not alter. Nothing here changes a threshold, a window or a key.

Run:  python3 test_throttle_write_offloop.py        (from backend/)
"""
import ast
import os
import pathlib
import socket
import sys
import threading
import time

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["TRUSTED_PROXY_CIDRS"] = "127.0.0.1/32"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("throttle-write-offloop")

import httpx  # noqa: E402
import uvicorn  # noqa: E402

import main  # noqa: E402

PASS, FAIL, FAILED = 0, 0, []
PHONE = "9812345675"
RIGHT = "correct horse 7"
WRONG = "not the password 1"


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS", name)
    else:
        FAIL += 1
        FAILED.append(name)
        print("FAIL", name)
    if extra is not None:
        print("     ", extra)


# A test-only route that reports the thread the event loop runs on, so "was this the loop
# thread" is measured rather than assumed.
@main.app.get("/__loop_thread")
async def _loop_thread():
    return {"ident": threading.get_ident(), "name": threading.current_thread().name}


if not any(u.get("phone") == PHONE for u in main.DB_USERS):
    main.DB_USERS.append({"tsap_id": "TSAP-WRITEOFF", "phone": PHONE, "full_name": "Write Probe",
                          "gender": "Male", "caste": "Test", "status": "active",
                          "password_hash": main._hash_password(RIGHT), "dob": "1996-01-01",
                          "district": "Hyderabad", "state": "Telangana"})

s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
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

loop_ident = httpx.get(base + "/__loop_thread", timeout=5.0).json()["ident"]
print("event loop runs on thread ident %s" % loop_ident)

# Record every durable write: which thread made it, and whether the throttle lock was held.
writes = []
real_save = main._pw_save_state_locked


def recording_save():
    writes.append({"ident": threading.get_ident(),
                   "name": threading.current_thread().name,
                   "locked": main._PW_LOCK._is_owned()})
    return real_save()


main._pw_save_state_locked = recording_save


def login(password, client):
    return httpx.post(base + "/api/auth/login-password",
                      json={"phone": PHONE, "password": password},
                      headers={"X-Forwarded-For": client}, timeout=60.0).status_code


cheap_client = httpx.Client(timeout=30.0)


def cheap_health():
    """One plain GET, timed. /api/health is a sync route: it needs the loop to be dispatched
    AND to send its response, so a loop blocked by a write delays it whatever thread the
    route itself runs on."""
    t = time.perf_counter()
    cheap_client.get(base + "/api/health").raise_for_status()
    return (time.perf_counter() - t) * 1000


# ---------------------------------------------------------------------------
# PART 1 - a failed login's write does not run on the loop thread
# ---------------------------------------------------------------------------
print("PART 1  a failed login's durable write")
writes.clear()
code = login(WRONG, "203.0.113.220")
print("        POST wrong password -> %s; writes: %s"
      % (code, [(w["name"], w["ident"] == loop_ident) for w in writes]))
check("the failed attempt wrote its state", bool(writes), "writes=%d" % len(writes))
check("the write did not run on the event-loop thread",
      bool(writes) and all(w["ident"] != loop_ident for w in writes),
      "threads=%s loop=%s" % ([(w["name"], w["ident"]) for w in writes], loop_ident))
check("and it ran on the pw-hash pool",
      bool(writes) and all(w["name"].startswith("pw-hash") for w in writes),
      "threads=%s" % [w["name"] for w in writes])


# ---------------------------------------------------------------------------
# PART 2 - a successful login's write does not run on the loop thread either
# ---------------------------------------------------------------------------
print("PART 2  a successful login's durable write")
writes.clear()
code = login(RIGHT, "203.0.113.221")
print("        POST right password -> %s; writes: %s"
      % (code, [(w["name"], w["ident"] == loop_ident) for w in writes]))
check("the successful login cleared and wrote", bool(writes), "writes=%d" % len(writes))
check("the clear's write did not run on the event-loop thread",
      bool(writes) and all(w["ident"] != loop_ident for w in writes),
      "threads=%s loop=%s" % ([(w["name"], w["ident"]) for w in writes], loop_ident))


# ---------------------------------------------------------------------------
# PART 3 - one step, not two: the write still happens with the lock held
# ---------------------------------------------------------------------------
print("PART 3  mutation and write stay one step")
check("every recorded write was made with the throttle lock held",
      bool(writes) and all(w["locked"] for w in writes),
      "locked=%s" % [w["locked"] for w in writes])


# ---------------------------------------------------------------------------
# PART 4 - the throttle still counts what it counted
# ---------------------------------------------------------------------------
print("PART 4  five wrong, then a refusal")
with main._PW_LOCK:
    main.PW_PAIRS.clear()
    main.PW_PHONE_FAILS.clear()
main._PW_SWEEP_AT = None
codes = [login(WRONG, "203.0.113.230") for _ in range(main.PW_FAIL_LIMIT + 1)]
print("        codes: %s" % codes)
check("five wrong passwords are counted and the sixth is refused",
      codes == [401] * main.PW_FAIL_LIMIT + [429],
      "codes=%s" % codes)


# ---------------------------------------------------------------------------
# PART 5 - structural: the route awaits the wrappers, it does not call the sync ones
# ---------------------------------------------------------------------------
print("PART 5  the route does not call the blocking form")
tree = ast.parse(pathlib.Path(main.__file__).read_text(encoding="utf-8"))
route = next((n for n in ast.walk(tree)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
              and n.name == "auth_login_password"), None)
check("the login route was found in the source", route is not None)
direct, awaited = [], []
if route is not None:
    for node in ast.walk(route):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in ("_pw_fail", "_pw_clear"):
                direct.append((node.func.id, node.lineno))
        if isinstance(node, ast.Await) and isinstance(node.value, ast.Call) \
                and isinstance(node.value.func, ast.Name):
            awaited.append(node.value.func.id)
print("        direct calls: %s   awaited: %s" % (direct, awaited))
check("the route makes no blocking throttle call on the loop",
      not direct, "direct=%s" % direct)
check("and it awaits the off-loop wrappers",
      "_pw_fail_async" in awaited, "awaited=%s" % awaited)

# ---------------------------------------------------------------------------
# PART 6 - force the write to be SLOW, then assert the cheap endpoint is not
# ---------------------------------------------------------------------------
# PARTs 1-2 say where the write runs, which is a fact about threads. This part is the one
# that measures what a member feels, and it is written so it cannot pass on a quiet box
# with the write still on the loop: the write is made artificially slow (a 300 ms sleep
# inside it, before the real save), so if it runs on the loop every request on the worker
# waits behind it, and if it runs on the pool nothing does.
print("PART 6  a slow durable write does not slow a cheap endpoint")
SLOW_SECONDS = 0.30
writing = threading.Event()

def slow_save():
    writing.set()
    time.sleep(SLOW_SECONDS)
    return real_save()

main._pw_save_state_locked = slow_save
login_code = {}

def failing_login():
    login_code["code"] = login(WRONG, "203.0.113.240")

writer = threading.Thread(target=failing_login)
writer.start()
started = writing.wait(10.0)
check("the slow write started, so the endpoint below is timed against it", started,
      "started=%s" % started)
cheap_ms = None
if started:
    cheap_ms = cheap_health()
writer.join(timeout=30.0)
print("        slow write running %.0f ms; cheap GET during it: %.1f ms; login -> %s"
      % (SLOW_SECONDS * 1000, cheap_ms if cheap_ms is not None else -1, login_code.get("code")))
check("the failed login completed and its write ran",
      login_code.get("code") == 401, "code=%s" % login_code.get("code"))
# THE BAR IS SET FROM MEASUREMENT, NOT FROM COMFORT. On the CI runner a single cheap GET
# through uvicorn costs about 100-112 ms on its own, measured: four gate runs on 2027-01-01
# produced 111.1, 100.5, 103.3 and 111.6 ms for this assertion, and ten baseline GETs with
# nothing in flight measured the same range. A 100 ms bar therefore sat INSIDE the runner's
# per-request cost: it fired on variance rather than on blocking, and it made every branch
# red on a path most of them never touched.
#
# What the test can actually detect is the gap between the two regimes: a write on the event
# loop makes the GET wait for the whole forced 300 ms sleep, and a write off the loop leaves
# it at its ordinary cost. A bar anywhere between them still fails a blocked write. 200 ms
# sits in that gap and above every number measured so far, with the margin on the side where
# a real regression would show up.
PART6_BAR_MS = 200.0

check("a cheap GET during a %.0f ms write is not made to wait for it" % (SLOW_SECONDS * 1000),
      cheap_ms is not None and cheap_ms < PART6_BAR_MS,
      "cheap GET took %.1f ms while the write was running (the write is %.0f ms)"
      % (cheap_ms if cheap_ms is not None else -1, SLOW_SECONDS * 1000))
main._pw_save_state_locked = recording_save

server.should_exit = True
main._pw_save_state_locked = real_save

print()
print("checks passed: %d   failed: %d" % (PASS, FAIL))
if FAILED:
    for name in FAILED:
        print("FAILED:", name)
    sys.exit(1)
print("OK: the throttle's durable write runs off the event loop, and the throttle is unchanged")

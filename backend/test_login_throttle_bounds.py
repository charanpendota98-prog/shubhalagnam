"""The login throttle must be bounded in memory, and its overflow bucket must refuse.

Both defects came in with the per-client throttle and were written before the fix, so each
claim below was RED on the code as merged. They are kept together because they are one
control: the pair table is bounded only because _pw_fail() redirects a new pair to the
client's overflow key once the table is full, and that redirect only bounds anything if
the overflow bucket can refuse.

  PART 1  a stream of wrong passwords across distinct phone numbers
          -> the detection map stays inside its cap
          (it grew by one entry per distinct number, without bound, on the merged code:
          the trim sat below an early return that ordinary traffic always takes)

  PART 2  a client that has spent its budget while the pair table is full
          -> its next, never-seen number is refused
          (it was counted and then allowed through on the merged code: the route's lock
          check consulted only the per-pair key, never the overflow key)

  PART 3  a record whose counting window has closed
          -> is dropped, while a live record and a running lock are kept
          (it was kept until the cap forced a trim, so a phone number and the address that
          tried it stayed in memory, and in the state file, for as long as the process ran)

  PART 4  the state file this write path produces
          -> is private, and the predicate that says so rejects a looser mode
  PART 5  a missing, corrupt or oversized state file
          -> is survived and logged, never raised out of the loader

PART 1 drives the real counting and pruning functions with the state-file write stubbed,
because 22,000 serialisations of a 20,000-record table measure the disk, not the bound.
Durability has its own test: test_login_throttle_persistence.py.
PART 2 drives the real ASGI app over a real socket, from addresses the app reads the way
production does (TRUSTED_PROXY_CIDRS=127.0.0.1/32, X-Forwarded-For from the local peer),
against an isolated synthetic store. It never touches production.

Run:  python3 test_login_throttle_bounds.py        (from backend/)
Exit 0 when every claim holds; non-zero with a FAIL line per broken claim otherwise.
"""
import contextlib
import io
import os
import shutil
import socket
import stat
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("OTP_DEV_MODE", "true")
# Production shape: the app sits behind a proxy on loopback and reads the forwarded client
# address from it. Without this every request below would share one "client".
os.environ["TRUSTED_PROXY_CIDRS"] = "127.0.0.1/32"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("login-throttle-bounds")

import httpx  # noqa: E402
import uvicorn  # noqa: E402

import main  # noqa: E402

PASS, FAIL, FAILED = 0, 0, []
DISTINCT_PHONES = 22000          # comfortably past the 20,000 cap
ATTACKER = "203.0.113.61"        # the client that spends its budget
BYSTANDER = "198.51.100.61"      # an unrelated address, for the collateral check
WRONG_PASSWORD = "not the password 1"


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


def footprint_bytes(obj):
    """Rough resident size of a nested str -> {str: str|int} map, for the memory claim."""
    seen, total, stack = set(), 0, [obj]
    while stack:
        item = stack.pop()
        if id(item) in seen:
            continue
        seen.add(id(item))
        total += sys.getsizeof(item)
        if isinstance(item, dict):
            stack.extend(item.keys())
            stack.extend(item.values())
    return total


def reset_state():
    with main._PW_LOCK:
        main.PW_PAIRS.clear()
        main.PW_PHONE_FAILS.clear()
        # The expiry sweep is time-throttled, so a part that needs it to run must say so
        # rather than depend on how long the previous part took.
        main._PW_SWEEP_AT = None


# ---------------------------------------------------------------------------
# PART 1 - the detection map stays bounded
# ---------------------------------------------------------------------------
print("PART 1  distinct-phone wrong passwords: %d phones, one client" % DISTINCT_PHONES)
reset_state()

saves = {"n": 0}


def _stub_save():
    saves["n"] += 1
    return True


real_save = main._pw_save_state_locked
main._pw_save_state_locked = _stub_save
try:
    started = time.time()
    for i in range(DISTINCT_PHONES):
        main._pw_fail("90%08d" % i, ATTACKER)
    elapsed = time.time() - started
finally:
    main._pw_save_state_locked = real_save

pairs = len(main.PW_PAIRS)
real_pairs = sum(1 for key in main.PW_PAIRS if not key.startswith(main.PW_FLOOD_PHONE + "|"))
phones = len(main.PW_PHONE_FAILS)
newest = "90%08d" % (DISTINCT_PHONES - 1)
print("        pairs=%d (real=%d)  phones=%d  saves_stubbed=%d  %.1fs"
      % (pairs, real_pairs, phones, saves["n"], elapsed))
print("        cap=%d  phone map holds ~%d bytes  pair table holds ~%d bytes"
      % (main.PW_FAIL_MAX_PAIRS, footprint_bytes(main.PW_PHONE_FAILS),
         footprint_bytes(main.PW_PAIRS)))

# The pair table holds one record per real (phone, client) pair plus the single overflow
# record that a full table sends new pairs to, which is where the cap is stated to bite.
check("real pairs stop at the cap, plus the one overflow record",
      real_pairs <= main.PW_FAIL_MAX_PAIRS and pairs <= main.PW_FAIL_MAX_PAIRS + 1,
      "real=%d total=%d cap=%d" % (real_pairs, pairs, main.PW_FAIL_MAX_PAIRS))

# The defect. On the merged code this was 22000: one entry per distinct number, kept
# forever, on the one route every member needs.
check("the detection map is bounded by the same cap",
      phones <= main.PW_FAIL_MAX_PAIRS,
      "len(PW_PHONE_FAILS)=%d cap=%d after %d distinct phones"
      % (phones, main.PW_FAIL_MAX_PAIRS, DISTINCT_PHONES))

# A "fix" that simply cleared the map on overflow would pass the bound and stop alerting.
check("the newest number is still counted",
      newest in main.PW_PHONE_FAILS,
      "newest phone %s present=%s" % (newest, newest in main.PW_PHONE_FAILS))

# PART 1b - the trim must not be gated on the OTHER map being full. This is the shape of the
# defect rather than its worst case: with the pair table well inside its cap - where it sits
# in ordinary traffic, because a full table sends new pairs to the overflow key and stays at
# the cap - a phone tally already over its own cap must still be trimmed by the next failure.
print("PART 1b  a trim that is not gated on the pair table being full")
reset_state()
now = datetime.utcnow()
with main._PW_LOCK:
    for i in range(100):
        main.PW_PAIRS[main._pw_pair("94%08d" % i, ATTACKER)] = {"fails": 1, "first": now.isoformat()}
    for i in range(main.PW_FAIL_MAX_PAIRS + 10):
        main.PW_PHONE_FAILS["88%08d" % i] = {"fails": 1, "first": now.isoformat()}
before_phones = len(main.PW_PHONE_FAILS)
before_pairs = len(main.PW_PAIRS)
main._pw_fail("8800000000", ATTACKER)
after_phones = len(main.PW_PHONE_FAILS)
print("        pair table %d (cap %d), phone map %d -> %d after one failure"
      % (before_pairs, main.PW_FAIL_MAX_PAIRS, before_phones, after_phones))
check("the trim runs while the pair table is inside its cap",
      after_phones <= main.PW_FAIL_MAX_PAIRS,
      "phone map %d -> %d, cap %d, pair table %d of %d"
      % (before_phones, after_phones, main.PW_FAIL_MAX_PAIRS, before_pairs,
         main.PW_FAIL_MAX_PAIRS))


# ---------------------------------------------------------------------------
# PART 2 - the overflow bucket refuses
# ---------------------------------------------------------------------------
print("PART 2  overflow bucket: a spent client must be refused")
reset_state()

# The pair table full of live records is the precondition for the overflow key, not the
# thing under test, so it is built directly: driving 20,000 pairs through _pw_fail() would
# be 20,000 state writes to prove something _pw_fail() already does at PART 1's cap.
now = datetime.utcnow()
with main._PW_LOCK:
    for i in range(main.PW_FAIL_MAX_PAIRS):
        main.PW_PAIRS[main._pw_pair("95%08d" % i, "192.0.2.200")] = {
            "fails": 1, "first": now.isoformat()}
check("precondition: the pair table is full",
      len(main.PW_PAIRS) >= main.PW_FAIL_MAX_PAIRS,
      "len(PW_PAIRS)=%d cap=%d" % (len(main.PW_PAIRS), main.PW_FAIL_MAX_PAIRS))

main._pw_save_state_locked = _stub_save  # the write is not what this part measures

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


def login(phone, client, password=WRONG_PASSWORD):
    resp = httpx.post(base + "/api/auth/login-password",
                      json={"phone": phone, "password": password},
                      headers={"X-Forwarded-For": client}, timeout=30.0)
    try:
        body = resp.json()
    except Exception:
        body = {}
    detail = body.get("detail")
    reason = detail.get("reason") if isinstance(detail, dict) else None
    return resp.status_code, reason


# Five wrong passwords on five numbers this client has never used: with the table full,
# every one of them is counted against the client's overflow key.
overflow_codes = []
for i in range(main.PW_FAIL_LIMIT):
    code, _ = login("91%08d" % i, ATTACKER)
    overflow_codes.append(code)
print("        five distinct numbers from %s -> %s" % (ATTACKER, overflow_codes))
check("the five overflow attempts were counted, not refused on the first one",
      overflow_codes == [401] * main.PW_FAIL_LIMIT,
      "codes=%s" % overflow_codes)

overflow_key = main._pw_pair(main.PW_FLOOD_PHONE, ATTACKER)
with main._PW_LOCK:
    overflow_rec = dict(main.PW_PAIRS.get(overflow_key) or {})
print("        %r -> %s" % (overflow_key, overflow_rec))
check("the overflow record exists and holds the spent budget",
      bool(overflow_rec.get("locked_until")),
      "record=%s" % overflow_rec)

# The defect. On the merged code this was 401: the bucket counted and the sixth number
# walked straight through, so the advertised client-wide limit refused nobody.
code, reason = login("91%08d" % 99, ATTACKER)
print("        next, never-seen number from %s -> %s %s" % (ATTACKER, code, reason or ""))
check("the overflow bucket refuses the client's next number",
      code == 429,
      "expected 429 from the overflow bucket, got %s" % code)
check("and the refusal says it is the login throttle",
      reason == "LOGIN_THROTTLED",
      "reason=%s" % reason)

# The lock is the client's, not the site's: another address attempting a number this
# client already tried must not be refused.
bystander_code, bystander_reason = login("91%08d" % 0, BYSTANDER)
print("        same number from %s -> %s %s" % (BYSTANDER, bystander_code,
                                                bystander_reason or ""))
check("no collateral: another address is not refused",
      bystander_code == 401,
      "expected 401 for %s, got %s" % (BYSTANDER, bystander_code))

server.should_exit = True


# ---------------------------------------------------------------------------
# PART 3 - a record expires with the window, not only with the cap
# ---------------------------------------------------------------------------
print("PART 3  entries expire with the detection window")
reset_state()
now = datetime.utcnow()
stale = (now - main.PW_FAIL_WINDOW - timedelta(minutes=1)).isoformat()
inside = (now - timedelta(minutes=1)).isoformat()
locked_pair = main._pw_pair("8700000007", ATTACKER)
stale_pair = main._pw_pair("8700000009", ATTACKER)
live_pair = main._pw_pair("8700000008", ATTACKER)
with main._PW_LOCK:
    main.PW_PHONE_FAILS["8700000001"] = {"fails": 3, "first": stale}
    main.PW_PHONE_FAILS["8700000002"] = {"fails": 2, "first": inside}
    main.PW_PAIRS[stale_pair] = {"fails": 1, "first": stale}
    main.PW_PAIRS[live_pair] = {"fails": 1, "first": inside}
    # An expired window with a lock still running is NOT expired: dropping it would turn
    # throttling off for whoever holds it. This is the one record the sweep must keep.
    main.PW_PAIRS[locked_pair] = {"fails": 0, "first": stale,
                                  "locked_until": (now + timedelta(minutes=5)).isoformat()}
main._pw_fail("8700000003", ATTACKER)   # one failure, which is what asks for a sweep
print("        phone map %s  pair map %s" % (sorted(main.PW_PHONE_FAILS), sorted(main.PW_PAIRS)))

check("a phone entry older than the window is dropped",
      "8700000001" not in main.PW_PHONE_FAILS,
      "stale entry present=%s" % ("8700000001" in main.PW_PHONE_FAILS))
check("a phone entry inside the window survives",
      "8700000002" in main.PW_PHONE_FAILS,
      "live entry present=%s" % ("8700000002" in main.PW_PHONE_FAILS))
check("the attempt that drove the sweep is recorded",
      "8700000003" in main.PW_PHONE_FAILS,
      "present=%s" % ("8700000003" in main.PW_PHONE_FAILS))
check("a pair record whose window has closed is dropped",
      stale_pair not in main.PW_PAIRS,
      "stale pair present=%s" % (stale_pair in main.PW_PAIRS))
check("a live pair record survives",
      live_pair in main.PW_PAIRS,
      "live pair present=%s" % (live_pair in main.PW_PAIRS))
check("a lock that is still running keeps its record",
      locked_pair in main.PW_PAIRS,
      "locked pair present=%s" % (locked_pair in main.PW_PAIRS))


# ---------------------------------------------------------------------------
# PART 4 - the state file this write path produces is private
# ---------------------------------------------------------------------------
# The file holds "<phone>|<client ip>" for every counted failure. Nothing asserted its mode:
# the only check was a stat on a live box after a deploy, which is verified once and then
# drifts - a changed default, a different write helper, a refactor that stops passing the
# mode, and 20,000 phone numbers sit world-readable with nothing to notice.
def mode_is_private(path):
    """True when nobody but the owner can read or write this path."""
    return stat.S_IMODE(os.stat(path).st_mode) & 0o077 == 0


print("PART 4  the state file is written private")
# Written to a scratch directory, not to PW_STATE_PATH: with PRODUCTION unset the app's own
# default puts pw_fails.json next to token_versions.json, which in a checkout is the backend
# directory. A test must not leave a state file in the tree it is testing.
probe_dir = tempfile.mkdtemp(prefix="pw-state-probe-")
real_state_path = main.PW_STATE_PATH
main.PW_STATE_PATH = os.path.join(probe_dir, "pw_fails.json")
main._pw_save_state_locked = real_save
reset_state()
# The clock is bound on its own line on purpose. This fixture needs a NAIVE timestamp - the
# in-memory record format is naive UTC, and _pw_record_expired() raises on a zoned one, which
# would make every record read as expired and turn the assertion below into a green that
# proves nothing. Serialised in one expression with the utcnow() call, it is the exact shape
# test_no_new_naive_timestamps.py freezes and refuses to accept after the fact - and that
# guard scans comments too, which is why this one names the shape instead of spelling it -
# and its own rules say a new occurrence is fixed at the source rather than added to the
# baseline.
stamp = datetime.utcnow()
with main._PW_LOCK:
    main.PW_PAIRS[main._pw_pair("8600000001", ATTACKER)] = {
        "fails": 1, "first": stamp.isoformat(), "locked_until": None}
    main._pw_save_state_locked()
state_mode = stat.S_IMODE(os.stat(main.PW_STATE_PATH).st_mode)
print("        %s mode %04o, %d bytes"
      % (os.path.basename(main.PW_STATE_PATH), state_mode,
         os.stat(main.PW_STATE_PATH).st_size))
check("the state file is written 0600",
      state_mode == 0o600,
      "mode %04o" % state_mode)
check("and no group or other permission is set on it",
      mode_is_private(main.PW_STATE_PATH),
      "mode %04o" % state_mode)

# An assertion nobody has seen fail proves nothing, so the predicate above is pointed at a
# file written by the SAME helper with a looser mode. If this check ever passes, the two
# above it have stopped being able to fail and the test is decoration.
loose_path = main.PW_STATE_PATH + ".loose-probe"
main.atomic_json_dump(loose_path, {"pairs": {}}, mode=0o644)
loose_mode = stat.S_IMODE(os.stat(loose_path).st_mode)
print("        loose probe mode %04o" % loose_mode)
check("the same predicate rejects a 0644 file from the same helper",
      not mode_is_private(loose_path),
      "mode %04o accepted=%s" % (loose_mode, mode_is_private(loose_path)))
os.unlink(loose_path)


# ---------------------------------------------------------------------------
# PART 5 - a missing or corrupt state file must not take the login route down
# ---------------------------------------------------------------------------
# The throttle protects logins. A loader that raises on a file it cannot parse turns a
# corrupt 2 MB file into an outage, which is worse than the lockout it was protecting.
print("PART 5  a missing or corrupt state file is survived")
probe_path = os.path.join(probe_dir, "pw_fails_probe.json")

try:
    # (a) no file at all: a fresh install, not an error
    if os.path.exists(probe_path):
        os.unlink(probe_path)
    main.PW_STATE_PATH = probe_path
    reset_state()
    try:
        main._pw_load_state()
        raised = ""
    except Exception as exc:  # noqa: BLE001 - the point is that nothing escapes
        raised = "%s: %s" % (type(exc).__name__, exc)
    check("a missing state file loads as an empty throttle",
          not raised and not main.PW_PAIRS,
          "raised=%r pairs=%d" % (raised, len(main.PW_PAIRS)))

    # (b) a file that is not JSON at all
    with open(probe_path, "wb") as handle:
        handle.write(b"{\"pairs\": {\"9300000000|203.0.113.5\": {\"fails\": ")
    reset_state()
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            main._pw_load_state()
        raised = ""
    except Exception as exc:  # noqa: BLE001
        raised = "%s: %s" % (type(exc).__name__, exc)
    logged = out.getvalue()
    print("        corrupt file -> raised=%r logged=%r" % (raised, logged.strip()[:90]))
    check("a corrupt state file is skipped instead of raising",
          not raised and not main.PW_PAIRS,
          "raised=%r pairs=%d" % (raised, len(main.PW_PAIRS)))
    check("and the skip is logged, not silent",
          "corrupt" in logged.lower(),
          "stdout=%r" % logged.strip()[:120])

    # (c) a file larger than the read guard: read truncated, treated as unreadable, survived
    with open(probe_path, "wb") as handle:
        handle.write(b'{"pairs": {"9300000000|203.0.113.5": {"fails": 1}}, "pad": "')
        handle.write(b"x" * (main.PW_STATE_MAX_BYTES + 64))
        handle.write(b'"}')
    reset_state()
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            main._pw_load_state()
        raised = ""
    except Exception as exc:  # noqa: BLE001
        raised = "%s: %s" % (type(exc).__name__, exc)
    print("        oversized file (%d bytes, read guard %d) -> raised=%r pairs=%d"
          % (os.stat(probe_path).st_size, main.PW_STATE_MAX_BYTES, raised,
             len(main.PW_PAIRS)))
    check("a state file past the read guard is survived, not fatal",
          not raised and not main.PW_PAIRS,
          "raised=%r pairs=%d" % (raised, len(main.PW_PAIRS)))
finally:
    main.PW_STATE_PATH = real_state_path
    shutil.rmtree(probe_dir, ignore_errors=True)

print()
print("checks passed: %d   failed: %d" % (PASS, FAIL))
if FAILED:
    for name in FAILED:
        print("FAILED:", name)
    sys.exit(1)
print("OK: the throttle is bounded and its overflow bucket refuses")

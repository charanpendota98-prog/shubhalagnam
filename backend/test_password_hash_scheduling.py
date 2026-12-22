"""Password hashing must not hold the event loop, and must not spawn unbounded threads.

One PBKDF2-HMAC-SHA256 hash at the repo's 600,000 iterations is pure CPU: ~113 ms on a
2.9 GHz Xeon core, ~757 ms measured on the live 1/8-core VM. The backend runs a single
uvicorn worker, so any hash computed on the event loop freezes every other request that
worker would serve, for its whole duration.

This program starts one uvicorn worker (the production shape) and measures a cheap
endpoint (/api/health) while password work is in flight:

  PART 1  a cheap request while a registration is hashing  -> must stay under a stated ceiling
  PART 2  cheap-endpoint p95 during a 10-login burst       -> printed before/after pair
  PART 3  the hashing pool is bounded                      -> burst queues, threads do not spawn
  PART 4  behaviour is unchanged                           -> format, legacy hashes, wrong/right login

Run:  python3 test_password_hash_scheduling.py     (from backend/)
"""
import json
import os
import socket
import statistics
import sys
import threading
import time

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("password-hash-scheduling")

import httpx  # noqa: E402
import uvicorn  # noqa: E402

import main  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

PASS, FAIL, FAILED = 0, 0, []
REPORT = {}


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  FAIL  {name} :: {str(extra)[:300]}")


def section(title):
    print(f"\n=== {title} ===")


# ---------------------------------------------------------------------------
# One uvicorn worker, exactly like production (ecosystem.config.js runs one process).
# ---------------------------------------------------------------------------
def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


PORT = _free_port()
BASE = f"http://127.0.0.1:{PORT}"
_server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=PORT,
                                        log_level="warning", access_log=False, workers=1))
_thread = threading.Thread(target=_server.run, daemon=True)
_thread.start()

_deadline = time.time() + 60
while time.time() < _deadline:
    try:
        if httpx.get(BASE + "/api/health", timeout=1.0).status_code == 200:
            break
    except Exception:
        time.sleep(0.1)
else:
    raise SystemExit("server did not start")

REGISTER_BASE = {
    "height": "5'5\"", "dob": "1999-06-01", "education": "BTech", "job": "Nurse",
    "salary": "40k", "state": "TS", "district": "Hyderabad", "religion": "Hindu",
    "caste": "Yadav", "gender": "Bride", "age": "27", "marital_status": "Pelli Kaledu",
    "family_status": "Middle Class", "consent_confirmed": "true",
    "photo_consent_confirmed": "true",
    "about_myself": ("Nenu staff nurse ni, Bhongir lo untanu. Simple family, manchi values. "
                     "Life partner kosam chustunnanu."),
}


def register(phone, password, name="Hash Schedule Member", registration_key=""):
    data = dict(REGISTER_BASE, phone=phone, password=password, full_name=name)
    if registration_key:
        data["registration_key"] = registration_key
    files = {"photo_file": ("test-profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")}
    with httpx.Client(base_url=BASE, timeout=180.0) as c:
        return c.post("/api/register", data=data, files=files)


def login(phone, password):
    with httpx.Client(base_url=BASE, timeout=60.0) as c:
        return c.post("/api/auth/login-password", json={"phone": phone, "password": password})


# ---------------------------------------------------------------------------
# Cost of one hash on this box, measured, so the ceiling is a real number.
# ---------------------------------------------------------------------------
_hash_samples = []
for _ in range(3):
    _t0 = time.perf_counter()
    _probe_hash = main._hash_password("ceiling-probe-password")
    _hash_samples.append((time.perf_counter() - _t0) * 1000.0)
HASH_MS = round(statistics.median(_hash_samples), 1)
# A cheap request must return in under half the time one hash takes, and under 150 ms
# absolute. Half, because a hash that leaks onto the loop costs the full hash.
CEILING_MS = round(min(150.0, HASH_MS * 0.5), 1)
print(f"one hash on this box: {HASH_MS} ms (samples {[round(x, 1) for x in _hash_samples]})")
print(f"cheap-endpoint ceiling for PART 1: {CEILING_MS} ms")


class Poller:
    """Hits /api/health in a loop and records (start, latency_ms, ok) per sample."""

    def __init__(self, interval=0.005):
        self.samples = []
        self._stop = threading.Event()
        self._interval = interval
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        with httpx.Client(base_url=BASE, timeout=30.0) as c:
            while not self._stop.is_set():
                t0 = time.perf_counter()
                ok = False
                try:
                    ok = c.get("/api/health").status_code == 200
                except Exception:
                    ok = False
                self.samples.append((t0, (time.perf_counter() - t0) * 1000.0, ok))
                time.sleep(self._interval)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=30)

    def between(self, start, end):
        """Samples whose request overlapped the window at all.

        The poller is sequential, so a blocked loop shows up as one long sample that
        spans the block plus a gap with no samples: a request already in flight when
        the hash starts is exactly the one that pays for it.
        """
        return [ms for (t0, ms, ok) in self.samples
                if ok and t0 <= end and (t0 + ms / 1000.0) >= start]

    def before(self, start):
        return [ms for (t0, ms, ok) in self.samples if t0 < start and ok]


def p95(values):
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
    return round(ordered[idx], 1)


# ---------------------------------------------------------------------------
section("PART 1 — a cheap request must not wait for a password hash")
#
# The trigger is the registration-retry path: POST /api/register with the same
# registration_key answers from _early_registration_recovery, whose only heavy work
# is _check_password. That isolates the hash from the rest of registration (matching,
# card render), which blocks the loop for its own reasons and is reported separately.
REG_PHONE = "9963000001"
REG_KEY = "hashschedkey0123456789abcd"
first = register(REG_PHONE, "Hash-OffLoop-2026!", registration_key=REG_KEY)
check("registration with a retry key completed (200)", first.status_code == 200,
      (first.status_code, first.text[:200]))

with Poller() as poller:
    time.sleep(0.4)                      # baseline window with nothing hashing
    baseline_end = time.perf_counter()
    result = {}

    def _do_recovery():
        result["response"] = register(REG_PHONE, "Hash-OffLoop-2026!", registration_key=REG_KEY)

    reg_thread = threading.Thread(target=_do_recovery, daemon=True)
    reg_start = time.perf_counter()
    reg_thread.start()
    reg_thread.join(timeout=180)
    reg_end = time.perf_counter()

resp = result.get("response")
check("same-key registration retry recovered the profile (200)",
      resp is not None and resp.status_code == 200,
      None if resp is None else (resp.status_code, resp.text[:200]))

# Only samples that started while the hash itself was running can be blamed on the hash.
during = poller.between(reg_start, reg_end)
baseline = poller.before(baseline_end)
during_max = round(max(during), 1) if during else None
baseline_p95 = p95(baseline)
recovery_ms = round((reg_end - reg_start) * 1000.0, 1)
print(f"  baseline /api/health p95: {baseline_p95} ms over {len(baseline)} samples")
print(f"  the retry (one password check) took {recovery_ms} ms; hash alone is {HASH_MS} ms")
print(f"  worst /api/health during it: {during_max} ms over {len(during)} samples")
REPORT["part1"] = {"hash_ms": HASH_MS, "ceiling_ms": CEILING_MS, "baseline_p95_ms": baseline_p95,
                   "during_max_ms": during_max, "recovery_ms": recovery_ms,
                   "samples": len(during)}
check(f"cheap endpoint under {CEILING_MS} ms while a password hash is in flight",
      during_max is not None and during_max < CEILING_MS,
      f"worst {during_max} ms vs ceiling {CEILING_MS} ms (hash alone is {HASH_MS} ms)")

# Reported, not asserted: a full registration blocks the loop for far longer than its
# hash (matching engine, card render, state write). That is a separate defect.
with Poller() as poller:
    time.sleep(0.4)
    full_end_baseline = time.perf_counter()
    full = register("9963000003", "Full-Register-2026!", name="Hash Schedule Full")
    full_start = full_end_baseline
    full_stop = time.perf_counter()
full_during = poller.between(full_start, full_stop)
REPORT["part1b_full_register"] = {
    "status": full.status_code,
    "register_ms": round((full_stop - full_start) * 1000.0, 1),
    "worst_health_ms": round(max(full_during), 1) if full_during else None,
}
print(f"  [reported, not asserted] a full registration took {(full_stop - full_start) * 1000:.0f} ms "
      f"and its worst /api/health was {max(full_during) if full_during else None:.1f} ms")

# ---------------------------------------------------------------------------
section("PART 2 — cheap-endpoint latency during a 10-login burst")
# ---------------------------------------------------------------------------
LOGIN_PHONE = "9963000002"
reg = register(LOGIN_PHONE, "Burst-Login-2026!")
check("burst member registered", reg.status_code == 200, (reg.status_code, reg.text[:200]))

BURST = 10
with Poller() as poller:
    time.sleep(0.4)
    burst_start = time.perf_counter()
    lat = []

    def _one_login():
        t0 = time.perf_counter()
        login(LOGIN_PHONE, "Burst-Login-2026!")
        lat.append((time.perf_counter() - t0) * 1000.0)

    threads = [threading.Thread(target=_one_login, daemon=True) for _ in range(BURST)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=180)
    burst_end = time.perf_counter()
    base_window = poller.before(burst_start)
    during = poller.between(burst_start, burst_end)

burst_p95 = p95(during)
burst_max = round(max(during), 1) if during else None
login_p95 = p95(lat)
print(f"  {BURST} concurrent logins took {(burst_end - burst_start) * 1000:.0f} ms wall")
print(f"  /api/health p95 before the burst: {p95(base_window)} ms")
print(f"  /api/health p95 during the burst: {burst_p95} ms (worst {burst_max} ms)")
print(f"  login p95 in the burst: {login_p95} ms")
REPORT["part2"] = {"burst": BURST, "baseline_p95_ms": p95(base_window),
                   "during_p95_ms": burst_p95, "during_max_ms": burst_max,
                   "login_p95_ms": login_p95,
                   "burst_wall_ms": round((burst_end - burst_start) * 1000, 1)}
check("cheap endpoint p95 stays under 150 ms during a 10-login burst",
      burst_p95 is not None and burst_p95 < 150.0,
      f"p95 {burst_p95} ms")

# ---------------------------------------------------------------------------
section("PART 2b — the launch-morning shape (opt-in: HASH_SCHED_STORM=60)")
# ---------------------------------------------------------------------------
# A burst far larger than any thread pool. Off by default because the login rate
# limit is 20 per 300 s per IP and CI should stay quick; when it runs, the limiter
# is raised for this probe only, since the limiter is not the subject here.
STORM = int(os.environ.get("HASH_SCHED_STORM", "0") or 0)
if STORM:
    import hardening

    hardening.RL_RULES["POST /api/auth/login-password"] = (STORM * 10, 300)
    with Poller() as poller:
        time.sleep(0.4)
        storm_start = time.perf_counter()
        storm_lat = []

        def _storm_login():
            t0 = time.perf_counter()
            login(LOGIN_PHONE, "Burst-Login-2026!")
            storm_lat.append((time.perf_counter() - t0) * 1000.0)

        storm_threads = [threading.Thread(target=_storm_login, daemon=True) for _ in range(STORM)]
        for t in storm_threads:
            t.start()
        for t in storm_threads:
            t.join(timeout=600)
        storm_end = time.perf_counter()
        storm_during = poller.between(storm_start, storm_end)
    storm_p95 = p95(storm_during)
    print(f"  {STORM} simultaneous logins: wall {round((storm_end - storm_start) * 1000)} ms, "
          f"login p95 {p95(storm_lat)} ms")
    print(f"  /api/health during the storm: p95 {storm_p95} ms, max {round(max(storm_during), 1)} ms, "
          f"{len(storm_during)} samples completed")
    REPORT["part2b_storm"] = {"burst": STORM, "wall_ms": round((storm_end - storm_start) * 1000, 1),
                              "login_p95_ms": p95(storm_lat), "health_p95_ms": storm_p95,
                              "health_max_ms": round(max(storm_during), 1),
                              "health_samples": len(storm_during)}
    check(f"cheap endpoint p95 stays under 150 ms during a {STORM}-login storm",
          storm_p95 is not None and storm_p95 < 150.0, f"p95 {storm_p95} ms")


# ---------------------------------------------------------------------------
section("PART 3 — the hashing pool is bounded")
# ---------------------------------------------------------------------------
pool = getattr(main, "_PW_HASH_POOL", None)
stated = getattr(main, "PW_HASH_POOL_SIZE", None)
check("a dedicated hashing pool exists", pool is not None, "main._PW_HASH_POOL is missing")
check("the pool has a stated size", stated is not None and int(stated) >= 1, stated)

if pool is not None:
    from concurrent.futures import ThreadPoolExecutor

    check("the pool is a ThreadPoolExecutor (bounded by construction)",
          isinstance(pool, ThreadPoolExecutor), type(pool))
    check(f"pool max_workers == PW_HASH_POOL_SIZE ({stated})",
          getattr(pool, "_max_workers", None) == stated, getattr(pool, "_max_workers", None))

    _orig_hash = main._hash_password
    _lock = threading.Lock()
    _state = {"now": 0, "max": 0}
    _names = set()

    def _counting_hash(pw):
        with _lock:
            _state["now"] += 1
            _state["max"] = max(_state["max"], _state["now"])
            _names.add(threading.current_thread().name)
        try:
            return _orig_hash(pw)
        finally:
            with _lock:
                _state["now"] -= 1

    main._hash_password = _counting_hash
    try:
        WAVE = 8
        t0 = time.perf_counter()
        workers = [threading.Thread(target=lambda: main._hash_password_blocking("bounded-probe"),
                                    daemon=True) for _ in range(WAVE)]
        for w in workers:
            w.start()
        for w in workers:
            w.join(timeout=180)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
    finally:
        main._hash_password = _orig_hash

    waves = -(-WAVE // int(stated or 1))
    print(f"  {WAVE} simultaneous hashes through the pool: max concurrency {_state['max']}, "
          f"threads used {len(_names)}, wall {elapsed_ms:.0f} ms "
          f"(8 x {HASH_MS} ms of CPU = {WAVE * HASH_MS:.0f} ms; at most {waves} run at once)")
    REPORT["part3"] = {"pool_size": stated, "burst": WAVE, "max_concurrency": _state["max"],
                       "threads_used": len(_names), "wall_ms": round(elapsed_ms, 1),
                       "hash_ms": HASH_MS}
    check(f"a burst of {WAVE} never exceeds {stated} concurrent hashes",
          _state["max"] <= int(stated or 1), _state["max"])
    check(f"a burst of {WAVE} uses only {stated} pool threads",
          len(_names) <= int(stated or 1), sorted(_names))
    check("the excess queued instead of running at once (wall time >= one wave per pool slot)",
          elapsed_ms >= waves * HASH_MS * 0.7, f"{elapsed_ms:.0f} ms vs {waves * HASH_MS:.0f} ms")
else:
    print("  no pool to probe")

# ---------------------------------------------------------------------------
section("PART 4 — behaviour and stored format are unchanged")
# ---------------------------------------------------------------------------
encoded = main._hash_password("Same-Passw0rd-2026!")
parts = encoded.split("$")
check("stored format is still pbkdf2$<iterations>$<salt>$<hash>",
      len(parts) == 4 and parts[0] == "pbkdf2" and parts[1] == str(main.PBKDF2_ITERATIONS),
      encoded[:24])
check("600,000 iterations unchanged", main.PBKDF2_ITERATIONS == 600_000, main.PBKDF2_ITERATIONS)
check("salt is 32 hex chars, digest 64 hex chars",
      len(parts[2]) == 32 and len(parts[3]) == 64, (len(parts[2]), len(parts[3])))
check("correct password verifies", main._check_password("Same-Passw0rd-2026!", encoded) is True)
check("wrong password rejected", main._check_password("same-passw0rd-2026!", encoded) is False)
check("garbage hash rejected", main._check_password("x", "not-a-hash") is False)
_legacy = "pbkdf2$" + "ab" * 16 + "$" + __import__("hashlib").pbkdf2_hmac(
    "sha256", b"legacy-pass", bytes.fromhex("ab" * 16), main.PBKDF2_ITERATIONS_LEGACY).hex()
check("3-part legacy hash (120k iterations) still verifies",
      main._check_password("legacy-pass", _legacy) is True)
check("constant-time comparison is still used",
      "_secrets.compare_digest(" in open(os.path.abspath(main.__file__), encoding="utf-8").read())

_ok = login(LOGIN_PHONE, "Burst-Login-2026!")
_bad = login(LOGIN_PHONE, "Wrong-Passw0rd-2026!")
check("login with the right password still succeeds",
      _ok.status_code == 200 and bool(_ok.json().get("tsap_id")), (_ok.status_code, _ok.text[:160]))
check("login with a wrong password still fails the same way (401)", _bad.status_code == 401, _bad.status_code)

# The login rate limit is 20 per 300 s per IP, so this program spends its calls
# carefully: 10 in the burst, 2 checks, 2 + 2 timing runs.
_t = []
for _ in range(2):
    _s = time.perf_counter()
    login(LOGIN_PHONE, "Burst-Login-2026!")
    _t.append(("right", (time.perf_counter() - _s) * 1000.0))
for _ in range(2):
    _s = time.perf_counter()
    login(LOGIN_PHONE, "Wrong-Passw0rd-2026!")
    _t.append(("wrong", (time.perf_counter() - _s) * 1000.0))
right_ms = statistics.median([ms for kind, ms in _t if kind == "right"])
wrong_ms = statistics.median([ms for kind, ms in _t if kind == "wrong"])
print(f"  right-password login median {right_ms:.0f} ms, wrong-password login median {wrong_ms:.0f} ms")
REPORT["part4"] = {"right_login_ms": round(right_ms, 1), "wrong_login_ms": round(wrong_ms, 1)}
check("a wrong password takes comparable time to a right one (no early-out oracle)",
      wrong_ms >= right_ms * 0.5, f"right {right_ms:.0f} ms vs wrong {wrong_ms:.0f} ms")

# ---------------------------------------------------------------------------
section("PART 5 — two registrations at once must both finish")
# ---------------------------------------------------------------------------
# The registration path takes a threading lock around the profile write. If that
# lock ever spans an await, the second request blocks the event loop while the
# first waits for its hash on the pool: neither can finish. This is the regression
# for that shape.
# The photo face check refuses a second concurrent request in this environment
# (FACE_CHECK_UNAVAILABLE, on the previous code too), and it is not the subject
# here: stub it so both requests reach the registration lock.
_orig_face = main.check_photo_face
main.check_photo_face = lambda data: {"ok": True, "reason": "", "en": "", "te": "",
                                      "checks": {"face_check": "stubbed for the scheduling test"}}
_conc = {}


def _concurrent_register(tag, phone):
    t0 = time.perf_counter()
    r = register(phone, "Concurrent-Register-2026!", name=f"Concurrent {tag}")
    _conc[tag] = (r.status_code, (time.perf_counter() - t0) * 1000.0)


_conc_threads = [threading.Thread(target=_concurrent_register, args=("a", "9963000021"), daemon=True),
                 threading.Thread(target=_concurrent_register, args=("b", "9963000022"), daemon=True)]
for t in _conc_threads:
    t.start()
for t in _conc_threads:
    t.join(timeout=60)
_stuck = [t.name for t in _conc_threads if t.is_alive()]
main.check_photo_face = _orig_face
print(f"  two simultaneous registrations: {_conc}")
REPORT["part5"] = {"results": {k: {"status": v[0], "ms": round(v[1], 1)} for k, v in _conc.items()},
                   "still_running_after_60s": len(_stuck)}
check("two simultaneous registrations both answered within 60 s",
      not _stuck and len(_conc) == 2 and all(v[0] == 200 for v in _conc.values()),
      f"stuck={_stuck} results={_conc}")

# The structural rule behind that check: no await may sit between acquiring the
# registration lock and releasing it. A threading.Lock held across an await lets a
# second request block the event loop on acquire(), and the first request then has
# no loop left to resume on. Checked in the source because two live requests do not
# reliably collide inside the lock (the photo pipeline serialises them first).
import ast  # noqa: E402

_tree = ast.parse(open(os.path.abspath(main.__file__), encoding="utf-8").read())
_register_fn = next((n for n in ast.walk(_tree)
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "register"), None)
_locks = []
if _register_fn is not None:
    for node in ast.walk(_register_fn):
        if isinstance(node, ast.With):
            for item in node.items:
                expr = item.context_expr
                if isinstance(expr, ast.Name) and expr.id == "_REGISTER_LOCK":
                    _locks.append(any(isinstance(child, ast.Await) for child in ast.walk(node)))
check("no await inside the registration lock (it would deadlock the worker)",
      bool(_locks) and not any(_locks), f"locks found={len(_locks)}, with await={_locks}")
REPORT["part5"]["register_lock_holds_await"] = _locks


# ---------------------------------------------------------------------------
print("\n" + json.dumps(REPORT, indent=2))
print(f"\n{PASS} passed, {FAIL} failed")
if FAILED:
    print("FAILED: " + ", ".join(FAILED))
sys.exit(1 if FAIL else 0)

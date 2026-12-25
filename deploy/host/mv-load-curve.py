#!/usr/bin/env python3
"""Load curve for the login path, measured on a colour that is not serving visitors.

WHY THIS EXISTS
Forty concurrent password hashes used to hold every anyio worker token, so every other sync
route queued behind them: page p95 went from a 2.1 ms idle baseline to 592.1 ms at 40 logins,
with a 1606.3 ms maximum. Three fixes went to that one surface (#714's dedicated hash pool, the
overflow bucket, the table bound) and all three are live, so a latency curve alone cannot say
which one holds the line. This measures the curve AND reads PW_HASH_POOL_SIZE off the box, so
"the pool is working" and "the pool is not engaged" can be told apart.

WHERE IT RUNS
On the NEW colour, after it is serving on its own ports and before Caddy moves. Never against
the live colour: forty concurrent logins aimed at the site a visitor is using is a deliberate
degradation of production.

THE TWO LIMITS THAT DECIDE WHETHER A PHASE IS REAL, both read from the code on 2026-12-25:
  * the generic limiter is 20 requests per 300 s for POST /api/auth/login-password, keyed on the
    client address (backend/hardening.py RL_RULES). A 40-login burst from one address would be
    refused at 21 and those refusals never reach the hash. `rate_limit_hit` returns None for a
    request carrying the admin key ("ops/testing ki"), so this probe sends it. WITHOUT THE ADMIN
    KEY, NO PHASE ABOVE 20 IS MEASURING WHAT IT CLAIMS.
  * five wrong passwords lock that (phone, client) pair for 15 minutes
    (backend/main.py PW_FAIL_LIMIT / PW_FAIL_WINDOW), and the counters are persisted, so a
    restart does not clear them. Every login in a phase must therefore use a DIFFERENT phone:
    one phase of N needs ceil(N/5) phones. The ladder 1+5+10+20+40+60 is 136 hashes and needs 28
    phones, and the store has 21 members - so the whole ladder does not fit one 15-minute window.
    Run 1,5,10,20,40: that is 76 hashes on 16 phones and it fits. FORTY IS THE QUESTION, because
    forty is where the cliff was (592.1 ms page p95, max 1606.3) and flat at forty means the cliff
    is gone. Sixty was a sandbox figure and is a bonus, not the question: if the window still has
    room and the phones are free, take it; if not, report it NOT MEASURED with the arithmetic that
    says why, which is worth more than a second window at 4am. Do NOT clear the pair state on the
    new colour between windows - a lockout cleared by hand is a lockout nobody has tested.
  * a phone that is not a member, or has no password_hash, short-circuits BEFORE the hash, so it
    loads nothing. Only real members exercise this path.

WHAT IT REPORTS
For each phase: how many logins actually hashed (401 with the wrong-password message) and how
many were refused by a limiter or a lock (429), the login p95, and the page p95/max measured
concurrently. A phase where fewer than N hashed is marked INVALID rather than plotted: a curve
measured with half its requests refused is the shape of a healthy system for the wrong reason.

USAGE
  mv-load-curve.py --base http://127.0.0.1:8040 --store <store.json> \
      --admin-key-file <file> --page / --phases 1,5,10,20,40 [--idle-seconds 30]
  mv-load-curve.py --selftest
Exit 0 = every phase that ran was valid. Exit 1 = at least one phase ran and fell short of N
hashed logins, which is a measurement that does not mean what it claims. Exit 2 = the probe could
not read what it needs (store, key, port). A phase skipped for the phone budget is NOT MEASURED and
does not set the exit code.
"""
import json
import math
import os
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request

DEFAULT_PHASES = "1,5,10,20,40"
TIMEOUT = 20.0


def resolve_pool(raw, cores):
    """What PW_HASH_POOL_SIZE actually comes to.

    backend/main.py:12038-12052 reads it as "One hashing thread per core, capped at 4;
    PW_HASH_POOL_SIZE overrides it". So an unset variable is not "no pool", it is min(4, cores):
    on a one-CPU box that resolves to 1, and a curve measured there says nothing about whether the
    pool is what held the line.
    """
    if raw is not None and raw.strip() != "":
        try:
            return int(raw), f"set to {raw.strip()}"
        except ValueError:
            return None, f"set to {raw.strip()!r}, which is not an integer"
    return min(4, cores), f"unset -> min(4, {cores} cpu)"


def cores_visible():
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count() or 1


def read_proc_environ(pid):
    try:
        with open(f"/proc/{pid}/environ", "rb") as fh:
            blob = fh.read()
    except OSError as exc:
        return None, str(exc)
    for item in blob.split(b"\0"):
        if item.startswith(b"PW_HASH_POOL_SIZE="):
            return item.split(b"=", 1)[1].decode("utf-8", "replace"), None
    return "", None


def find_backend_pid(port):
    """The uvicorn process on `port`, by cmdline. Read-only; nothing is signalled."""
    if not port:
        return None
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/cmdline", "rb") as fh:
                cmd = fh.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if "uvicorn" in cmd and (f"--port {port}" in cmd or f":{port}" in cmd):
            return int(entry)
    return None


def pool_report(pid_arg, base):
    cores = cores_visible()
    port = ""
    if base:
        try:
            port = urllib.request.urlparse(base).port or ""
        except ValueError:
            port = ""
    pid = None
    if pid_arg:
        try:
            pid = int(pid_arg)
        except ValueError:
            return cores, None, f"--pid {pid_arg!r} is not a number"
    else:
        pid = find_backend_pid(port)
    if not pid:
        return cores, None, ("no backend process found"
                             + (f" for port {port}" if port else "")
                             + "; pass --pid <backend pid> to read its environment")
    raw, err = read_proc_environ(pid)
    if err:
        return cores, None, f"cannot read /proc/{pid}/environ: {err}"
    resolved, how = resolve_pool(raw, cores)
    return cores, (pid, resolved, how), None


def p95(values):
    if not values:
        return float("nan")
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(math.ceil(0.95 * len(ordered))) - 1)
    return ordered[max(0, idx)]


def phones_from_store(path):
    """Member phone numbers, in the order the store holds them. Never printed."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    users = data.get("users") if isinstance(data, dict) else None
    if users is None and isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                users = value
                break
    out = []
    for u in users or []:
        if not isinstance(u, dict):
            continue
        phone = "".join(ch for ch in str(u.get("phone", "")) if ch.isdigit())
        if len(phone) == 10 and u.get("password_hash"):
            out.append(phone)
    return out


class Probe:
    def __init__(self, base, admin_key):
        self.base = base.rstrip("/")
        self.admin_key = admin_key

    def _get(self, path):
        req = urllib.request.Request(self.base + path, headers={"Accept": "text/html"})
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                resp.read(2048)
                code = resp.status
        except urllib.error.HTTPError as exc:
            code = exc.code
        except Exception:
            code = 0
        return code, (time.perf_counter() - start) * 1000.0

    def _login(self, phone, password):
        body = json.dumps({"phone": phone, "password": password}).encode()
        headers = {"Content-Type": "application/json"}
        if self.admin_key:
            headers["x-admin-key"] = self.admin_key
        req = urllib.request.Request(self.base + "/api/auth/login-password", data=body,
                                     headers=headers, method="POST")
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                code = resp.status
                text = resp.read(400).decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            code = exc.code
            try:
                text = exc.read(400).decode("utf-8", "replace")
            except Exception:
                text = ""
        except Exception:
            code = 0
            text = ""
        return code, (time.perf_counter() - start) * 1000.0, text

    def page_baseline(self, page, seconds):
        lat, codes, deadline = [], [], time.time() + seconds
        while time.time() < deadline:
            code, ms = self._get(page)
            codes.append(code)
            if code == 200:
                lat.append(ms)
            time.sleep(0.02)
        return lat, codes

    def phase(self, page, phones, count, page_interval=0.02):
        """`count` concurrent logins spread over `phones`, with a page probe underneath them.

        Each phone takes PW_FAIL_LIMIT (5) wrong passwords before it locks for 15 minutes, so
        count logins need ceil(count/5) phones and login i uses phones[i // 5].
        """
        login_lat, login_codes, hashed = [], [], 0
        page_lat, stop = [], threading.Event()

        def page_loop():
            while not stop.is_set():
                code, ms = self._get(page)
                if code == 200:
                    page_lat.append(ms)
                time.sleep(page_interval)

        per_phone = max(1, -(-count // max(1, len(phones))))
        def one(index):
            nonlocal hashed
            phone = phones[min(index // per_phone, len(phones) - 1)]
            code, ms, text = self._login(phone, "definitely-not-the-password-" + str(index))
            login_lat.append(ms)
            login_codes.append(code)
            # 401 with a wrong-password message is the hash running and failing, which is the
            # load we want. 429 is a limiter or a lock: that request never reached the hash.
            if code == 401 and "పాస్" in text or code == 401 and "password" in text.lower():
                hashed += 1

        watcher = threading.Thread(target=page_loop, daemon=True)
        watcher.start()
        threads = [threading.Thread(target=one, args=(i,)) for i in range(count)]
        start = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        elapsed = (time.perf_counter() - start) * 1000.0
        stop.set()
        watcher.join(timeout=2)
        refused = sum(1 for c in login_codes if c == 429)
        return {
            "n": count, "hashed": hashed, "refused": refused, "phones": len(phones),
            "login_p95": p95(login_lat), "wall_ms": elapsed,
            "page_p95": p95(page_lat), "page_max": max(page_lat) if page_lat else float("nan"),
            "page_samples": len(page_lat),
        }


def selftest():
    """Prove the harness measures what it says, against a local stub."""
    import http.server
    import socketserver

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<html>ok</html>")

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length) or b"{}")
            phone = str(payload.get("phone", ""))
            # one phone is "locked", the rest hash and fail
            if phone.endswith("99"):
                self.send_response(429)
                self.end_headers()
                self.wfile.write(b'{"detail":"too many"}')
                return
            self.send_response(401)
            self.end_headers()
            self.wfile.write("❌ నంబర్ లేదా పాస్‌వర్డ్ తప్పు".encode())

    srv = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    p = Probe(f"http://127.0.0.1:{port}", "test-key")
    fails = 0

    lat, codes = p.page_baseline("/", 0.5)
    if lat and all(c == 200 for c in codes):
        print(f"ok   [T1] idle baseline measured {len(lat)} samples, p95 {p95(lat):.1f} ms")
    else:
        fails += 1
        print("FAIL [T1] idle baseline did not measure")

    # 5 phones, all hashing
    phones = ["9000000001", "9000000002", "9000000003", "9000000004", "9000000005"]
    r = p.phase("/", phones, 5)
    if r["hashed"] == 5 and r["refused"] == 0:
        print(f"ok   [T2] a phase counts {r['hashed']} hashed and {r['refused']} refused")
    else:
        fails += 1
        print(f"FAIL [T2] expected 5 hashed / 0 refused, got {r['hashed']} / {r['refused']}")

    # one locked phone: it must be counted as refused, not hashed
    r = p.phase("/", ["9000000099", "9000000006"], 2)
    if r["hashed"] == 1 and r["refused"] == 1:
        print(f"ok   [T3] a refused login is counted as refused ({r['refused']}) and not as load")
    else:
        fails += 1
        print(f"FAIL [T3] expected 1 hashed / 1 refused, got {r['hashed']} / {r['refused']}")

    if abs(p95([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]) - 19) < 0.001:
        print("ok   [T4] p95 of 1..20 is 19")
    else:
        fails += 1
        print("FAIL [T4] p95 is not the 95th percentile")

    # the pool resolution: an unset variable is min(4, cores), not "no pool"
    got, _ = resolve_pool(None, 1)
    if got == 1:
        print("ok   [T5] an unset pool on 1 cpu resolves to 1 thread")
    else:
        fails += 1
        print(f"FAIL [T5] unset pool on 1 cpu resolved to {got}, expected 1")
    got, _ = resolve_pool("", 8)
    if got == 4:
        print("ok   [T6] an unset pool on 8 cpus resolves to the cap of 4")
    else:
        fails += 1
        print(f"FAIL [T6] unset pool on 8 cpus resolved to {got}, expected 4")
    got, _ = resolve_pool("3", 1)
    if got == 3:
        print("ok   [T7] a pool set in the environment wins over the cpu count")
    else:
        fails += 1
        print(f"FAIL [T7] pool set to 3 on 1 cpu resolved to {got}, expected 3")

    srv.shutdown()
    print(f"\ncases: 7  failed: {fails}")
    return 1 if fails else 0


def main(argv):
    args = {"--base": None, "--store": None, "--admin-key-file": None, "--page": "/",
            "--phases": DEFAULT_PHASES, "--idle-seconds": "30", "--store-phones": None,
            "--pid": None}
    i = 1
    while i < len(argv):
        if argv[i] == "--selftest":
            return selftest()
        key = argv[i]
        if key not in args:
            print(f"unknown argument {key}", file=sys.stderr)
            return 2
        args[key] = argv[i + 1] if i + 1 < len(argv) else None
        i += 2

    if not args["--base"]:
        print("usage: mv-load-curve.py --base <url> --store <store.json> --admin-key-file <file> "
              "[--page /] [--phases 1,5,10,20,40] [--idle-seconds 30] [--pid N] | --selftest",
              file=sys.stderr)
        return 2
    key = ""
    if args["--admin-key-file"]:
        try:
            key = open(args["--admin-key-file"], encoding="utf-8").read().strip()
        except OSError as exc:
            print(f"cannot read the admin key file: {exc}", file=sys.stderr)
            return 2
    if not key:
        print("WARNING: no admin key. The limiter allows 20 logins per 300 s per address, so no "
              "phase above 20 can measure what it claims.", file=sys.stderr)

    phones = phones_from_store(args["--store"]) if args["--store"] else []
    if args["--store-phones"]:
        phones = [p.strip() for p in open(args["--store-phones"], encoding="utf-8") if p.strip()]
    if not phones:
        print("no member phones: pass --store or --store-phones", file=sys.stderr)
        return 2

    phases = [int(x) for x in args["--phases"].split(",") if x.strip()]
    needed = sum(-(-n // 5) for n in phases)
    if needed > len(phones):
        print(f"NOTE: the ladder needs {needed} phones at 5 attempts each and there are "
              f"{len(phones)}. The phases that do not fit are reported NOT MEASURED with that "
              f"arithmetic and do not fail the run; every phase that does run is still checked.",
              file=sys.stderr)

    probe = Probe(args["--base"], key)
    idle, codes = probe.page_baseline(args["--page"], float(args["--idle-seconds"]))
    if not idle:
        print("the page baseline measured nothing; is the colour serving?", file=sys.stderr)
        return 2
    print(f"idle baseline: {len(idle)} samples, p95 {p95(idle):.1f} ms, max {max(idle):.1f} ms")
    print(f"phones available: {len(phones)} (not printed)")
    cores, pool, pool_err = pool_report(args["--pid"], args["--base"])
    if pool_err:
        print(f"PW_HASH_POOL_SIZE: NOT READ - {pool_err}")
    else:
        pid, resolved, how = pool
        shown = "?" if resolved is None else str(resolved)
        print(f"PW_HASH_POOL_SIZE: pid {pid}, {how} -> {shown} hashing thread(s), "
              f"{cores} cpu visible")
    print()
    print(f"{'logins':>6} {'hashed':>6} {'refused':>7} {'login p95':>10} {'wall':>8} "
          f"{'page p95':>9} {'page max':>9}  verdict")

    cursor, worst = 0, 0
    for n in phases:
        want = -(-n // 5)
        take = min(want, len(phones) - cursor)
        batch = phones[cursor:cursor + take]
        cursor += take
        if take < want:
            print(f"{n:>6} {'-':>6} {'-':>7} {'-':>10} {'-':>8} {'-':>9} {'-':>9}  "
                  f"NOT MEASURED (needs {want} phones, {take} left in the budget)")
            continue
        r = probe.phase(args["--page"], batch, n)
        valid = r["hashed"] == n
        verdict = "ok" if valid else f"INVALID ({r['hashed']} of {n} hashed)"
        if not valid:
            worst = 1
        print(f"{n:>6} {r['hashed']:>6} {r['refused']:>7} {r['login_p95']:>10.1f} "
              f"{r['wall_ms']:>8.0f} {r['page_p95']:>9.1f} {r['page_max']:>9.1f}  {verdict}")

    print()
    print("THE NUMBER TO READ: page p95 at 40 against the idle baseline. Flat means the cliff is "
          "gone; 592.1 ms or worse means this box does not behave like the sandbox. 60 is a bonus, "
          "not the question - if it did not fit the window, NOT MEASURED with its arithmetic is the "
          "honest line. Read the PW_HASH_POOL_SIZE line above against the curve: if it resolves to "
          "1 there too, the pool is not the thing holding the line and the attribution has to be "
          "argued from the bounds.")
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv))

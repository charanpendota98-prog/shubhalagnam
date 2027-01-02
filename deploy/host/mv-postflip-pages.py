#!/usr/bin/env python3
"""mv-postflip-pages.py - assert the FIRST response of every prerendered route.

Why this exists: on 2026-12-22 the frontend began serving prerendered pages five
seconds before the new backend answered. /safety and /en/safety baked their empty
state in that window, and the cached entry sat unrewritten for nine and three
quarter hours because ISR only re-renders on the first request after expiry and
that page gets little traffic. Revalidation worked; nothing noticed the bake.

What it does: enumerates the routes FROM THE BUILD OUTPUT (the .meta files Next
writes under .next/server/app), requests each one over loopback, and asserts on
the body of the FIRST response only.

WHAT IT ALSO ASSERTS NOW: A BYTE FLOOR PER ROUTE, from a committed baseline.
The three structural rules below (a title, an h1, a chooser with an option) caught
the 2026-12-22 bake because that page's chooser carried zero options. They do not
catch the same failure one layer down: a page that bakes a valid title, a valid
h1, and nothing under them passes all three and prints CLEAN. A size floor closes
that, and it is a floor rather than a word list because the word list was measured
and is wrong - on 5ad8e574 the word for "loading" appeared on 21 of 126
prerendered pages and every one of those pages was healthy, because it is a
substring of the words for "download" and "upload" and Telugu compounds freely.

The floor is a TOLERANCE BAND, not an exact byte count: a page fails when it sits
more than the larger of 2 KB or 1 percent below its floor. The band exists because
an exact floor reads an intended copy tightening as a fault - on 2027-01-02 the
4f6f7bef release dropped a community-wise count from both locales and reworded the
paid-plan line on /districts and /terms, which took 39 to 130 bytes off 120 of 128
pages, and an absolute floor stopped the cutover for it. The band does not weaken
the rule it was built for: the 2026-12-22 /safety bake lost nothing by size (it was
104,349 bytes) and is caught by the CHOOSER rule, while a page that loses most of
itself - the hollow page in the self-test, and every real collapse - is thousands
of bytes down and still fails.
The consequences are deliberate and they are the whole point:
  - a route BELOW its floor by more than the band fails, and the only way to pass
    a lowered floor is an edit to the baseline in the same PR, so the change and
    its justification travel together and are reviewable;
  - a route with NO baseline fails - not passes by default, which is how a new
    route becomes the hole;
  - a route in the baseline that the build no longer asserts fails, because a page
    that disappeared is a content change nobody signed off;
  - the baseline is NEVER refreshed by the thing it checks. A baseline updated by
    the gate it feeds tracks the defect down instead of catching it.

THE RULE THAT MAKES THIS HONEST: requesting a stale ISR route triggers a
background re-render, so a second request looks healthy. This pass therefore
NEVER retries a route to get a better answer. One request, one body, assert on
that. A route that heals is evidence, not a pass, and the stale list is printed
whether or not the pass fails.

Exit codes:
  0  every route's first response was clean and at or above its floor
  1  at least one route served an empty state, fell below its floor, had no floor,
     or is in the baseline and no longer asserted by the build
  2  enumeration found no routes: a pass over an empty set is a file, not a guard
  3  usage or IO error

Usage:
  mv-postflip-pages.py --base http://127.0.0.1:3037 --next-dir /path/to/.next \
      [--baseline /home/ubuntu/bin/mv-postflip-pages-baseline.json]
  mv-postflip-pages.py --base http://127.0.0.1:3037 --next-dir /path/to/.next \
      --record-baseline /tmp/baseline.json
  mv-postflip-pages.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import http.client
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# WHY THE LOADING LABEL IS NOT A MARKER, measured on 5ad8e574 on 2026-12-22: the word
# లోడ్ appears on 21 of 126 prerendered pages, and every one of those pages carries its
# real <title>, its real <h1> and 81-187 KB of content. On /privacy the word sits inside
# a privacy-policy sentence, not in a loading indicator. A rule on that word was red on
# 21 healthy pages, which is a gate that gets switched off within a week. What the defect
# actually looked like (the /safety bake) was a chooser with zero options.
LOADING_MARKER = "లోడ్"  # kept for the record; NOT a rule
# NOT A RULE, AND THE MEASUREMENT IS WHY: the footer share-kit link was proposed as the
# cheapest canary, on the belief that it carries a price in both layouts. It does not. On
# the 5ad8e574 build the label appears on 60 of 126 prerendered pages as navigation text
# ("వ్యాపారులకు ప్రచార కిట్", a link to /vendors/register) with no price beside it, and only
# 10 pages carry any rupee amount at all, none of them the footer. A rule firing on those
# 60 pages would be noise, and noise is how a real finding stops being read.
SHARE_KIT_LABEL = "ప్రచార కిట్"
PRICE_MARKER = "₹"
# THE ERROR SHELL IS A RULE ONLY FOR ROUTES WHOSE BUILD STATUS IS 200, and judge() is called on
# exactly those. /_global-error legitimately serves this shell with a 500 - it is the page whose
# job is to say the page could not load - so a blanket substring test would refuse the one route
# that should be allowed to carry it. Measured on 5ad8e574: the marker is on 0 of the 120 routes
# whose declared status is 200, and on /_global-error. The hole this closes was demonstrated, not
# imagined: the /_global-error body carries <title>500: This page couldn't load</title> and a
# matching <h1>, so the three structural rules alone call an error shell a rendered page.
ERROR_SHELL = b'id="__next_error__"'

# THE FLOOR LIVES IN A COMMITTED FILE BESIDE THIS SCRIPT, so the numbers the gate asserts are
# reviewable in a diff and no build can refresh them by being built. The flip calls this file by
# absolute path, so the default below is resolved from this file's own directory and no caller has
# to know the baseline exists - but the two files are installed together, and a missing baseline
# fails the pass rather than passing it.
BASELINE_NAME = "mv-postflip-pages-baseline.json"

# The band. A page may sit this far below its floor and still be a page: the larger of a flat 2 KB
# and one percent of the floor. Above it, the page lost more than a copy edit can explain.
BAND_ABS_BYTES = 2 * 1024
BAND_PCT = 1.0


def floor_tolerance(floor: int) -> int:
    """How far below its floor a page may legitimately sit. See the module docstring."""
    return max(BAND_ABS_BYTES, int(floor * BAND_PCT / 100.0))


def enumerate_routes(next_dir: str) -> list[dict]:
    """Every prerendered route, taken from the build's own .meta files."""
    app_dir = os.path.join(next_dir, "server", "app")
    if not os.path.isdir(app_dir):
        raise SystemExit("3: no %s; --next-dir must be the build's .next directory" % app_dir)
    routes = []
    for root, _dirs, files in os.walk(app_dir):
        for name in files:
            if not name.endswith(".meta"):
                continue
            meta_path = os.path.join(root, name)
            rel = os.path.relpath(meta_path, app_dir)[: -len(".meta")]
            route = "/" if rel == "index" else "/" + rel
            if route.endswith("/index"):
                route = route[: -len("/index")]
            has_html = os.path.exists(os.path.join(root, name[: -len(".meta")] + ".html"))
            try:
                meta = json.load(open(meta_path))
            except Exception:
                meta = {}
            routes.append(
                {
                    "route": route,
                    "html": has_html,
                    "status": int(meta.get("status") or 200),
                    "stale_time": (meta.get("headers") or {}).get("x-nextjs-stale-time"),
                }
            )
    routes.sort(key=lambda r: r["route"])
    return routes


def fetch_first_body(base: str, route: str, timeout: float) -> tuple[int, bytes]:
    """One request. No retry, and no redirect following: the literal first response is the measurement.

    urllib follows redirects. On 2026-12-22 that silently swapped a 307 route for the 200 page it
    points at, so the gate compared a target's 200 against the build's declared 307 and reported
    four healthy redirect routes as broken. Following a redirect changes the subject of the
    measurement; it is worse than a retry.
    """
    from urllib.parse import urlsplit
    u = urlsplit(base.rstrip("/"))
    path = (u.path.rstrip("/") + route) or "/"
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    try:
        conn.request("GET", path, headers={
            "User-Agent": "mv-postflip-pages",
            "Accept-Encoding": "identity",
        })
        resp = conn.getresponse()
        return resp.status, resp.read()
    finally:
        conn.close()


def _text(fragment: str) -> str:
    import re as _re
    return _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", fragment)).strip()


def judge(body: bytes) -> list[str]:
    """Every reason this body did not render. Empty list means clean.

    Two rules, both measured on a real build:
      - the page rendered: a non-empty <title> and a non-empty <h1>;
      - every chooser it carries has at least one option. A <select> with no <option>
        is what the 2026-12-22 bake actually produced (one select, ZERO options, in a
        104,349-byte page), and it cannot be correct on a page that claims to render.
    """
    import re as _re
    text = body.decode("utf-8", "replace")
    reasons = []
    title = _re.search(r"<title[^>]*>(.*?)</title>", text, _re.S)
    h1 = _re.search(r"<h1[^>]*>(.*?)</h1>", text, _re.S)
    if not (title and _text(title.group(1))):
        reasons.append("no title in the served bytes")
    if not (h1 and _text(h1.group(1))):
        reasons.append("no h1 in the served bytes")
    if "<select" in text and "<option" not in text:
        reasons.append("chooser with zero options")
    if ERROR_SHELL in body:
        reasons.append("served Next's error shell (id=\"__next_error__\")")
    return reasons


def default_baseline_path() -> str:
    """The baseline that ships beside this script, resolved from this file's own directory."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), BASELINE_NAME)


def load_baseline(path: str) -> tuple[dict[str, int], str | None]:
    """Read the committed floors. Returns (floors, error); an error means NO route has a floor.

    Fail closed on every unreadable shape. A baseline that cannot be parsed must not become a pass,
    and an entry that does not name the build and the date it was ratified for is refused, because
    a number with no provenance is a number nobody can review.
    """
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return {}, "the baseline file %s does not exist" % path
    except Exception as exc:
        return {}, "the baseline file %s is not readable JSON (%s: %s)" % (path, type(exc).__name__, exc)
    routes = doc.get("routes") if isinstance(doc, dict) else None
    if not isinstance(routes, dict) or not routes:
        return {}, "the baseline file %s carries no routes" % path
    floors: dict[str, int] = {}
    for route, entry in routes.items():
        if not isinstance(entry, dict):
            return {}, "the baseline entry for %s is not an object" % route
        n = entry.get("bytes")
        if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
            return {}, "the baseline entry for %s carries no positive byte count" % route
        if not entry.get("build") or not entry.get("ratified_at"):
            return {}, "the baseline entry for %s names no build and no ratification date" % route
        floors[route] = n
    return floors, None


def write_baseline(path: str, floors: dict[str, int], build: str, source: str,
                   ratified_at: str | None = None) -> None:
    """Write a baseline atomically. Called by --record-baseline and by the self-test."""
    stamp = ratified_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    doc = {
        "why": ("A page that bakes a valid title, a valid h1 and nothing under them passes the "
                "three structural rules and prints CLEAN. This file is the byte floor that catches "
                "it. It is never refreshed by the gate it feeds."),
        "rule": ("per route, fail when served is more than max(2 KB, 1 percent) below the floor; "
                 "no floor fails, a route the build no longer asserts fails; the only way to pass "
                 "a lower floor is an edit to this file in the same PR"),
        "build": build,
        "measured_at": stamp,
        "source": source,
        "routes": {r: {"bytes": n, "build": build, "ratified_at": stamp}
                   for r, n in sorted(floors.items())},
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def served_build_id(base: str, timeout: float) -> str:
    """The build the served bytes belong to, read from /healthz with a cache-buster."""
    from urllib.parse import urlsplit
    u = urlsplit(base.rstrip("/"))
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    try:
        conn.request("GET", (u.path.rstrip("/") + "/healthz") + "?cb=%d" % int(time.time()),
                     headers={"User-Agent": "mv-postflip-pages", "Cache-Control": "no-cache",
                              "Accept-Encoding": "identity"})
        body = conn.getresponse().read().decode("utf-8", "replace")
    finally:
        conn.close()
    try:
        return str(json.loads(body).get("buildId") or "")
    except Exception:
        import re as _re
        m = _re.search(r'"buildId"\s*:\s*"([^"]+)"', body)
        return m.group(1) if m else ""


def record(base: str, next_dir: str, concurrency: int, timeout: float, path: str, out=sys.stdout) -> int:
    """Measure every asserted route once and write the baseline. Fails closed, writes nothing on failure.

    The build id is read from /healthz in the same run, with a cache-buster, so the numbers in the
    file can never be mistaken for a different release's.
    """
    build = served_build_id(base, timeout)
    if not build:
        print("FAIL: %s/healthz reported no build id; refusing to record a baseline whose build is "
              "unknown" % base, file=out)
        return 1
    try:
        routes = enumerate_routes(next_dir)
    except SystemExit as exc:
        print("FAIL: %s" % exc, file=out)
        return 2
    asserted = [r for r in routes if r["html"] and r["status"] == 200]
    if not asserted:
        print("FAIL: no asserted routes in %s; refusing to write an empty baseline" % next_dir, file=out)
        return 2
    floors: dict[str, int] = {}
    bad: list[str] = []
    lock = threading.Lock()

    def one(route):
        try:
            code, body = fetch_first_body(base, route["route"], timeout)
        except Exception as exc:
            with lock:
                bad.append("%s: no response (%s)" % (route["route"], type(exc).__name__))
            return
        if code != route["status"]:
            with lock:
                bad.append("%s: status %d, build says %d" % (route["route"], code, route["status"]))
            return
        with lock:
            floors[route["route"]] = len(body)

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(one, asserted))
    if bad:
        print("FAIL: %d route(s) could not be measured, so no baseline was written: %s"
              % (len(bad), "; ".join(sorted(bad)[:10])), file=out)
        return 1
    write_baseline(path, floors, build,
                   "one request per route over %s, first response only, no retry" % base)
    print("RECORDED: %d route(s) measured on build %s, written to %s" % (len(floors), build, path), file=out)
    return 0


def run(base: str, next_dir: str, concurrency: int, timeout: float, out=sys.stdout,
        baseline_path: str | None = None) -> int:
    try:
        routes = enumerate_routes(next_dir)
    except SystemExit as exc:
        # A build whose route table cannot be read must fail loudly, not pass quietly.
        print("FAIL: %s" % exc, file=out)
        return 2
    if not routes:
        print("FAIL: enumeration found zero routes in %s" % next_dir, file=out)
        return 2
    html_routes = [r for r in routes if r["html"]]
    if not html_routes:
        print("FAIL: enumeration found zero prerendered HTML routes in %s" % next_dir, file=out)
        return 2

    # THE FLOORS. A route with no usable baseline FAILS rather than passing by default: a new route
    # is exactly how a hole gets in, and "no floor yet" is the quietest possible pass.
    floors: dict[str, int] = {}
    baseline_error: str | None = None
    if baseline_path:
        floors, baseline_error = load_baseline(baseline_path)
    else:
        baseline_error = "no --baseline was given, so no route has a floor"

    results = {}
    served = {}
    lock = threading.Lock()

    def one(route):
        # Non-HTML artefacts (robots.txt, sitemap.xml, favicon.ico) are not pages: this pass is
        # about what a page baked, so they are listed and not asserted rather than failed.
        if not route["html"]:
            with lock:
                results[route["route"]] = []
            return
        started = time.monotonic()
        try:
            code, body = fetch_first_body(base, route["route"], timeout)
        except Exception as exc:
            # A route that refuses the connection or times out used to take the whole pass down
            # with a traceback out of the thread pool: it failed in the safe direction, but it did
            # not say WHICH route, and that costs the next person the minutes when they have least
            # of them. Record it against the route, then carry on with the rest.
            elapsed = time.monotonic() - started
            with lock:
                results[route["route"]] = ["no response after %.1fs (%s: %s)" % (elapsed, type(exc).__name__, exc)]
            return
        reasons = judge(body) if route["status"] == 200 else []
        if code != route["status"]:
            reasons = reasons + ["status %d, build says %d" % (code, route["status"])]
        # THE FLOOR IS CHECKED ON THE SAME BODY the structural rules saw. One request, one body, and
        # the byte count is of the bytes that were asserted on, not of a second fetch.
        if route["status"] == 200:
            with lock:
                served[route["route"]] = len(body)
            if baseline_error:
                reasons = reasons + ["no usable byte floor (%s)" % baseline_error]
            elif route["route"] not in floors:
                reasons = reasons + ["no byte floor for this route (a route with no baseline fails)"]
            else:
                floor_n = floors[route["route"]]
                allowed = floor_tolerance(floor_n)
                if len(body) < floor_n - allowed:
                    reasons = reasons + [
                        "served %d bytes, floor %d (short by %d, more than the %d-byte band)" % (
                            len(body), floor_n, floor_n - len(body), allowed)]
        with lock:
            results[route["route"]] = reasons

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(one, routes))

    # A ROUTE THAT DISAPPEARS IS A FAILURE TOO. The build no longer asserts a page the baseline was
    # ratified for; that is a content change nobody signed off, and it must not read as clean.
    asserted = [r["route"] for r in routes if r["html"] and r["status"] == 200]
    gone = sorted(set(floors) - set(asserted)) if not baseline_error else []
    for route in gone:
        results[route] = results.get(route) or ["in the byte-floor baseline but not asserted by this build"]

    stale = sorted(r for r, why in results.items() if why)
    no_window = [r["route"] for r in routes if r["stale_time"] in (None, "", "0", "false")]
    non_html = [r["route"] for r in routes if not r["html"]]
    checked = [r["route"] for r in routes if r["html"]]
    non_200 = [r["route"] for r in routes if r["status"] != 200]

    print("routes enumerated: %d (%d prerendered HTML, %d non-HTML artefacts)" % (len(routes), len(html_routes), len(non_html)), file=out)
    print("asserted on first response only, no retries, concurrency %d" % concurrency, file=out)
    if baseline_error:
        print("FLOOR: NO USABLE BASELINE (%s) - every asserted route fails, which is the closed "
              "direction" % baseline_error, file=out)
    else:
        print("FLOOR: %d route(s) from %s, band max(2 KB, 1 percent), never refreshed by this gate"
              % (len(floors), baseline_path), file=out)
    if gone:
        print("GONE: %d route(s) in the baseline that this build does not assert: %s"
              % (len(gone), ", ".join(gone)), file=out)
    if non_html:
        print("  NOT asserted (not a page): %s" % ", ".join(non_html), file=out)
    if non_200:
        print("  baked with a non-200 status, body not asserted: %s" % ", ".join(non_200), file=out)
    if no_window:
        print("  NO revalidate window (a bad bake here never heals): %s" % ", ".join(no_window), file=out)
    else:
        print("  every route carries a revalidate window", file=out)

    if stale:
        print("STALE: %d of %d asserted page(s) failed (empty state, below floor, no floor, or gone)"
              % (len(stale), len(checked)), file=out)
        for route in stale:
            print("  %-40s %s" % (route, "; ".join(results[route])), file=out)
        return 1
    tight = ""
    if not baseline_error and floors and served:
        route = min(served, key=lambda r: served[r] - floors.get(r, 0))
        _delta = served[route] - floors.get(route, 0)
        if _delta >= 0:
            tight = " (tightest headroom: %s +%d bytes over its floor)" % (route, _delta)
        else:
            tight = " (tightest: %s %d bytes UNDER its floor and inside the %d-byte band)" % (
                route, -_delta, floor_tolerance(floors.get(route, 0)))
    print("CLEAN: every route's first response passed and met its floor%s" % tight, file=out)
    return 0


# ---------------------------------------------------------------- self-test
def _serve(routes: dict[str, tuple[int, bytes]], status_map: dict[str, int] | None = None,
           extra_headers: dict[str, dict[str, str]] | None = None):
    """A stub server that answers each path with fixed bytes, for the self-test."""
    statuses = status_map or {}
    headers_for = extra_headers or {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            # --record-baseline asks /healthz?cb=<epoch> for the build id, so the stub answers that
            # and ignores the query string on every other path.
            path = self.path.split("?", 1)[0]
            if path == "/healthz":
                payload = b'{"status":"ok","buildId":"fixture-build-0001"}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            body = routes.get(path)
            if body is None:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"not found")
                return
            code, payload = body
            self.send_response(code)
            for k, v in headers_for.get(path, {}).items():
                self.send_header(k, v)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *a):
            return

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def self_test() -> int:
    import tempfile

    good = b"<html><head><title>Page</title></head><body><h1>Heading</h1><select><option>a</option></select></body></html>"
    no_title = b"<html><head></head><body><h1>Heading</h1></body></html>"
    no_h1 = b"<html><head><title>Page</title></head><body><p>nothing</p></body></html>"
    empty_chooser = b"<html><head><title>Page</title></head><body><h1>Heading</h1><select></select></body></html>"
    loading_word = ("<html><head><title>Page</title></head><body><h1>Heading</h1><p>" + LOADING_MARKER + " in a sentence</p></body></html>").encode()

    shell = ('<html id="__next_error__"><head><title>500: This page could not load</title>'
             '</head><body><h1>This page could not load</h1></body></html>').encode()
    fixtures = {k: (200, v) for k, v in {
        "/": good, "/about": good, "/notitle": no_title, "/noh1": no_h1,
        "/chooser": empty_chooser, "/loadingword": loading_word, "/shell": shell,
    }.items()}
    srv = _serve(fixtures)
    port = srv.server_address[1]

    with tempfile.TemporaryDirectory() as td:
        app = os.path.join(td, "server", "app")
        for name in ("index", "about", "notitle", "noh1", "chooser", "loadingword", "shell"):
            path = os.path.join(app, name + ".meta")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w").write(json.dumps({"headers": {"x-nextjs-stale-time": "300"}}))
            open(os.path.join(app, name + ".html"), "w").write("<html></html>")

        passed = failed = 0

        def check(label, cond):
            nonlocal passed, failed
            if cond:
                passed += 1
                print("  PASS %s" % label)
            else:
                failed += 1
                print("  FAIL %s" % label)

        # THE GATE NOW REQUIRES A FLOOR FOR EVERY ROUTE, so every fixture pass carries a baseline.
        # These floors are 1 byte on purpose: this group of cases is about the STRUCTURAL rules, and
        # a 1-byte floor keeps the floor out of the way of what is being measured.
        base_port = "http://127.0.0.1:%d" % port
        bpath = os.path.join(td, "baseline.json")
        write_baseline(bpath, {"/": 1, "/about": 1, "/notitle": 1, "/noh1": 1, "/chooser": 1,
                               "/loadingword": 1, "/shell": 1}, "fixture-build-0001", "fixture")
        rc = run(base_port, td, 4, 5.0, out=open(os.devnull, "w"), baseline_path=bpath)
        check("a fixture set with four bad routes exits 1", rc == 1)
        check("a page with no title is not rendered", judge(no_title) == ["no title in the served bytes"])
        check("a page with no h1 is not rendered", judge(no_h1) == ["no h1 in the served bytes"])
        check("a chooser with zero options is an empty state", judge(empty_chooser) == ["chooser with zero options"])
        check("a good page is clean", judge(good) == [])
        check("the loading WORD in prose is NOT flagged (measured out)", judge(loading_word) == [])
        check("a page that baked Next's error shell is not rendered",
              judge(shell) == ["served Next's error shell (id=\"__next_error__\")"])
        check("a good page does not carry the error shell", (ERROR_SHELL in good) == False)

        # A redirect route: the build declares 307 and the server sends 307 + Location. A client
        # that follows the redirect measures the target's 200 and calls a healthy route broken.
        redirect = {"/": (200, good), "/old": (307, b"")}
        srv3 = _serve(redirect, extra_headers={"/old": {"Location": "/"}})
        with tempfile.TemporaryDirectory() as td3:
            app3 = os.path.join(td3, "server", "app")
            os.makedirs(app3, exist_ok=True)
            for name, code in (("index", 200), ("old", 307)):
                open(os.path.join(app3, name + ".meta"), "w").write(json.dumps({"status": code, "headers": {"x-nextjs-stale-time": "300"}}))
                open(os.path.join(app3, name + ".html"), "w").write("<html></html>")
            b3 = os.path.join(td3, "baseline.json")
            rec3 = record("http://127.0.0.1:%d" % srv3.server_address[1], td3, 2, 5.0, b3,
                          out=open(os.devnull, "w"))
            rc3 = run("http://127.0.0.1:%d" % srv3.server_address[1], td3, 2, 5.0,
                      out=open(os.devnull, "w"), baseline_path=b3)
            doc3 = json.load(open(b3))
        check("recording a baseline reads the build id from /healthz and stamps every entry",
              rec3 == 0 and doc3["build"] == "fixture-build-0001"
              and all(e.get("ratified_at") for e in doc3["routes"].values()))
        check("a 307 route is measured as 307, not followed to its target's 200", rc3 == 0)
        check("the fetch itself does not follow a redirect",
              fetch_first_body("http://127.0.0.1:%d" % srv3.server_address[1], "/old", 5.0)[0] == 307)

        # A route that cannot be reached must be a named refusal, not a traceback.
        import io as _io
        buf = _io.StringIO()
        rc_nr = run("http://127.0.0.1:1", td, 2, 1.0, out=buf, baseline_path=bpath)
        check("an unreachable route fails the pass rather than crashing it", rc_nr == 1)
        check("the failure names the route and the exception",
              ("no response after" in buf.getvalue()) and ("ConnectionRefused" in buf.getvalue()))

        empty = tempfile.mkdtemp()
        check("enumeration of a build with no routes exits 2", run("http://127.0.0.1:%d" % port, empty, 2, 5.0, out=open(os.devnull, "w")) == 2)

        srv2 = _serve({"/": (500, good)})
        with tempfile.TemporaryDirectory() as td2:
            app2 = os.path.join(td2, "server", "app")
            os.makedirs(app2, exist_ok=True)
            open(os.path.join(app2, "index.meta"), "w").write(json.dumps({"headers": {}}))
            open(os.path.join(app2, "index.html"), "w").write("<html></html>")
            b2 = os.path.join(td2, "baseline.json")
            write_baseline(b2, {"/": 1}, "fixture-build-0001", "fixture")
            check("a status the build did not declare exits 1",
                  run("http://127.0.0.1:%d" % srv2.server_address[1], td2, 2, 5.0,
                      out=open(os.devnull, "w"), baseline_path=b2) == 1)

        # ---------------------------------------------------------------- the byte floor
        # PROOF 1: the defect this gate already caught, replayed at its measured size. The
        # 2026-12-22 /safety bake was 104,349 bytes carrying a real title, a real h1 and a chooser
        # with ZERO options - so size alone would have called it a rendered page.
        pad = "x" * (104349 - 300)
        real_bake = ("<html><head><title>safety</title></head><body><h1>safety</h1>"
                     '<select id="safety-category"></select><p>' + pad + "</p></body></html>").encode()
        check("proof 1: the real /safety bake is red on the chooser rule at its recorded size",
              judge(real_bake) == ["chooser with zero options"] and len(real_bake) >= 104000)

        # PROOF 2, AND THIS IS THE ONE THAT MATTERS: a page with a valid title and a valid h1 and
        # nothing under them passes all three structural rules. It has to fail anyway, on the floor.
        hollow = b"<html><head><title>Page</title></head><body><h1>Heading</h1></body></html>"
        check("proof 2: an emptied page under a valid title and h1 passes the three structural rules",
              judge(hollow) == [])
        srv_h = _serve({"/": (200, good), "/hollow": (200, hollow)})
        with tempfile.TemporaryDirectory() as tdh:
            apph = os.path.join(tdh, "server", "app")
            os.makedirs(apph, exist_ok=True)
            for name in ("index", "hollow"):
                open(os.path.join(apph, name + ".meta"), "w").write(
                    json.dumps({"headers": {"x-nextjs-stale-time": "300"}}))
                open(os.path.join(apph, name + ".html"), "w").write("<html></html>")
            bh = os.path.join(tdh, "baseline.json")
            write_baseline(bh, {"/": len(good), "/hollow": 60000}, "fixture-build-0001", "fixture")
            buf2 = _io.StringIO()
            rc_h = run("http://127.0.0.1:%d" % srv_h.server_address[1], tdh, 2, 5.0, out=buf2,
                       baseline_path=bh)
            check("proof 2: the gate REDS on that page", rc_h == 1)
            check("proof 2: the failure names the served bytes and the floor",
                  "/hollow" in buf2.getvalue() and "floor 60000" in buf2.getvalue())
            check("proof 2: the page that met its floor is not named in the same pass",
                  "STALE: 1 of" in buf2.getvalue())

        # ---------------------------------------------------------------- the tolerance band
        # The band is the larger of 2 KB and 1 percent. Both branches are asserted, in both
        # directions, because a band that only ever passes is not a check and a band that only ever
        # fails is the absolute floor it replaced.
        check("band: a 100 KB floor tolerates 2 KB (the flat part)", floor_tolerance(100_000) == 2048)
        check("band: a 400 KB floor tolerates 4 KB (the percent part)", floor_tolerance(400_000) == 4000)
        check("band: a 1 KB floor still tolerates 2 KB, not 10 bytes", floor_tolerance(1000) == 2048)

        band_page = ("<html><head><title>Page</title></head><body><h1>Heading</h1><p>"
                     + "y" * 200_000 + "</p></body></html>").encode()
        srv_b = _serve({"/": (200, band_page)})
        with tempfile.TemporaryDirectory() as tdb:
            appb = os.path.join(tdb, "server", "app")
            os.makedirs(appb, exist_ok=True)
            open(os.path.join(appb, "index.meta"), "w").write(
                json.dumps({"headers": {"x-nextjs-stale-time": "300"}}))
            open(os.path.join(appb, "index.html"), "w").write("<html></html>")
            base = len(band_page)
            for label, floor, want in (
                    ("a page 2,000 bytes under its floor is INSIDE the band and passes", base + 2_000, 0),
                    ("a page 2,048 bytes under its floor is still inside and passes", base + 2_048, 0),
                    ("a page 2,049 bytes under its floor is OUTSIDE the band and fails", base + 2_049, 1),
                    ("a page 40,000 bytes under its floor fails by a mile", base + 40_000, 1)):
                bb = os.path.join(tdb, "baseline.json")
                write_baseline(bb, {"/": floor}, "fixture-build-0001", "fixture")
                rc_b = run("http://127.0.0.1:%d" % srv_b.server_address[1], tdb, 2, 5.0,
                           out=open(os.devnull, "w"), baseline_path=bb)
                check("band: " + label, rc_b == want)

            # the percent branch, where 1 percent is larger than 2 KB
            big = ("<html><head><title>Page</title></head><body><h1>Heading</h1><p>"
                   + "z" * 500_000 + "</p></body></html>").encode()
            srv_c = _serve({"/": (200, big)})
            with tempfile.TemporaryDirectory() as tdc:
                appc = os.path.join(tdc, "server", "app")
                os.makedirs(appc, exist_ok=True)
                open(os.path.join(appc, "index.meta"), "w").write(
                    json.dumps({"headers": {"x-nextjs-stale-time": "300"}}))
                open(os.path.join(appc, "index.html"), "w").write("<html></html>")
                basec = len(big)
                for label, floor, want in (
                        ("at 500 KB a 4,000-byte shortfall is inside the 1 percent band", basec + 4_000, 0),
                        ("at 500 KB a 10,000-byte shortfall is outside it", basec + 10_000, 1)):
                    bc = os.path.join(tdc, "baseline.json")
                    write_baseline(bc, {"/": floor}, "fixture-build-0001", "fixture")
                    rc_c = run("http://127.0.0.1:%d" % srv_c.server_address[1], tdc, 2, 5.0,
                               out=open(os.devnull, "w"), baseline_path=bc)
                    check("band: " + label, rc_c == want)

        # A ROUTE WITH NO BASELINE FAILS - a new route is the hole, not a free pass.
        with tempfile.TemporaryDirectory() as tdn:
            appn = os.path.join(tdn, "server", "app")
            os.makedirs(appn, exist_ok=True)
            for name in ("index", "hollow"):
                open(os.path.join(appn, name + ".meta"), "w").write(
                    json.dumps({"headers": {"x-nextjs-stale-time": "300"}}))
                open(os.path.join(appn, name + ".html"), "w").write("<html></html>")
            bn = os.path.join(tdn, "baseline.json")
            write_baseline(bn, {"/": len(good)}, "fixture-build-0001", "fixture")
            buf3 = _io.StringIO()
            rc_n = run("http://127.0.0.1:%d" % srv_h.server_address[1], tdn, 2, 5.0, out=buf3,
                       baseline_path=bn)
            check("a route with no baseline FAILS rather than passing by default", rc_n == 1)
            check("the no-baseline failure says so", "no byte floor for this route" in buf3.getvalue())

        # A ROUTE THAT DISAPPEARS FROM THE BUILD FAILS.
        with tempfile.TemporaryDirectory() as tdg:
            appg = os.path.join(tdg, "server", "app")
            os.makedirs(appg, exist_ok=True)
            open(os.path.join(appg, "index.meta"), "w").write(
                json.dumps({"headers": {"x-nextjs-stale-time": "300"}}))
            open(os.path.join(appg, "index.html"), "w").write("<html></html>")
            bg = os.path.join(tdg, "baseline.json")
            write_baseline(bg, {"/": len(good), "/safety": 122755}, "fixture-build-0001", "fixture")
            buf4 = _io.StringIO()
            rc_g = run("http://127.0.0.1:%d" % srv_h.server_address[1], tdg, 2, 5.0, out=buf4,
                       baseline_path=bg)
            check("a route in the baseline that the build no longer asserts FAILS", rc_g == 1)
            check("the disappearance is named in a GONE line",
                  "GONE:" in buf4.getvalue() and "/safety" in buf4.getvalue())

            # NO BASELINE AT ALL FAILS CLOSED.
            buf5 = _io.StringIO()
            rc_nb = run("http://127.0.0.1:%d" % srv_h.server_address[1], tdg, 2, 5.0, out=buf5)
            check("a pass with no baseline at all fails closed",
                  rc_nb == 1 and "no usable byte floor" in buf5.getvalue())

        # A FLOOR WITH NO PROVENANCE IS REFUSED, and a missing baseline is an error, not an empty floor.
        with tempfile.TemporaryDirectory() as tdr:
            br = os.path.join(tdr, "baseline.json")
            json.dump({"routes": {"/": {"bytes": 100}}}, open(br, "w"))
            fl, err = load_baseline(br)
            check("a floor with no build and no ratification date is refused",
                  fl == {} and err is not None and "ratification" in err)
            check("a missing baseline file is an error, not an empty floor",
                  load_baseline(os.path.join(tdr, "nope.json"))[1] is not None)

    srv.shutdown()
    print("self-test: %d passed, %d failed" % (passed, failed))
    return 0 if failed == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", help="e.g. http://127.0.0.1:3037")
    ap.add_argument("--next-dir", help="the build's .next directory")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--baseline", help="the committed byte-floor baseline; default is %s beside this script" % BASELINE_NAME)
    ap.add_argument("--record-baseline", help="measure the served bytes and write a baseline here, then exit")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if a.record_baseline:
        if not a.base or not a.next_dir:
            ap.error("--base and --next-dir are required with --record-baseline")
        return record(a.base, a.next_dir, a.concurrency, a.timeout, a.record_baseline)
    if not a.base or not a.next_dir:
        ap.error("--base and --next-dir are required unless --self-test")
    return run(a.base, a.next_dir, a.concurrency, a.timeout,
               baseline_path=a.baseline or default_baseline_path())


if __name__ == "__main__":
    sys.exit(main())

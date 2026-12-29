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

THE RULE THAT MAKES THIS HONEST: requesting a stale ISR route triggers a
background re-render, so a second request looks healthy. This pass therefore
NEVER retries a route to get a better answer. One request, one body, assert on
that. A route that heals is evidence, not a pass, and the stale list is printed
whether or not the pass fails.

Exit codes:
  0  every route's first response was clean
  1  at least one route served an empty state (the stale list says which)
  2  enumeration found no routes: a pass over an empty set is a file, not a guard
  3  usage or IO error

Usage:
  mv-postflip-pages.py --base http://127.0.0.1:3037 --next-dir /path/to/.next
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

_HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util as _ilu  # noqa: E402

_spec = _ilu.spec_from_file_location("size_floor", os.path.join(_HERE, "mv-page-size-floor.py"))
size_floor = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(size_floor)  # noqa: E402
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


def run(base: str, next_dir: str, concurrency: int, timeout: float, out=sys.stdout,
        size_baseline: str | None = None, sizes_out: str | None = None,
        extra_routes: list[str] | None = None) -> int:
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

    results = {}
    sizes = {}
    lock = threading.Lock()
    # Routes named on the command line that the build does not prerender (a dynamic page
    # is still a page a member receives). Measured for the size floor only; the
    # prerender assertions above do not apply to them because there is no baked body.
    extra_routes = [r for r in (extra_routes or []) if r]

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
        with lock:
            # The served byte count of THIS response - the number the size floor measures.
            # Only for routes this gate actually asserts (prerendered HTML baked at 200):
            # a redirect body of 14 bytes is not a page and must not need a floor.
            if route["html"] and route["status"] == 200:
                sizes[route["route"]] = len(body)
        reasons = judge(body) if route["status"] == 200 else []
        if code != route["status"]:
            reasons = reasons + ["status %d, build says %d" % (code, route["status"])]
        with lock:
            results[route["route"]] = reasons

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(one, routes))

    for route in extra_routes:
        try:
            code, body = fetch_first_body(base, route, timeout)
            if code == 200:
                with lock:
                    sizes[route] = len(body)
            else:
                print("  extra route %s answered %d, not measured" % (route, code), file=out)
        except Exception as exc:
            print("  extra route %s failed: %s" % (route, exc), file=out)

    stale = sorted(r for r, why in results.items() if why)
    no_window = [r["route"] for r in routes if r["stale_time"] in (None, "", "0", "false")]
    non_html = [r["route"] for r in routes if not r["html"]]
    checked = [r["route"] for r in routes if r["html"]]
    non_200 = [r["route"] for r in routes if r["status"] != 200]

    print("routes enumerated: %d (%d prerendered HTML, %d non-HTML artefacts)" % (len(routes), len(html_routes), len(non_html)), file=out)
    print("asserted on first response only, no retries, concurrency %d" % concurrency, file=out)
    if non_html:
        print("  NOT asserted (not a page): %s" % ", ".join(non_html), file=out)
    if non_200:
        print("  baked with a non-200 status, body not asserted: %s" % ", ".join(non_200), file=out)
    if no_window:
        print("  NO revalidate window (a bad bake here never heals): %s" % ", ".join(no_window), file=out)
    else:
        print("  every route carries a revalidate window", file=out)

    if sizes_out:
        # The numbers a person ratifies into the committed baseline. This pass never writes the
        # baseline itself: a floor the build can move is not a floor.
        try:
            with open(sizes_out, "w") as fh:
                json.dump(sizes, fh, indent=1, sort_keys=True)
            print("served sizes written to %s (%d routes)" % (sizes_out, len(sizes)), file=out)
        except OSError as exc:
            print("could not write %s: %s" % (sizes_out, exc), file=out)
            return 2

    floor_rc = 0
    if size_baseline:
        try:
            baseline = json.load(open(size_baseline))
        except (OSError, ValueError) as exc:
            print("FAIL: cannot read the size baseline %s: %s" % (size_baseline, exc), file=out)
            return 2
        # The prerendered set as THIS build enumerated it, so a route that stopped being
        # prerendered cannot leave every prerender check while the gate stays green.
        prerendered = {r["route"] for r in routes if r["html"]}
        problems = size_floor.check(sizes, baseline, prerendered)
        if problems:
            print("SIZE FLOOR: %d route(s) below or outside the ratified floor" % len(problems), file=out)
            for problem in problems:
                print("  " + problem, file=out)
            floor_rc = 1
        else:
            print("SIZE FLOOR: %d routes at or above their ratified floor" % len(sizes), file=out)

    if stale:
        print("STALE: %d of %d asserted pages served an empty state" % (len(stale), len(checked)), file=out)
        for route in stale:
            print("  %-40s %s" % (route, "; ".join(results[route])), file=out)
        return 1
    print("CLEAN: every route's first response passed", file=out)
    return floor_rc


# ---------------------------------------------------------------- self-test
def _serve(routes: dict[str, tuple[int, bytes]], status_map: dict[str, int] | None = None,
           extra_headers: dict[str, dict[str, str]] | None = None):
    """A stub server that answers each path with fixed bytes, for the self-test."""
    statuses = status_map or {}
    headers_for = extra_headers or {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = routes.get(self.path)
            if body is None:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"not found")
                return
            code, payload = body
            self.send_response(code)
            for k, v in headers_for.get(self.path, {}).items():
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

        rc = run("http://127.0.0.1:%d" % port, td, 4, 5.0, out=open(os.devnull, "w"))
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
            rc3 = run("http://127.0.0.1:%d" % srv3.server_address[1], td3, 2, 5.0, out=open(os.devnull, "w"))
        check("a 307 route is measured as 307, not followed to its target's 200", rc3 == 0)
        check("the fetch itself does not follow a redirect",
              fetch_first_body("http://127.0.0.1:%d" % srv3.server_address[1], "/old", 5.0)[0] == 307)

        # A route that cannot be reached must be a named refusal, not a traceback.
        import io as _io
        buf = _io.StringIO()
        rc_nr = run("http://127.0.0.1:1", td, 2, 1.0, out=buf)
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
            check("a status the build did not declare exits 1", run("http://127.0.0.1:%d" % srv2.server_address[1], td2, 2, 5.0, out=open(os.devnull, "w")) == 1)

    srv.shutdown()
    print("self-test: %d passed, %d failed" % (passed, failed))
    return 0 if failed == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", help="e.g. http://127.0.0.1:3037")
    ap.add_argument("--next-dir", help="the build's .next directory")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--size-baseline", help="committed per-route byte floor JSON")
    ap.add_argument("--sizes-out", help="write the served byte count per route here")
    ap.add_argument("--extra-routes", default="",
                    help="comma-separated pages the build does not prerender but the site serves")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.base or not a.next_dir:
        ap.error("--base and --next-dir are required unless --self-test")
    return run(a.base, a.next_dir, a.concurrency, a.timeout,
               size_baseline=a.size_baseline, sizes_out=a.sizes_out,
               extra_routes=[r.strip() for r in a.extra_routes.split(",") if r.strip()])


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Fail when a deployed site cannot draw its own share cards.

On 2026-12-20 every /api/og/* endpoint answered 500 on live: the service runs as
manavivaha and wrote its preview cache into /tmp/previews, which was owned by
ubuntu. A chmod 1777 did not fix it on its own - the sticky bit stops one user
replacing another user's file, and three cached PNGs were still owned by ubuntu.
So the endpoint was broken for a day, and the first thing to notice was a member
whose shared link had no preview.

Nothing in the deploy path asked the site whether it could draw a card. This does,
after the flip, from the outside: it reads the bytes, not a status code alone.

Two rules are deliberate:
  * The plain card and the same card with ?title=... must differ in size. A handler
    that ignores the parameter would answer the same bytes, which is a card that
    silently drops the title a member shared.
  * A profile card is compared against the plain card ONLY when the operator says
    the profile is approved. The handler answers the generic card for an unapproved
    member on purpose, so that a share card never leaks a name; asserting "must
    differ" unconditionally would fail a correct system.

Usage:
  og-endpoints.py <base-url> [--profile-id ID] [--approved]
  og-endpoints.py --self-test
"""
from __future__ import annotations

import sys
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

PNG = b"\x89PNG\r\n\x1a\n"
TIMEOUT = 20


def fetch(url: str) -> tuple[int, str, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "manavivaha-og-guard/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type", "") if exc.headers else "", exc.read() or b""


def check(base: str, profile_id: str = "", approved: bool = False) -> list[str]:
    base = base.rstrip("/")
    failures: list[str] = []
    plain_status, plain_type, plain_body = fetch(base + "/api/og/site.png")
    if plain_status != 200:
        failures.append(f"/api/og/site.png answered {plain_status}, expected 200")
    if "image/png" not in plain_type.lower():
        failures.append(f"/api/og/site.png content-type is {plain_type!r}, expected image/png")
    if len(plain_body) == 0:
        failures.append("/api/og/site.png answered an empty body")

    titled_status, titled_type, titled_body = fetch(base + "/api/og/site.png?title=Guard")
    if titled_status != 200:
        failures.append(f"/api/og/site.png?title=Guard answered {titled_status}, expected 200")
    if "image/png" not in titled_type.lower():
        failures.append(f"/api/og/site.png?title=Guard content-type is {titled_type!r}, expected image/png")
    if len(titled_body) == 0:
        failures.append("/api/og/site.png?title=Guard answered an empty body")
    if len(plain_body) and len(titled_body) and len(plain_body) == len(titled_body):
        failures.append(
            "the title parameter changed nothing: /api/og/site.png and ?title=Guard "
            f"are both {len(plain_body)} bytes, so the drawn card ignores the title"
        )

    if profile_id:
        prof_status, prof_type, prof_body = fetch(f"{base}/api/og/profile/{profile_id}.png")
        if prof_status != 200:
            failures.append(f"/api/og/profile/{profile_id}.png answered {prof_status}, expected 200")
        if "image/png" not in prof_type.lower():
            failures.append(f"/api/og/profile/{profile_id}.png content-type is {prof_type!r}, expected image/png")
        if len(prof_body) == 0:
            failures.append(f"/api/og/profile/{profile_id}.png answered an empty body")
        if approved and len(prof_body) and len(plain_body) and len(prof_body) == len(plain_body):
            failures.append(
                f"/api/og/profile/{profile_id}.png is byte-identical in size to the generic "
                f"card ({len(prof_body)} bytes) for a profile reported as approved"
            )
    return failures


class _Handler(BaseHTTPRequestHandler):
    """A site that answers share cards the way the real one does, or breaks."""

    def log_message(self, *_args):  # keep the self-test quiet
        pass

    def do_GET(self):  # noqa: N802 - http.server's name
        path = self.path
        # /ignores-title serves the same bytes with and without a title: the defect
        # this guard exists to catch, and the reason the self-test can prove it does.
        ignores_title = path.startswith("/ignores-title")
        if ignores_title:
            path = path[len("/ignores-title"):] or "/"
        if path.startswith("/api/og/site.png"):
            body = PNG + b"generic-card"
            if "title=" in path and not ignores_title:
                body = PNG + b"generic-card-with-a-title-drawn-on-it"
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/api/og/profile/"):
            # Unapproved member: the handler answers the generic card, on purpose.
            body = PNG + b"generic-card"
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()


def self_test() -> int:
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    failures = 0
    try:
        passing = check(base, "MV1000", approved=False)
        print("1. an unapproved profile card is allowed to equal the generic card:", "PASS" if not passing else f"FAIL {passing}")
        failures += bool(passing)

        must_fail = check(base, "MV1000", approved=True)
        caught = any("byte-identical" in f for f in must_fail)
        print("2. an APPROVED profile whose card equals the generic one is caught:", "PASS" if caught else f"FAIL {must_fail}")
        failures += not caught

        # A handler that ignores ?title has to fail even though every status is 200.
        broken = check(base + "/ignores-title")
        caught_title = any("title parameter changed nothing" in f for f in broken)
        print("3. a handler that ignores ?title is caught:", "PASS" if caught_title else f"FAIL {broken}")
        failures += not caught_title
    finally:
        server.shutdown()
        server.server_close()
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    args = [a for a in argv[1:] if not a.startswith("--")]
    approved = "--approved" in argv
    profile_id = ""
    for i, arg in enumerate(argv):
        if arg == "--profile-id" and i + 1 < len(argv):
            profile_id = argv[i + 1]
    if not args:
        print(__doc__.strip().split("Usage:")[-1].strip())
        return 2
    base = args[0]
    failures = check(base, profile_id, approved)
    if failures:
        for failure in failures:
            print("FAIL:", failure)
        return 1
    print(f"OK: share cards answer image/png on {base}"
          + (f" (profile {profile_id}{', approved' if approved else ''})" if profile_id else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

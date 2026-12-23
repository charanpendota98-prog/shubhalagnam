#!/usr/bin/env python3
"""Is the site actually serving? Ask an API route, not /healthz.

On 2026-12-23 the backend crash-looped for about fifty seconds and https://manavivaha.in/healthz
answered 200 the whole time: that path is rendered by the Next frontend, so it proves the
frontend is up and says nothing about the API behind it. Every "healthz 200" reported that
morning was true and meant less than it looked.

So this probe asks a real API route through the edge and requires a parseable JSON answer:

  GET {base}/api/search?q=reddy   -> 200 AND a JSON object with a results list

A page, an error card, a 502, an HTML error document or a timeout is RED. /healthz is still
fetched, but only to report the buildId; it can never turn the probe green on its own.

Exit 0 green, 1 red, with one line saying which check failed and what came back.

Usage:
  mv-health-probe.py                                  # https://manavivaha.in
  mv-health-probe.py --base http://127.0.0.1:8031     # any instance
  mv-health-probe.py --quiet                          # only print on failure
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

DEFAULT_ROUTE = "/api/search?q=reddy"


def fetch(url, timeout):
    req = urllib.request.Request(url, headers={"user-agent": "mv-health-probe/1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, res.read(200_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(200_000).decode("utf-8", "replace")
    except Exception as exc:                     # refused, DNS, timeout, TLS
        return 0, "%s: %s" % (type(exc).__name__, exc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://manavivaha.in")
    ap.add_argument("--route", default=DEFAULT_ROUTE)
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    base = args.base.rstrip("/")
    problems = []

    status, body = fetch(base + args.route, args.timeout)
    api_ok = False
    detail = ""
    if status != 200:
        detail = "HTTP %s" % (status or "no answer")
    else:
        try:
            payload = json.loads(body)
        except Exception:
            detail = "200 but the body is not JSON (a page is not an API answer): %r" % body[:120]
        else:
            if isinstance(payload, dict) and isinstance(payload.get("results"), list):
                api_ok = True
            else:
                detail = "200 JSON without a results list: %r" % body[:120]
    if not api_ok:
        problems.append("API %s -> %s" % (args.route, detail))

    # Informational only. It must never be able to make the probe green.
    hz_status, hz_body = fetch(base + "/healthz", args.timeout)
    build = ""
    if hz_status == 200:
        try:
            build = str(json.loads(hz_body).get("buildId") or "")
        except Exception:
            build = ""

    if problems:
        print("RED  %s  %s" % (base, "; ".join(problems)))
        if hz_status == 200:
            print("     (/healthz is 200%s - which is exactly why it is not the check)"
                  % (" buildId " + build if build else ""))
        return 1

    if not args.quiet:
        print("GREEN %s  %s ok%s" % (base, args.route, "  buildId " + build if build else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

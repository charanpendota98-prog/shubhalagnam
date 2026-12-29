#!/usr/bin/env python3
"""mv-page-size-floor.py - an absolute byte floor per served page route.

WHY: the post-flip page gate asserts a non-empty title, a non-empty h1 and at least one
option per select. A page that bakes a valid title, a valid h1 and nothing under them
passes all three. On 2026-12-22 /safety baked a chooser with zero options inside a
104,349-byte page; a page with the chooser removed entirely would have passed.

WHY A COMMITTED BASELINE AND NOT THE PREVIOUS BUILD: a baseline refreshed by the thing it
checks is not a check. The baseline is a JSON file in the repo, route -> {bytes, build,
ratified_at}, changed only by a diff a person writes and a reviewer sees.

WHY ABSOLUTE BYTES AND NOT A PERCENTAGE: a percentage of a shrinking build shrinks with
it, so a page that empties over three deploys trips nothing. A number does not move unless
someone moves it.

THE VERDICTS, none of which is a warning:
  below floor          the route served fewer bytes than its ratified floor
  no baseline          the route has never had a floor, so the gate never checked it
  route missing        a route in the baseline did not appear in the served set
  floor below minimum  a ratified floor that is absurdly small is a broken baseline

Usage:
  mv-page-size-floor.py --baseline page-size-baseline.json --observed sizes.json
  mv-page-size-floor.py --self-test
Exit: 0 clean, 1 at least one violation, 2 usage/IO.
"""
from __future__ import annotations

import argparse
import json
import sys

MIN_SENSIBLE_FLOOR = 2000


def check(observed, baseline, prerendered=None):
    """Every reason the served set does not honour the baseline. Empty list means clean.

    prerendered: the set of routes the build still prerenders. When it is given, a baseline
    route that is SERVED but no longer prerendered is a problem unless the baseline lists it
    under not_prerendered with a reason. Without that, a page can quietly leave every
    prerender-based check and the gate keeps reporting green over a set that shrank - which
    is how /safety left the enumeration while still being the page that broke.
    """
    routes = (baseline or {}).get("routes") or {}
    excused = (baseline or {}).get("not_prerendered") or {}
    problems = []
    if not routes:
        return ["the baseline carries no routes: a floor over an empty set is a file, not a check"]

    for route in sorted(routes):
        floor = int((routes[route] or {}).get("bytes") or 0)
        if floor < MIN_SENSIBLE_FLOOR:
            problems.append("%s: ratified floor %d is below the %d-byte minimum - fix the baseline"
                            % (route, floor, MIN_SENSIBLE_FLOOR))
            continue
        if route not in observed:
            problems.append("%s: in the baseline but not served - a floor that stopped being checked" % route)
            continue
        served = int(observed[route])
        if prerendered is not None and route not in prerendered:
            excuse = str(excused.get(route) or "").strip()
            if not excuse:
                problems.append("%s: served but NOT prerendered any more - every prerender check "
                                "has stopped covering it; add it to not_prerendered with a reason"
                                % route)
        if served < floor:
            problems.append("%s: served %d bytes, floor is %d (%d short, %.1f%% of the floor)"
                            % (route, served, floor, floor - served, 100.0 * served / floor))

    for route in sorted(observed):
        if route not in routes:
            problems.append("%s: no baseline for this route; add one in this PR" % route)

    for route in sorted(excused):
        if not str(excused.get(route) or "").strip():
            problems.append("%s: listed in not_prerendered with no reason - an excuse needs one" % route)
        if route not in routes:
            problems.append("%s: excused from prerendering but has no floor in the baseline" % route)
    return problems


def emit(observed, build, ratified_at):
    """The baseline a person commits. Never called by the gate itself."""
    return {
        "note": "Absolute byte floor per prerendered route. Changed only by a reviewed diff.",
        "build": build,
        "ratified_at": ratified_at,
        "routes": {r: {"bytes": int(observed[r]), "build": build, "ratified_at": ratified_at}
                   for r in sorted(observed)},
    }


def _self_test():
    """The two measurements that make this gate worth having, as fixtures."""
    baseline = {"routes": {
        "/safety": {"bytes": 130000, "build": "fixture", "ratified_at": "2026-12-23"},
        "/": {"bytes": 90000, "build": "fixture", "ratified_at": "2026-12-23"},
    }}
    defect = check({"/safety": 104349, "/": 90000}, baseline)
    ok1 = any("/safety" in p and "104349" in p for p in defect)
    emptied = check({"/safety": 900, "/": 90000}, baseline)
    ok2 = any("/safety" in p and "900 bytes" in p for p in emptied)
    nobase = check({"/safety": 130000, "/": 90000, "/new-page": 50000}, baseline)
    ok3 = any("/new-page" in p and "no baseline" in p for p in nobase)
    missing = check({"/": 90000}, baseline)
    ok4 = any("/safety" in p and "not served" in p for p in missing)
    ok5 = check({"/safety": 130000, "/": 90000}, baseline) == []
    broken = check({"/safety": 130000, "/": 90000},
                   {"routes": {"/safety": {"bytes": 10}, "/": {"bytes": 90000}}})
    ok6 = any("below the" in p for p in broken)
    # The drift rule: served but no longer prerendered, and not excused.
    drift = check({"/safety": 130000, "/": 90000}, baseline, prerendered={"/"})
    ok7 = any("/safety" in p and "NOT prerendered" in p for p in drift)
    excused_ok = check({"/safety": 130000, "/": 90000},
                       {"routes": baseline["routes"],
                        "not_prerendered": {"/safety": "dynamic since build 3c93e118"}},
                       prerendered={"/"})
    ok8 = excused_ok == []
    excused_noreason = check({"/safety": 130000, "/": 90000},
                             {"routes": baseline["routes"], "not_prerendered": {"/safety": "  "}},
                             prerendered={"/"})
    ok9 = any("no reason" in p for p in excused_noreason)

    checks = [
        ("the real /safety defect (104,349 bytes under a 130,000 floor) reds", ok1),
        ("a page emptied to 900 bytes under a valid title and h1 reds", ok2),
        ("a route with no baseline reds and says so", ok3),
        ("a baseline route missing from the served set reds", ok4),
        ("a healthy set passes", ok5),
        ("an absurd ratified floor is refused rather than honoured", ok6),
        ("a route served but no longer prerendered reds as drift", ok7),
        ("the same route passes once it is excused with a reason", ok8),
        ("an excuse with no reason is itself a failure", ok9),
    ]
    for name, ok in checks:
        print(("PASS  " if ok else "FAIL  ") + name)
    bad = sum(1 for _, ok in checks if not ok)
    print("%d/%d size-floor properties hold" % (len(checks) - bad, len(checks)))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline")
    ap.add_argument("--observed")
    ap.add_argument("--emit")
    ap.add_argument("--build", default="")
    ap.add_argument("--ratified-at", default="")
    ap.add_argument("--prerendered", help="file listing the routes the build still prerenders")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    if a.self_test:
        return _self_test()
    if a.emit:
        if not a.observed or not a.build or not a.ratified_at:
            print("--emit needs --observed, --build and --ratified-at", file=sys.stderr)
            return 2
        observed = json.load(open(a.observed))
        json.dump(emit(observed, a.build, a.ratified_at), open(a.emit, "w"), indent=1, sort_keys=False)
        print("wrote %s with %d routes from build %s" % (a.emit, len(observed), a.build))
        return 0
    if not a.baseline or not a.observed:
        print("need --baseline and --observed (or --self-test)", file=sys.stderr)
        return 2
    try:
        baseline = json.load(open(a.baseline))
        observed = json.load(open(a.observed))
    except (OSError, ValueError) as exc:
        print("cannot read the baseline or the observed sizes: %s" % exc, file=sys.stderr)
        return 2

    prerendered = None
    if a.prerendered:
        try:
            prerendered = set(json.load(open(a.prerendered)))
        except (OSError, ValueError) as exc:
            print("cannot read the prerendered list: %s" % exc, file=sys.stderr)
            return 2
    problems = check(observed, baseline, prerendered)
    if problems:
        for p in problems:
            print("FLOOR  " + p)
        print("FAIL: %d route(s) are below or outside the ratified size floor" % len(problems))
        return 1
    print("size floor: %d routes at or above their ratified floor" % len(observed))
    return 0


if __name__ == "__main__":
    sys.exit(main())

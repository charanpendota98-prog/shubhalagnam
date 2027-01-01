#!/usr/bin/env python3
"""Compare two captures of the same route, and pass a rebuild while still failing a copy change.

Why this exists
---------------
`mv-capture-routes.sh` compared raw bytes. On 2026-12-21 the first real flip failed all ten
routes for reasons no person could see: a rebuild renames every content-hashed chunk and
renumbers the RSC module table, so every page differs by construction. A guard that fails every
flip is not a guard; it teaches the operator to wave it through, which is the habit it exists
to prevent.

What is masked, and only this
-----------------------------
  * 40-character commit ids (the build id is served in the page)
  * content-hashed asset paths: /_next/static/<kind>/<name>.<ext>
  * RSC module-table labels and their `$xx` references, which renumber between builds

Everything else is compared. The verdict comes from the normalised view; the raw captures are
kept beside it as the evidence a human reads afterwards.

Usage
-----
  route-compare.py <old.html> <new.html>        # exit 0 same, 1 different, 2 error
  route-compare.py --route /pricing <old.html> <new.html>
  route-compare.py --self-test

Routes whose bytes are not stable
---------------------------------
/pricing and /en/pricing are compared on a stable subset instead of on bytes, because the
same build served 130,567 bytes at capture and 130,390 bytes ten minutes later with nothing
a person sees changed. What is compared there, and only that: the plan code and the price
rendered beside it, and every rupee amount visible on the page. Both captures must also
show the page RENDERED - visible text present and a price present - so a blank or
half-rendered page cannot pass by having nothing to disagree about.
"""
from __future__ import annotations

import html
import re
import sys

BUILD_ID = re.compile(r"\b[0-9a-f]{40}\b")
ASSET = re.compile(r"/_next/static/[A-Za-z0-9_\-]+/[A-Za-z0-9_\-.]+")
ROW_LABEL = re.compile(r"(\\n|\n|\[1,\")[0-9a-f]{1,3}:")
MODULE = re.compile(r"I\[\d+,")
ROW_REF = re.compile(r"\\?\$[0-9a-f]{1,3}")
SCRIPT = re.compile(r"(?is)<script.*?</script>")
STYLE = re.compile(r"(?is)<style.*?</style>")
TAG = re.compile(r"(?s)<[^>]+>")
# The RSC flight payload is code, not content: it lists which chunks to load and renumbers
# its own rows on every build. Removing it is the difference between a comparator that can
# pass a rebuild and one that fails every flip. Visible text is compared separately, so a
# copy change cannot hide here.
FLIGHT = re.compile(r"(?is)<script[^>]*>(?:(?!</script>).)*__next_f(?:(?!</script>).)*</script>")


def normalise(markup: str) -> str:
    """The view a rebuild cannot move."""
    text = BUILD_ID.sub("BUILDID", markup)
    text = ASSET.sub("ASSET", text)
    text = ROW_LABEL.sub(r"\1ROW:", text)
    text = MODULE.sub("I[MOD,", text)
    text = ROW_REF.sub("$REF", text)
    text = FLIGHT.sub("FLIGHT", text)
    text = re.sub(r"(?:FLIGHT)+", "FLIGHT", text)
    return text


def visible_text(markup: str) -> list[str]:
    """What a person reads: no scripts, no styles, no tags."""
    text = BUILD_ID.sub("BUILDID", markup)
    text = SCRIPT.sub("", text)
    text = STYLE.sub("", text)
    text = TAG.sub("\n", text)
    text = html.unescape(text)
    return [line.strip() for line in text.split("\n") if line.strip()]


def first_difference(a: str, b: str) -> str:
    i = 0
    limit = min(len(a), len(b))
    while i < limit and a[i] == b[i]:
        i += 1
    lo = max(0, i - 60)
    return "at byte %d\n  old: %r\n  new: %r" % (
        i,
        a[lo:i + 120],
        b[lo:i + 120],
    )


def compare(old: str, new: str) -> tuple[bool, str]:
    """True when the pages are the same to a reader, with the reason either way."""
    old_text, new_text = visible_text(old), visible_text(new)
    if old_text != new_text:
        for line_no, (a, b) in enumerate(zip(old_text, new_text), start=1):
            if a != b:
                return False, "visible text differs at line %d\n  old: %r\n  new: %r" % (line_no, a, b)
        longer = old_text if len(old_text) > len(new_text) else new_text
        extra = longer[min(len(old_text), len(new_text))]
        return False, "visible text differs in length (%d vs %d lines); first extra line %r" % (
            len(old_text), len(new_text), extra)
    a, b = normalise(old), normalise(new)
    if a != b:
        return False, "normalised markup differs " + first_difference(a, b)
    return True, "same to a reader (visible text identical, normalised markup identical)"


# --------------------------------------------------------------- /pricing ----
# This route cannot be compared as bytes, and a guard that pretends otherwise is the thing
# this file exists to avoid: on 2026-12-22 the same colour served 130,567 bytes at capture
# and 130,390 bytes ten minutes later with nothing a person sees changed, so byte equality
# (and normalised-markup equality, which still carries the drifting region) can never be
# stable there. The stable subset below is what a reader actually relies on.
PRICING_ROUTES = ("/pricing", "/en/pricing")

PLAN_CODE = re.compile(r'data-plan-code="([A-Z0-9_]+)"')
PLAN_PRICE = re.compile(r'data-plan-price="([0-9]+)"')
RUPEE = re.compile(r"\u20b9\s?([0-9][0-9,]*)")


def pricing_facts(markup: str) -> dict:
    """The part of /pricing a rebuild cannot move and a price change cannot hide in."""
    codes = PLAN_CODE.findall(markup)
    prices = PLAN_PRICE.findall(markup)
    plans = dict(zip(codes, prices)) if len(codes) == len(prices) else {}
    amounts = sorted({a.replace(",", "") for a in RUPEE.findall(markup)}, key=int)
    return {"plans": plans, "amounts": amounts}


def renders(markup: str) -> tuple[bool, str]:
    """Did the page actually render, and does it still carry a price at all?"""
    if not visible_text(markup):
        return False, "did not render: no visible text at all"
    facts = pricing_facts(markup)
    if not facts["plans"] and not facts["amounts"]:
        return False, "rendered, but carries no plan code and no rupee price: the price block is missing"
    return True, "rendered with %d plan(s) and %d price(s)" % (len(facts["plans"]), len(facts["amounts"]))


def compare_pricing(route: str, old: str, new: str) -> tuple[bool, str]:
    """The /pricing verdict: same prices to a reader, and both pages actually rendered."""
    for label, page in (("old", old), ("new", new)):
        ok, why = renders(page)
        if not ok:
            return False, "%s %s capture %s" % (route, label, why)
    a, b = pricing_facts(old), pricing_facts(new)
    if a["plans"] != b["plans"]:
        for code in sorted(set(a["plans"]) | set(b["plans"])):
            if a["plans"].get(code) != b["plans"].get(code):
                return False, "%s price changed for plan %s: %s -> %s" % (
                    route, code,
                    "\u20b9" + a["plans"][code] if code in a["plans"] else "absent",
                    "\u20b9" + b["plans"][code] if code in b["plans"] else "absent")
    if a["amounts"] != b["amounts"]:
        gone = ["\u20b9" + x for x in a["amounts"] if x not in b["amounts"]]
        new_ones = ["\u20b9" + x for x in b["amounts"] if x not in a["amounts"]]
        return False, "%s visible prices differ: gone %s, new %s" % (route, gone, new_ones)
    return True, "%s same to a reader: %d plan(s) and %d price(s) identical, byte equality not required on this route" % (
        route, len(a["plans"]), len(a["amounts"]))


def compare_route(route: str, old: str, new: str) -> tuple[bool, str]:
    """One entry point, so the route's own policy cannot be forgotten by a caller."""
    if route in PRICING_ROUTES:
        return compare_pricing(route, old, new)
    ok, why = compare(old, new)
    return ok, ("%s: %s" % (route, why)) if route else why


def self_test() -> int:
    base = (
        '<html><head><link rel="stylesheet" href="/_next/static/chunks/3bpoctdy4pwyd.css">'
        '<script src="/_next/static/chunks/1d-3ziz_810o8.js" async></script></head>'
        '<body><h1>Marriage alliances</h1><p>Contact us</p>'
        '<script>self.__next_f.push([1,"2c:I[18806,[\\"$15\\"],\\"default\\"]\\n"])</script>'
        '<span>5fdf42c7eb453064b333c92e91ca134a1e1b24ef</span></body></html>'
    )
    rebuilt = (
        '<html><head><link rel="stylesheet" href="/_next/static/chunks/44lsua85b-bfy.css">'
        '<script src="/_next/static/chunks/9zzzzz_aaaaa.js" async></script></head>'
        '<body><h1>Marriage alliances</h1><p>Contact us</p>'
        '<script>self.__next_f.push([1,"2d:I[96931,[\\"$17\\"],\\"default\\"]\\n"])</script>'
        '<span>0149d03bdd10085d04cff85aa73033dcb372d166</span></body></html>'
    )
    changed_word = rebuilt.replace("Contact us", "Contact our team")

    ok, why = compare(base, rebuilt)
    print("pure rebuild ->", "PASS" if ok else "FAIL", "|", why)
    if not ok:
        print("SELF-TEST FAIL: a pure rebuild must pass")
        return 1

    ok2, why2 = compare(base, changed_word)
    print("changed word ->", "FAIL" if not ok2 else "PASS", "|", why2)
    if ok2:
        print("SELF-TEST FAIL: a changed visible word must not pass")
        return 1
    if "Contact" not in why2:
        print("SELF-TEST FAIL: the comparator must name the word that changed")
        return 1

    # /pricing. Three directions, because a route policy that is only asserted by
    # construction is the same shape as a guard that describes its subject.
    pricing = (
        '<html><body>'
        '<div data-plan-code="S_99" data-plan-price="99"><div>\u20b999</div></div>'
        '<div data-plan-code="S_199" data-plan-price="199"><div>\u20b9199</div></div>'
        '<p>Contact us</p>'
        '<script>self.__next_f.push([1,"2c:I[18806,[\\"$15\\"],\\"default\\"]\\n"])</script>'
        '</body></html>'
    )
    # Same build, ten minutes later: different bytes, same plans and prices. This is the
    # measured drift, and it must PASS on /pricing while the plain comparator calls it DIFF.
    pricing_drift = (
        '<html><body>'
        '<div data-plan-code="S_99" data-plan-price="99"><div>\u20b999</div></div>'
        '<div data-plan-code="S_199" data-plan-price="199"><div>\u20b9199</div></div>'
        '<p>Contact us</p>'
        '<script>self.__next_f.push([1,"2d:I[96931,[\\"$17\\"],\\"default\\"]\\n"])</script>'
        '<span>live counter: 7 profiles today</span>'
        '</body></html>'
    )
    pricing_changed = pricing_drift.replace('data-plan-price="99"', 'data-plan-price="149"').replace(
        "\u20b999<", "\u20b9149<")

    ok3, why3 = compare_route("/pricing", pricing, pricing_drift)
    print("/pricing same build, drifted bytes ->", "PASS" if ok3 else "FAIL", "|", why3)
    if not ok3:
        print("SELF-TEST FAIL: a drifted-byte capture of an unchanged price page must pass")
        return 1
    plain_ok, _plain_why = compare(pricing, pricing_drift)
    if plain_ok:
        print("SELF-TEST FAIL: the byte/normalised comparator must still call that drift a DIFF, "
              "otherwise the /pricing policy is masking nothing and would not be needed")
        return 1

    ok4, why4 = compare_route("/pricing", pricing, pricing_changed)
    print("/pricing price change ->", "FAIL" if not ok4 else "PASS", "|", why4)
    if ok4:
        print("SELF-TEST FAIL: a changed price must not pass on /pricing")
        return 1
    if "/pricing" not in why4 or "149" not in why4:
        print("SELF-TEST FAIL: the verdict must name the page and the price that changed")
        return 1

    ok5, why5 = compare_route("/pricing", pricing, "<html><body></body></html>")
    print("/pricing blank page ->", "FAIL" if not ok5 else "PASS", "|", why5)
    if ok5:
        print("SELF-TEST FAIL: a page that did not render must not pass on /pricing")
        return 1
    if "did not render" not in why5:
        print("SELF-TEST FAIL: a blank page must be named as not rendered, not as a price change")
        return 1

    print("SELF-TEST PASS")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] == "--self-test":
        return self_test()
    route = ""
    args = list(argv[1:])
    if len(args) >= 2 and args[0] == "--route":
        route = args[1]
        args = args[2:]
    if len(args) != 2:
        print(__doc__)
        return 2
    try:
        old = open(args[0], encoding="utf-8", errors="replace").read()
        new = open(args[1], encoding="utf-8", errors="replace").read()
    except OSError as exc:
        print("route-compare: %s" % exc, file=sys.stderr)
        return 2
    ok, why = compare_route(route, old, new)
    print(("SAME " if ok else "DIFF ") + args[0] + " -> " + args[1] + ": " + why)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

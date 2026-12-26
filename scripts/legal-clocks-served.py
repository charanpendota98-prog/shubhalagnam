#!/usr/bin/env python3
"""Assert the two grievance clocks on the SERVED legal pages.

Reads the pages over HTTP - the HTML a member's browser receives - not the
source files. A page can say one thing in a component and another in the built
output (a stale build, a proxy, a prerendered route that did not rebuild), and
the member only ever sees the second one.

The clocks asserted here:
  IT (Intermediary Guidelines) Rules 2021, r.3(2)(a)(i) as substituted by
  G.S.R. 794(E) 28.10.2022 and amended by G.S.R. 120(E) 10.02.2026, in force
  20 February 2026 - acknowledge a complaint within 24 hours, resolve it
  within 7 days.
  Consumer Protection (E-Commerce) Rules 2020, r.4(5) - acknowledge a consumer
  complaint within 48 hours, redress it within one month.

Usage:
  python3 scripts/legal-clocks-served.py https://manavivaha.in
  python3 scripts/legal-clocks-served.py http://127.0.0.1:3210

Exit 0 only when every page states the current clocks and no page still carries
the superseded ones. Not wired into CI: it needs a running server to read.
"""
import re
import sys
import html
import urllib.request

# The same clock is written two ways in this product: "within 24 hours" on most pages and
# "acknowledged within 24h" on /privacy and /contact. Both state the same legal commitment, so a
# requirement may be a tuple of accepted spellings and passes when ANY of them is served. Without
# this the check asserted a spelling rather than a clock, and /en/contact was failed for saying
# "within 24h" - the exact words /en/privacy is required to use.
CLOCK_24H = ("within 24 hours", "within 24h")
CLOCK_48H = ("within 48 hours", "within 48h")
CLOCK_7D = ("within 7 days", "within 7d")

# path -> (language, must appear, must not appear)
PAGES = {
    "/privacy": (
        "te",
        ["24 గంటల్లో", "7 రోజుల్లో"],
        ["15 రోజుల్లో", "48 గంటల్లో"],
    ),
    "/en/privacy": (
        "en",
        [CLOCK_24H, CLOCK_7D],
        ["15 days", "48 hours"],
    ),
    "/terms": (
        "te",
        ["24 గంటల్లో", "7 రోజుల్లో", "48 గంటల్లో"],
        ["15 రోజుల్లో"],
    ),
    "/en/terms": (
        "en",
        [CLOCK_24H, CLOCK_7D, CLOCK_48H],
        ["15 days"],
    ),
    "/contact": (
        "te",
        ["24 గంటల్లో", "7 రోజుల్లో"],
        ["15 రోజుల్లో", "48 గంటల్లో"],
    ),
    "/en/contact": (
        "en",
        [CLOCK_24H, CLOCK_7D],
        ["15 days", "48 hours"],
    ),
    "/data-rights": (
        "te",
        ["24 గంటల్లో", "7 రోజుల్లో"],
        ["15 రోజుల్లో", "48 గంటల్లో"],
    ),
    "/en/data-rights": (
        "en",
        [CLOCK_24H, CLOCK_7D],
        ["15 days", "48 hours"],
    ),
    # /safety publishes the moderation clocks: the acknowledgement the IT Rules
    # set (24 hours, met when the report is sent) and the read window the queue
    # is staffed for (72 hours). The HTML carries the fallback sentence, so this
    # asserts what a member sees before the page's API call lands.
    "/safety": (
        "te",
        ["24 గంటల్లో", "72 గంటల్లో"],
        ["ప్రతి ఫిర్యాదును 72 గంటల్లో"],
    ),
    "/en/safety": (
        "en",
        [CLOCK_24H, "within 72 hours"],
        ["read every report within 72 hours"],
    ),
}

# The same sentence is served by the public API the page calls, so the value a
# member sees after the page loads is checked too - but only when asked, because
# a local build proxies /api to whatever BACKEND_URL it was built with.
API_PATH = "/api/safety/sla"
API_MUST = {"en": "acknowledge", "te": "తెలియజేస్తాం"}


def missing_from(text, must):
    """Requirements this page does not state, where a requirement may be any of several spellings.

    A plain string must appear as it is. A tuple passes when any one of its spellings appears,
    because the clock is the requirement and the wording is not.
    """
    missing = []
    for item in must:
        if isinstance(item, (tuple, list)):
            if not any(alt in text for alt in item):
                missing.append(item[0] + " (or " + ", ".join(repr(a) for a in item[1:]) + ")" if len(item) > 1 else item[0])
        elif item not in text:
            missing.append(item)
    return missing


def text_of(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        raw = r.read().decode("utf-8", "replace")
    body = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    body = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", html.unescape(body))


def check_api(base):
    """The live JSON the /safety page renders, not the fallback string."""
    import json
    url = base + API_PATH
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL {url}: could not read ({exc})")
        return 1
    en, te = str(data.get("message_en") or ""), str(data.get("message_telugu") or "")
    ack = data.get("report_ack_hours")
    if ack != 24 or API_MUST["en"] not in en or API_MUST["te"] not in te:
        print(f"FAIL {url}: ack={ack!r} en={en!r}")
        return 1
    print(f"ok   {url}: {en}")
    return 0


def main(base):
    base = base.rstrip("/")
    failures = 0
    for path, (lang, must, must_not) in PAGES.items():
        url = base + path
        try:
            text = text_of(url)
        except Exception as exc:  # noqa: BLE001 - the page is the thing under test
            print(f"FAIL {url}: could not read ({exc})")
            failures += 1
            continue
        missing = [s for s in missing_from(text, must)]
        stale = [s for s in must_not if s in text]
        if missing or stale:
            failures += 1
            detail = []
            if missing:
                detail.append("missing " + ", ".join(repr(s) for s in missing))
            if stale:
                detail.append("still says " + ", ".join(repr(s) for s in stale))
            print(f"FAIL {url} [{lang}]: " + "; ".join(detail))
        else:
            print(f"ok   {url} [{lang}]")
    if "--api" in sys.argv:
        failures += check_api(base)
    total = len(PAGES) + (1 if "--api" in sys.argv else 0)
    print(f"\n{total - failures}/{total} checks state the current clocks")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3000"))

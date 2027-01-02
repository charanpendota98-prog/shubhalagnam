"""The server rate class is safe only while the edge adds X-Forwarded-For.

hardening.server_side_request() treats a request as our own server when the peer is
loopback AND no X-Forwarded-For arrived. If the edge ever stops adding that header,
every visitor classifies as server and the anonymous allowance silently becomes 600 a
minute: no error, no log line, a public limit that no longer binds. Nothing in the
repository expressed that dependency.

This test pins both halves: the classification must stay as it is (failing closed would
key every visitor on 127.0.0.1 and collapse the site into one bucket), and a
browser-shaped request that lands in the server class must be counted so the change is
visible instead of silent.

Run with ``python test_server_class_tripwire.py``.
"""
from __future__ import annotations

import ipaddress
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hardening  # noqa: E402

passed = failed = 0


def check(label, ok):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print("FAIL", label)


class Req:
    def __init__(self, host, headers=None, url="http://127.0.0.1:8038/api/search"):
        self.client = type("C", (), {"host": host})()
        self.headers = dict(headers or {})
        self.url = url


BROWSER = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Safari/537.36"
OURS = "node"


def count():
    return int(hardening.abuse_snapshot().get("server_class_visitor_shaped", 0))


# 1. our own render: loopback, no forwarding header, no browser UA, no cookie
before = count()
check("our own render is the server class",
      hardening.server_side_request(Req("127.0.0.1", {"user-agent": OURS})) is True)
check("our own render does not raise the tripwire", count() == before)

# 2. a browser-shaped request with no forwarding header: the failure this guards
before = count()
check("browser-shaped loopback request is still classified server",
      hardening.server_side_request(Req("127.0.0.1", {"user-agent": BROWSER})) is True)
check("browser-shaped loopback request raises the tripwire", count() == before + 1)

# 3. a cookie alone is enough, whatever the UA says
before = count()
check("a cookie alone raises the tripwire",
      hardening.server_side_request(Req("127.0.0.1", {"user-agent": OURS, "cookie": "mv_session=abc"})) is True
      and count() == before + 1)

# 4. through the edge, with the header present: not the server class, no tripwire
before = count()
check("a forwarded request is not the server class",
      hardening.server_side_request(Req("127.0.0.1", {"user-agent": BROWSER, "x-forwarded-for": "203.0.113.9"})) is False)
check("a forwarded request does not raise the tripwire", count() == before)

# 5. off-box peer: never the server class, whatever it sends
before = count()
check("a non-loopback peer is not the server class",
      hardening.server_side_request(Req("203.0.113.9", {"user-agent": BROWSER})) is False)
check("a non-loopback peer does not raise the tripwire", count() == before)

# 6. the snapshot carries it, as an int
snap = hardening.abuse_snapshot()
check("abuse_snapshot carries the counter", "server_class_visitor_shaped" in snap)
check("the counter is an int", isinstance(snap["server_class_visitor_shaped"], int))

# 7. the other half: the allow-list that makes the forwarded address believable at all
saved = hardening._TRUSTED_PROXY_NETWORKS
try:
    hardening._TRUSTED_PROXY_NETWORKS = ()
    check("an unset allow-list reports itself unconfigured",
          hardening.trusted_proxy_posture()["configured"] is False)
    hardening._TRUSTED_PROXY_NETWORKS = (ipaddress.ip_network("127.0.0.1/32"),)
    posture = hardening.trusted_proxy_posture()
    check("a configured allow-list reports configured",
          posture["configured"] is True and posture["count"] == 1)
finally:
    hardening._TRUSTED_PROXY_NETWORKS = saved

print(f"checks passed={passed} failed={failed}")
sys.exit(1 if failed else 0)

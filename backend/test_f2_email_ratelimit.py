"""F2 regression: email-code endpoints must rate-limit per REAL client IP.

Bug: send-verify-email / verify-email / forgot-email / reset-email bucketed on
request.client.host. With TRUSTED_PROXY_CIDRS empty (the VM's actual env) the
direct peer is the Caddy reverse proxy, so ALL members shared one 10/hour
bucket - ~10 email codes/hour site-wide. Fix: those endpoints call
hardening.client_ip(), which honors trusted-proxy XFF and fails closed to the
direct peer otherwise.

This test proves the wiring: with client_ip resolving distinct client IPs,
each IP gets its own bucket; one IP's 11th call is 429 while a fresh IP is
served. In-memory buckets; isolated stores; no live writes.
"""
import os
import sys

os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("EMAIL_MODE", "mock")
os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

_TEST_STORE = isolate_test_stores("f2-email-ratelimit")

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("  ✅ " if cond else "  ❌ ") + name + (("  | " + str(extra)) if extra else ""))


from fastapi.testclient import TestClient  # noqa: E402
import main as M  # noqa: E402

c = TestClient(M.app)

ENDPOINTS = [
    ("/api/auth/send-verify-email", {"tsap_id": "TSAP-F2-TEST", "password": "x", "email": "a@b.co"}),
    ("/api/auth/verify-email", {"tsap_id": "TSAP-F2-TEST", "code": "12345678"}),
    ("/api/auth/forgot-email", {"email": "nobody@example.com"}),
    ("/api/auth/reset-email", {"email": "nobody@example.com", "code": "12345678", "password": "x"}),
]

# Wire check 1: all four endpoints resolve their bucket IP through client_ip()
# (the F2 fix), proven by making client_ip test-observable.
seen = []
real_client_ip = M.client_ip


def _spy(request):
    ip = real_client_ip(request)
    seen.append((request.url.path, ip))
    return ip


M.client_ip = _spy
try:
    for path, payload in ENDPOINTS:
        c.post(path, json=payload)
    hit_paths = {p for p, _ in seen}
    check("All 4 email-code endpoints bucket via client_ip()",
          all(path in hit_paths for path, _ in ENDPOINTS), hit_paths)
finally:
    M.client_ip = real_client_ip

# Wire check 2: per-client-IP buckets. Simulate the trusted-proxy resolution by
# pointing client_ip at the forwarded header (what hardening does when the peer
# is a configured proxy).
M.client_ip = lambda request: request.headers.get("x-test-client-ip", "direct")
try:
    ip_a = "10.9.8.7"
    blocked_at = None
    for i in range(12):
        r = c.post("/api/auth/forgot-email", json={"email": "nobody@example.com"},
                   headers={"x-test-client-ip": ip_a})
        if r.status_code == 429:
            blocked_at = i + 1
            break
    check("Same client IP: 11th email-auth call in an hour → 429",
          blocked_at == 11, blocked_at)
    r_other = c.post("/api/auth/forgot-email", json={"email": "nobody@example.com"},
                     headers={"x-test-client-ip": "10.9.8.8"})
    check("Different client IP: separate bucket, NOT 429 (F2 fixed)",
          r_other.status_code != 429, r_other.status_code)
finally:
    M.client_ip = real_client_ip

print()
print("=== RESULT: %d pass / %d fail ===" % (len(PASS), len(FAIL)))
if FAIL:
    raise SystemExit(1)
print("✅ F2 EMAIL RATE-LIMIT WIRING PASS")

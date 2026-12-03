"""Audit-log and session-register IPs honor TRUSTED_PROXY_CIDRS (client_ip), not bare client.host.

Before: control_auth.audit() and /api/me/{id}/sessions/register stored the reverse proxy's address for
every user behind Caddy. Run with ``python test_client_ip_audit_session.py``.
"""
from __future__ import annotations

import ipaddress
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "client-ip-audit-test-secret-not-for-production")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("client-ip-audit")

from fastapi.testclient import TestClient  # noqa: E402

import control_auth  # noqa: E402
import hardening  # noqa: E402
import identity_repo  # noqa: E402
import main  # noqa: E402

passed = failed = 0


def check(label, ok):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print("FAIL", label)


class Req:
    def __init__(self, host, xff=None):
        self.client = type("C", (), {"host": host})()
        self.headers = {"x-forwarded-for": xff} if xff else {}


def last_audit_ip():
    return control_auth._AUDIT[-1]["ip"]


proxy_nets = [ipaddress.ip_network("10.0.0.0/8")]
orig = hardening._TRUSTED_PROXY_NETWORKS

# audit(): trusted proxy peer -> real client from X-Forwarded-For
hardening._TRUSTED_PROXY_NETWORKS = proxy_nets
control_auth.audit("t1", request=Req("10.0.0.5", "203.0.113.7"))
check("audit uses forwarded client behind trusted proxy", last_audit_ip() == "203.0.113.7")
# spoofed leftmost entry ignored (rightmost non-proxy wins)
control_auth.audit("t2", request=Req("10.0.0.5", "198.51.100.1, 203.0.113.9"))
check("audit ignores spoofed left entry", last_audit_ip() == "203.0.113.9")
# untrusted peer cannot spoof
control_auth.audit("t3", request=Req("192.0.2.50", "203.0.113.7"))
check("audit ignores XFF from untrusted peer", last_audit_ip() == "192.0.2.50")
# no proxies configured: peer as before
hardening._TRUSTED_PROXY_NETWORKS = []
control_auth.audit("t4", request=Req("10.0.0.5", "203.0.113.7"))
check("audit without trusted proxies keeps peer", last_audit_ip() == "10.0.0.5")
control_auth.audit("t5", request=None)
check("audit without request is unknown", last_audit_ip() == "unknown")

# session register: capture ip passed to the repo
uid = "MVCIP00001"
main.DB_USERS.append({
    "tsap_id": uid, "full_name": "Test Member", "gender": "Groom", "phone": "9876500001", "age": 30,
    "status": "active", "approved": True, "is_approved": True, "created_at": "2026-01-01T00:00:00", "credits": 3,
})
main._USERS_ID_MAP.clear()
tok = hardening.sign_token(uid)
hdr = {"Authorization": f"Bearer {tok}", "X-TSAP-Token": tok}
seen = {}
real_reg = identity_repo.register_session


def spy(u, **kw):
    seen.update(kw)
    return real_reg(u, **kw)


identity_repo.register_session = spy
try:
    hardening._TRUSTED_PROXY_NETWORKS = proxy_nets
    c = TestClient(main.app, raise_server_exceptions=False, client=("10.0.0.5", 5555))
    r = c.post(f"/api/me/{uid}/sessions/register", json={"enable_cookie": False},
               headers={**hdr, "X-Forwarded-For": "203.0.113.7"})
    check("register route ok", r.status_code == 200)
    check("register stores forwarded client ip", seen.get("ip_addr") == "203.0.113.7")
    seen.clear()
    c2 = TestClient(main.app, raise_server_exceptions=False, client=("192.0.2.50", 5555))
    r = c2.post(f"/api/me/{uid}/sessions/register", json={"enable_cookie": False},
                headers={**hdr, "X-Forwarded-For": "203.0.113.7"})
    check("register ignores XFF from untrusted peer", seen.get("ip_addr") == "192.0.2.50")
finally:
    identity_repo.register_session = real_reg
    hardening._TRUSTED_PROXY_NETWORKS = orig

print(f"client-ip audit/session checks: {passed} passed, {failed} failed")
sys.exit(1 if failed else 0)

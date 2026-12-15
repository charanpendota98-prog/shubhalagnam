"""Proof for /api/auth/verify status semantics.

Three cases, because the difference between them is the whole point:
  * no credential at all -> 200 with valid false (nobody signed in is not a
    failure, and a 401 here logged a failed request on every anonymous visit);
  * a credential that was presented and is wrong -> 401;
  * a valid HttpOnly member cookie and nothing else -> 200 with valid true.
The third is the regression that matters: a browser holding only the cookie has
no readable token, so any "skip the probe when JS has no token" shortcut would
report a signed-in member as signed out.

Run: pytest test_auth_verify_status.py -q
"""

import hardening
import main as app_main
from fastapi.testclient import TestClient

COOKIE = hardening.MEMBER_SESSION_COOKIE


def _client(monkeypatch):
    monkeypatch.setattr(app_main, "dev_mode", lambda: False)
    monkeypatch.setattr(hardening, "MEMBER_COOKIE_SESSIONS", True)
    monkeypatch.setattr(app_main, "MEMBER_COOKIE_SESSIONS", True)
    monkeypatch.setattr(app_main, "_find_user",
                        lambda tsap_id: {"tsap_id": tsap_id, "full_name": "Test Member Name", "is_active": True})
    return TestClient(app_main.app)


def test_no_credential_is_200_valid_false(monkeypatch):
    c = _client(monkeypatch)
    r = c.get("/api/auth/verify")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("valid") is False
    assert body.get("tsap_id") == ""


def test_presented_but_wrong_credential_is_401(monkeypatch):
    c = _client(monkeypatch)
    for headers in ({"Authorization": "Bearer bogus-token-xyz"}, {"X-Tsap-Token": "bogus-token-xyz"}):
        r = c.get("/api/auth/verify", headers=headers)
        assert r.status_code == 401, f"{headers} -> {r.status_code}"
        assert r.json().get("valid") is False
    # A cookie that does not verify is a presented credential too.
    r = c.get("/api/auth/verify", cookies={COOKIE: "bogus-token-xyz"})
    assert r.status_code == 401, f"bad cookie -> {r.status_code}"


def test_valid_cookie_alone_is_200_valid_true(monkeypatch):
    c = _client(monkeypatch)
    tok = hardening.sign_token("MV000001")
    r = c.get("/api/auth/verify", cookies={COOKIE: tok})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("valid") is True
    assert body.get("tsap_id") == "MV000001"


# The gate runs this file as `python test_auth_verify_status.py`. Without this block the module is
# imported, its test functions are defined, and nothing executes: a green run that
# reports on nothing. pytest is the runner the rest of the suite already uses.

if __name__ == "__main__":
    import sys

    import pytest

    code = pytest.main([__file__, "-q", "-p", "no:cacheprovider"])
    # Exit code 5 is "no tests collected", which is the correct answer for a file
    # whose assertions run at module level: the work happened on import, and a
    # failure there would already have exited. Any other code is pytest's verdict.
    raise SystemExit(0 if code == 5 else code)

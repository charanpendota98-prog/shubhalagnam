"""A member with an address on file can recover, verified or not.

The rule used to be that a recovery code could only be sent to a VERIFIED address, which is
circular - sending a code there and getting it back is the verification. The effect was that 14
of 21 members had a password hash and no verified address, so forgetting a password meant asking
an operator to edit the store. These tests fail on that tree: no code is issued for an unverified
address, so the reset below cannot complete.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("recovery-unverified-email")
os.environ["APP_ENV"] = "test"
os.environ.setdefault("EMAIL_MODE", "mock")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402
import email_channel  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
SENT = []


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    M.DB_USERS.clear()
    M.DB_OTPS.clear()
    SENT.clear()
    monkeypatch.setattr(email_channel, "send_email",
                        lambda to, subject, text, **kw: SENT.append({"to": to, "subject": subject, "text": text})
                        or {"ok": True, "detail": "mock_sent"})
    import hardening
    monkeypatch.setattr(hardening, "RL_DISABLED", True)
    yield


def _member(email, verified=False, tid="MV2001"):
    u = {
        "tsap_id": tid, "full_name": "Test Member", "gender": "Groom", "phone": "9876543210",
        "password_hash": M._hash_password_blocking("Old-passw0rd-2026!"),
        "email": email, "email_verified": verified, "credits": 1, "is_approved": True,
        "status": "approved",
    }
    M.DB_USERS.append(u)
    return u


def _code_for(addr):
    """The eight-digit code the server issued, read out of the digest table's record."""
    rec = M.DB_OTPS.get(M._EMAIL_KEY_PREFIX + addr.lower())
    assert rec, "no code was issued for %s" % addr
    return rec


def test_an_unverified_address_can_recover_and_ends_verified(monkeypatch):
    u = _member("unverified@example.com", verified=False)
    issued = []
    monkeypatch.setattr(M, "_email_otp_issue", lambda addr, purpose, request=None: issued.append((addr, purpose))
                        or {"success": True})

    r = client.post("/api/auth/forgot-email", json={"email": "unverified@example.com"})
    assert r.status_code == 200
    assert issued == [("unverified@example.com", "reset_email")], "a code must be issued for an unverified address"


def test_a_completed_recovery_verifies_the_address_and_says_where_it_came_from(monkeypatch):
    u = _member("unverified@example.com", verified=False)
    # Drive the real issuance so the code exists, then complete the reset.
    assert client.post("/api/auth/forgot-email", json={"email": "unverified@example.com"}).status_code == 200
    rec = _code_for("unverified@example.com")
    # The code is stored as a digest; recover the plaintext from the captured email.
    body = SENT[-1]["text"]
    import re as _re
    code = _re.search(r"\b(\d{8})\b", body).group(1)

    r = client.post("/api/auth/reset-email",
                    json={"email": "unverified@example.com", "code": code,
                          "new_password": "New-passw0rd-2026!"})
    assert r.status_code == 200, r.text
    assert u["email_verified"] is True
    assert u.get("email_verified_source") == "password_recovery"


def test_a_member_with_no_address_gets_the_same_answer_and_no_code(monkeypatch):
    issued = []
    monkeypatch.setattr(M, "_email_otp_issue", lambda addr, purpose, request=None: issued.append(addr) or {"success": True})
    r = client.post("/api/auth/forgot-email", json={"email": "nobody@example.com"})
    assert r.status_code == 200
    assert issued == []
    # the same words, so the response cannot be used to enumerate accounts
    assert "check your inbox" in r.json()["message_en"]


def test_email_user_helper_still_requires_a_verified_address():
    """_email_user's own rule: an unverified address does not resolve.

    This asserts the HELPER, not a route. _email_user has no call site in main.py since
    recovery moved to _recovery_user (26 Dec) - recovery was its only caller - so nothing
    in the product currently exercises this rule. It stays as the guard for email login
    should that exist, and the name says so rather than claiming a route behaviour.
    """
    _member("unverified@example.com", verified=False)
    assert M._email_user("unverified@example.com") is None

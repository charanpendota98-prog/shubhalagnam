"""A block must not be visible to the member who was blocked.

Blocking is chosen to avoid contact, often after a family has already been
approached. If the interest endpoint says "blocked", the blocker is identified
to the person they blocked, at the moment that member is most invested. So a
blocked, hidden, banned, removed and never-existing profile all give the same
refusal, and a refused request costs no credit.

Each case gets its own target profile so no assertion depends on mutating a
record after the store has loaded.
"""
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    monkeypatch.setenv("TSAP_DB_FILE", str(tmp_path / "db.json"))
    monkeypatch.setenv("MANA_VIVAHA_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("APP_ENV", "test")
    import main
    return main, TestClient(main.app)


def _profile(tsap_id, gender, phone, **extra):
    rec = {"tsap_id": tsap_id, "full_name": "Member " + tsap_id, "gender": gender,
           "dob": "1993-01-01", "status": "approved", "is_approved": True, "is_active": True,
           "credits": 3, "email": tsap_id.lower() + "@example.test", "email_verified": True,
           "phone": phone}
    rec.update(extra)
    return rec


def _setup(main, client):
    # Warm the app first so the lazy store load happens BEFORE the fixtures are
    # installed; otherwise the first request reloads the store over them.
    try:
        client.get("/api/safety/sla")
    except Exception:
        pass
    main.DB_USERS.clear()
    main.DB_INTERESTS.clear()
    main.DB_BLOCKS.clear()
    sender = _profile("MV7201", "Groom", "9000000031")
    main.DB_USERS.extend([
        sender,
        _profile("MV7202", "Bride", "9000000032"),
        _profile("MV7203", "Bride", "9000000033", is_approved=False),      # hidden
        _profile("MV7204", "Bride", "9000000034", is_banned=True),         # banned
        _profile("MV7205", "Bride", "9000000035"),                         # blocks the sender
    ])
    main.DB_BLOCKS.append({"owner": "MV7205", "blocked": sender["tsap_id"],
                           "at": "2026-12-17T00:00:00"})
    # Write the fixtures to the store so a later lazy reload cannot replace them
    # with whatever an earlier test in the same process left behind.
    main._reindex_users()          # _find_user reads the index, not the list
    return sender


def _login(main, client, sender):
    """Sign the sender in the way the app does.

    The auth surface differs between branches: some builds hand the browser a
    bearer token, the session branch sets a member cookie. Logging in through the
    endpoint works on both, and it is what a member actually does.
    """
    sender["password_hash"] = main._hash_password("test-pass-1234")
    r = client.post("/api/auth/login-password",
                    json={"phone": sender["phone"], "password": "test-pass-1234"})
    assert r.status_code == 200, r.text[:200]
    token = ""
    try:
        token = str((r.json() or {}).get("auth_token") or "")
    except Exception:
        token = ""
    headers = {"Authorization": "Bearer " + token} if token else {}
    # Cookie-session builds also require the double-submit CSRF header on writes.
    csrf = ""
    try:
        csrf = str(client.cookies.get("mv_member_csrf") or "")
    except Exception:
        csrf = ""
    if csrf:
        headers["X-CSRF-Token"] = csrf
    return headers


def _send(main, client, sender, target):
    headers = _login(main, client, sender)
    return client.post("/api/interest/send",
                       json={"from_id": sender["tsap_id"], "to_id": target, "note": "Hello there"},
                       headers=headers)


@pytest.mark.parametrize("target,label", [
    ("MV7203", "hidden"),
    ("MV7204", "banned"),
    ("MV7205", "blocked"),
    ("MV7299", "never existed"),
])
def test_every_refusal_is_the_same_404(app_client, target, label):
    main, client = app_client
    sender = _setup(main, client)
    r = _send(main, client, sender, target)
    assert r.status_code == 404, (label, r.status_code, r.text[:120])
    assert r.json()["detail"].startswith("Active approved profile not found"), label
    body = str(r.json()).lower()
    for word in ("block", "banned", "moderation", "hidden"):
        assert word not in body, (label, word)


def test_refused_interest_costs_no_credit(app_client):
    main, client = app_client
    sender = _setup(main, client)
    before = sender["credits"]
    assert _send(main, client, sender, "MV7205").status_code == 404      # blocked
    assert _send(main, client, sender, "MV7204").status_code == 404      # banned
    assert _send(main, client, sender, "MV7203").status_code == 404      # hidden
    assert sender["credits"] == before, (before, sender["credits"])
    assert main.DB_INTERESTS == []


def test_an_ordinary_request_still_goes_through(app_client):
    main, client = app_client
    sender = _setup(main, client)
    r = _send(main, client, sender, "MV7202")
    assert r.status_code == 200, r.text[:200]
    assert sender["credits"] == 2

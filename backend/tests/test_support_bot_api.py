"""Support bot API: off by default, rate limits, honeypot, no transcript in email, admin gating, kill switch."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("support-bot-api")
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import email_channel  # noqa: E402
import support_bot_store as STORE  # noqa: E402
from routers import support_bot_router as R  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
SID = "s" * 24
from hardening import ADMIN_KEY  # noqa: E402
ADMIN = {"X-Admin-Key": ADMIN_KEY}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    STORE.reset_for_tests()
    if os.path.exists(STORE._path()):
        os.remove(STORE._path())
    R.reset_limits()
    monkeypatch.delenv(R.ENABLED_ENV, raising=False)
    yield


def on(monkeypatch):
    monkeypatch.setenv(R.ENABLED_ENV, "1")


def chat(msg="how do I register", sid=SID):
    return client.post("/api/support-bot/chat", json={"session_id": sid, "message": msg})


def test_off_by_default():
    assert client.get("/api/support-bot/config").json()["enabled"] is False
    assert chat().status_code == 404


def test_chat_returns_cards_without_scores(monkeypatch):
    on(monkeypatch)
    r = chat()
    assert r.status_code == 200
    j = r.json()
    assert j["type"] in ("card", "did_you_mean") and "scores" not in j


def test_session_and_length_validation(monkeypatch):
    on(monkeypatch)
    assert client.post("/api/support-bot/chat", json={"session_id": "x", "message": "hi"}).status_code == 400
    assert chat("a" * 2001).status_code == 400


def test_stored_text_is_redacted(monkeypatch):
    on(monkeypatch)
    chat("my number is 9876543210 how to register")
    assert all("9876543210" not in c["q"] for c in STORE.session_turns(SID))


def test_chat_rate_limit(monkeypatch):
    on(monkeypatch)
    codes = [chat().status_code for _ in range(R.CHAT_PER_MIN + 2)]
    assert 429 in codes


def test_escalate_needs_turn_and_limits(monkeypatch):
    on(monkeypatch)
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda to, s, t: sent.append((to, s, t)) or {"ok": True})
    body = {"session_id": SID, "topic": "payment", "note": "call 9876543210"}
    assert client.post("/api/support-bot/escalate", json=body).status_code == 400
    chat("my payment failed and money was cut")
    r = client.post("/api/support-bot/escalate", json=body)
    assert r.status_code == 200 and r.json()["notified"] is True
    to, subj, text = sent[0]
    assert to == "manavivaha@gmail.com" and r.json()["ticket_id"] in subj
    assert "payment failed" not in text and "9876543210" not in text and "/control" in text
    assert client.post("/api/support-bot/escalate", json=body).status_code == 200
    assert client.post("/api/support-bot/escalate", json=body).status_code == 429


def test_honeypot_creates_nothing(monkeypatch):
    on(monkeypatch)
    chat()
    r = client.post("/api/support-bot/escalate", json={"session_id": SID, "website": "spam.example"})
    assert r.json()["ticket_id"] == "SB-000000-0000"
    assert STORE.overview()["tickets"] == []


def test_email_failure_still_creates_ticket(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(email_channel, "send_email", lambda *a: {"ok": False})
    chat()
    r = client.post("/api/support-bot/escalate", json={"session_id": SID})
    assert r.status_code == 200 and r.json()["notified"] is False and r.json()["mailto"].startswith("mailto:manavivaha@gmail.com")


def test_feedback_and_delete(monkeypatch):
    on(monkeypatch)
    mid = chat().json()["message_id"]
    assert client.post("/api/support-bot/feedback", json={"session_id": SID, "message_id": mid, "value": "down", "wrong_answer": True}).json()["success"]
    assert client.post("/api/support-bot/feedback", json={"session_id": "o" * 24, "message_id": mid, "value": "down"}).json()["success"] is False
    assert client.post("/api/support-bot/delete", json={"session_id": SID}).json()["removed"] == 1


def test_purge_after_7_days(monkeypatch):
    on(monkeypatch)
    chat()
    st = STORE._load()
    st["chats"][0]["at"] = "2020-01-01T00:00:00Z"
    chat("what is the refund policy")
    assert len(STORE.session_turns(SID)) == 1


def test_admin_gated_and_kill_switch(monkeypatch):
    on(monkeypatch)
    assert client.get("/api/admin/support-bot/overview").status_code in (401, 403)
    assert client.post("/api/admin/support-bot/kill", json={"killed": True}).status_code in (401, 403)
    r = client.post("/api/admin/support-bot/kill", json={"killed": True}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["killed"] is True
    assert chat().status_code == 404
    ov = client.get("/api/admin/support-bot/overview", headers=ADMIN).json()
    assert ov["killed"] is True and len(ov["tickets"]) <= 50


def test_control_routes_need_owner_session():
    assert client.get("/api/control/support-bot/overview").status_code == 401
    assert client.post("/api/control/support-bot/kill", json={"killed": True}).status_code == 401
    # an admin API key alone is not an owner session cookie
    assert client.post("/api/control/support-bot/kill", json={"killed": True}, headers=ADMIN).status_code in (401, 403)


def test_unknown_questions_reach_the_unanswered_queue(monkeypatch):
    on(monkeypatch)
    chat("zxqv blorp")
    assert any(u["q"] == "zxqv blorp" for u in STORE.overview()["top_unanswered"])

"""A staff reply to a chat ticket: recorded always, delivered only when an address can receive it.

Before this change there was no reply endpoint at all - the only staff mutation was
set_ticket_status - so a staff member could read a ticket and change its status and could not
answer the person who asked. These tests fail on that tree: the first with a 404 for the route.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("support-bot-ticket-reply")
os.environ["APP_ENV"] = "test"
import control_auth  # noqa: E402
OWNER_USERNAME, OWNER_PASSWORD = "owner", "Owner@TicketReply2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import email_channel  # noqa: E402
import support_bot_store as STORE  # noqa: E402
from routers import support_bot_router as R  # noqa: E402
from hardening import ADMIN_KEY  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
SID = "r" * 24
ADMIN = {"X-Admin-Key": ADMIN_KEY}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    STORE.reset_for_tests()
    if os.path.exists(STORE._path()):
        os.remove(STORE._path())
    R.reset_limits()
    import hardening
    monkeypatch.setattr(hardening, "RL_DISABLED", True)
    monkeypatch.setenv(R.ENABLED_ENV, "1")
    yield


def _ticket(contact=""):
    """Create a real ticket through the public route, so the record is the one a member makes."""
    client.post("/api/support-bot/chat", json={"session_id": SID, "message": "how do I register"})
    r = client.post("/api/support-bot/escalate",
                    json={"session_id": SID, "topic": "register", "note": "I cannot finish my registration",
                          "contact": contact})
    assert r.status_code == 200, r.text
    return r.json()["ticket_id"]


def _reply(ticket_id, text="We fixed your registration. Please try again."):
    return client.post("/api/admin/support-bot/ticket/%s/reply" % ticket_id,
                       json={"reply": text}, headers=ADMIN)


def test_a_reply_to_a_ticket_with_an_email_is_sent_and_recorded(monkeypatch):
    sent = []

    def fake_send(to, subject, body, **kw):
        sent.append({"to": to, "subject": subject, "body": body})
        return {"ok": True, "detail": "accepted"}

    monkeypatch.setattr(email_channel, "send_email", fake_send)
    ticket_id = _ticket(contact="member@example.com")

    r = _reply(ticket_id)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["delivered"] is True
    assert body["to"] == "member@example.com"

    # The member-visible body carries the staff words, and it went to the address they gave.
    assert len(sent) == 1
    assert sent[0]["to"] == "member@example.com"
    assert "We fixed your registration" in sent[0]["body"]
    assert ticket_id in sent[0]["subject"]

    rec = STORE.get_ticket(ticket_id)
    assert rec["replies"][-1]["text"].startswith("We fixed your registration")
    assert rec["reply_accepted"] is True
    assert rec["reply_to"] == "member@example.com"


def test_a_reply_to_a_ticket_with_no_address_is_recorded_and_flagged_not_delivered(monkeypatch):
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: sent.append(a) or {"ok": True})

    ticket_id = _ticket(contact="")          # a visitor who left nothing
    r = _reply(ticket_id)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["delivered"] is False
    assert body["reason"] == "no_reachable_address"
    assert sent == [], "nothing may be sent when there is no address"

    rec = STORE.get_ticket(ticket_id)
    assert rec["replies"][-1]["text"], "the staff words are kept even when nothing can be sent"
    assert rec["reply_accepted"] is False
    assert rec["reply_detail"] == "no_reachable_address"


def test_a_phone_only_contact_is_not_treated_as_delivered(monkeypatch):
    """Nothing in this product sends SMS, so a phone number is not a route. It must not be
    recorded as sent - that would be the same false promise in a new place."""
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: sent.append(a) or {"ok": True})
    ticket_id = _ticket(contact="+919876543210")
    r = _reply(ticket_id)
    assert r.status_code == 200, r.text
    assert r.json()["delivered"] is False
    assert sent == []
    assert STORE.get_ticket(ticket_id)["reply_detail"] == "no_reachable_address"


def test_the_reply_route_needs_admin():
    ticket_id = _ticket(contact="member@example.com")
    r = client.post("/api/admin/support-bot/ticket/%s/reply" % ticket_id, json={"reply": "hello there"})
    assert r.status_code in (401, 403)
    assert STORE.get_ticket(ticket_id)["replies"] if "replies" in STORE.get_ticket(ticket_id) else True

"""A member reads the answer to their own help-chat ticket, in their account.

Why this exists: a chat ticket's reply goes out by email only. _member_reply_address takes a
visitor-typed email, else the member's registered email, else nothing, and nothing in this product
sends SMS. Registration email is optional (main.py register: email Form("")), so the member base
here is phone-first and a ticket with no email had no way to reach the person who raised it: the
answer was recorded on the ticket and only staff could read it.

These tests fail on the tree before this change: /api/support-bot/my-tickets does not exist, so
every read below is a 404.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("support-bot-my-tickets")
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import email_channel  # noqa: E402
import support_bot_store as STORE  # noqa: E402
import hardening  # noqa: E402
from hardening import ADMIN_KEY  # noqa: E402
from routers import support_bot_router as R  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
SID = "m" * 24
ADMIN = {"X-Admin-Key": ADMIN_KEY}
MEMBER = "MV9101"
OTHER = "MV9102"


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    STORE.reset_for_tests()
    if os.path.exists(STORE._path()):
        os.remove(STORE._path())
    R.reset_limits()
    monkeypatch.setattr(hardening, "RL_DISABLED", True)
    monkeypatch.setenv(R.ENABLED_ENV, "1")
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": True, "detail": "accepted"})
    yield


def _headers(tsap_id, scope="user"):
    return {"Authorization": "Bearer " + hardening.sign_token(tsap_id, scope=scope)}


def _ticket(tsap_id="", contact="", note="I cannot finish my registration"):
    client.post("/api/support-bot/chat", json={"session_id": SID, "message": "how do I register"})
    r = client.post("/api/support-bot/escalate",
                    json={"session_id": SID, "topic": "register", "note": note, "contact": contact},
                    headers=_headers(tsap_id) if tsap_id else {})
    assert r.status_code == 200, r.text
    return r.json()["ticket_id"]


def _reply(ticket_id, text="We fixed it. Please try again."):
    r = client.post("/api/admin/support-bot/ticket/%s/reply" % ticket_id, json={"reply": text}, headers=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()


def _mine(tsap_id=MEMBER, scope="user"):
    return client.get("/api/support-bot/my-tickets", headers=_headers(tsap_id, scope))


def _overview_row(ticket_id):
    r = client.get("/api/admin/support-bot/overview", headers=ADMIN)
    assert r.status_code == 200, r.text
    return next(t for t in r.json()["tickets"] if t["id"] == ticket_id)


# ------------------------------------------------------------------ the member reads the answer

def test_a_member_with_no_email_reads_the_answer_in_their_account():
    """The case this page exists for: signed in, no email anywhere, so the reply could not leave
    the building. Before this change the answer existed and the member could not see it."""
    tid = _ticket(MEMBER)
    sent = _reply(tid)
    assert sent["delivered"] is False and sent["reason"] == "no_reachable_address"

    r = _mine()
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["count"] == 1
    row = body["tickets"][0]
    assert row["id"] == tid
    assert row["status"] == "in_progress"
    assert [x["text"] for x in row["replies"]] == ["We fixed it. Please try again."]
    assert row["replies"][0]["at"], "the member sees when the answer was given"


def test_another_member_never_sees_it():
    tid = _ticket(MEMBER)
    _reply(tid)
    r = _mine(OTHER)
    assert r.status_code == 200, r.text
    assert r.json()["count"] == 0


def test_no_token_is_refused():
    r = client.get("/api/support-bot/my-tickets")
    assert r.status_code in (401, 403)
    assert "no-store" in r.headers.get("cache-control", "")


def test_a_family_token_is_refused():
    """A collaborator's credential carries the family scope in tsap_id. It is not a member's own
    key, so it is refused rather than filtered: filtering would be one typo away from a family
    member reading the account owner's support history."""
    r = _mine("family:MV9101:abc123", scope="family")
    assert r.status_code in (401, 403)


def test_the_payload_is_the_members_field_set_and_nothing_else():
    tid = _ticket(MEMBER, contact="member@example.com")
    _reply(tid)
    row = _mine().json()["tickets"][0]
    # The FIELD SET, not the absence of two names: an edit that adds a third operator-side field
    # (contact, sid, turns, reachable, reply_to, reply_detail, email_to) fails here too.
    assert set(row) == {"id", "at", "topic", "status", "note", "replies"}
    assert set(row["replies"][0]) == {"at", "text"}


def test_the_answer_stays_readable_when_the_bot_is_switched_off(monkeypatch):
    """A raised ticket is a support record, not a feature of the bot. Switching the bot off must
    not take away the answer a member is looking for."""
    tid = _ticket(MEMBER)
    _reply(tid)
    monkeypatch.setenv(R.ENABLED_ENV, "0")
    assert client.post("/api/support-bot/chat", json={"session_id": SID, "message": "hi"}).status_code == 404
    r = _mine()
    assert r.status_code == 200, r.text
    assert [t["id"] for t in r.json()["tickets"]] == [tid]


# ------------------------------------------------------------------ the staff screen tells the truth

def test_the_panel_warning_and_the_send_use_the_same_predicate():
    """A signed-in member with a phone and no email, who typed nothing, is the ordinary ticket
    here. The warning used to be derived from `reachable` (phone OR email) while the send is email
    only, so this ticket carried no warning at all."""
    before = list(main.DB_USERS)
    try:
        main.DB_USERS.append({"tsap_id": "MV9201", "full_name": "Phone Only", "gender": "Groom",
                              "dob": "1993-01-01", "status": "approved", "is_approved": True,
                              "is_active": True, "credits": 3, "phone": "9000000091"})
        main.DB_USERS.append({"tsap_id": "MV9202", "full_name": "Has Email", "gender": "Bride",
                              "dob": "1994-01-01", "status": "approved", "is_approved": True,
                              "is_active": True, "credits": 3, "phone": "9000000092",
                              "email": "has@example.com"})
        main._reindex_users()

        phone_only = _ticket("MV9201")
        has_email = _ticket("MV9202")
        row_p = _overview_row(phone_only)
        row_e = _overview_row(has_email)

        assert row_p["reply_email"] == "", "a phone is not an address a reply can be sent to"
        assert row_p["reply_email"] == R._member_reply_address(row_p, main._find_user)
        assert row_e["reply_email"] == "has@example.com"
        assert row_e["reply_email"] == R._member_reply_address(row_e, main._find_user)
    finally:
        main.DB_USERS[:] = before
        main._reindex_users()


def test_the_overview_carries_the_reply_and_its_outcome():
    """A queue whose history disappears on refresh is a queue staff stop trusting."""
    tid = _ticket(MEMBER)
    _reply(tid)
    row = _overview_row(tid)
    assert row["replies"][-1]["text"].startswith("We fixed it")
    assert row["reply_accepted"] is False
    assert row["reply_detail"] == "no_reachable_address"
    assert row["reply_at"], "when the reply was attempted is part of the record"


def test_a_call_to_a_phone_only_ticket_is_recorded_and_visible():
    """The one route that exists for a phone-only ticket is a person ringing it. A ticket someone
    rang must not be indistinguishable from one nobody touched."""
    tid = _ticket(MEMBER, contact="+919876543210")
    r = client.post("/api/admin/support-bot/ticket/%s/called" % tid, json={"by": "owner"}, headers=ADMIN)
    assert r.status_code == 200, r.text
    row = _overview_row(tid)
    assert row["called_at"]
    assert row["called_by"] == "owner"

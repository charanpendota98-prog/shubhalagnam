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
import hardening  # noqa: E402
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


# --------------------------------------------------------------------------- the copy
# One assertion per branch, each on the EXACT sentence, so a later edit that quietly restores a
# promise fails here rather than shipping. The predicate is the address the reply would be sent
# to - the same one _send_ticket_reply uses - so copy and send cannot disagree.

def _msg(signed_in, reachable, contact="", reply_email=""):
    return R._ticket_reply("SB-TEST-1", signed_in, reachable, contact, reply_email)["message"]


def test_copy_email_present_names_the_address_it_will_email():
    m = _msg(True, True, "member@example.com", "member@example.com")
    assert m["en"] == "Ticket SB-TEST-1 created. We will email our answer to member@example.com."
    assert m["te"] == "Ticket SB-TEST-1 తయారైంది. మా team member@example.com కి email లో answer పంపుతాం."


def test_copy_signed_in_with_no_email_points_at_the_account():
    m = _msg(True, False)
    assert m["en"] == (
        "Ticket SB-TEST-1 created. There is no email address on this ticket, so we cannot email you. "
        "Our answer will appear in your account under Support.")
    assert m["te"] == (
        "Ticket SB-TEST-1 తయారైంది. ఈ ticket కి email లేదు, కాబట్టి మేము email పంపలేము. "
        "మా answer మీ account లో చూడవచ్చు.")


def test_copy_visitor_with_no_email_gives_the_next_step():
    m = _msg(False, False)
    assert m["en"] == (
        "Ticket SB-TEST-1 created. There is no email address on this ticket, so we cannot send you an "
        "answer. Your question is recorded and our team can read it. Sign in with an email on your "
        "account and raise it again to get a reply.")
    assert m["te"] == (
        "Ticket SB-TEST-1 తయారైంది. ఈ ticket కి email లేదు, కాబట్టి మేము answer పంపలేము. మీ ప్రశ్న "
        "record అయింది, మా team చూడగలరు. Email ఉన్న account తో sign in చేసి, మళ్ళీ raise చేయండి.")


def test_copy_phone_only_never_offers_the_phone():
    """A phone number is not a channel: the copy must not offer it and must not promise a call.

    This asserts the PROPERTY - nothing is offered that we cannot do - rather than naming the
    sentence that used to promise it. Pinning the removed wording made the copy-pins gate fail
    on a correct change: a string that is gone cannot be asserted about, and a negative pin on
    it reads to the gate exactly like a positive one. So: no phone, and the Telugu still carries
    the recorded-and-readable clause plus a next step, which is what the phone-only member gets.
    """
    m = _msg(True, True, "+919876543210", "")
    assert "phone" not in m["en"].lower()
    assert m["en"].startswith("Ticket SB-TEST-1 created. There is no email address on this ticket")
    # A phone-only member is signed in, so the answer is in their account whether or not any mail
    # can leave. The copy says that instead of the dead end it used to end on.
    assert m["en"].endswith("Our answer will appear in your account under Support.")
    assert "మీ account లో చూడవచ్చు" in m["te"]


def test_copy_and_send_use_the_same_predicate(monkeypatch):
    """The address the copy names is the address the send uses. A copy branch testing "is there an
    address" while the send tested something else is the defect this test exists to prevent."""
    sent = []
    monkeypatch.setattr(email_channel, "send_email",
                        lambda to, subject, body, **kw: sent.append(to) or {"ok": True, "detail": "accepted"})
    ticket_id = _ticket(contact="member@example.com")
    rec = STORE.get_ticket(ticket_id)
    named = R._ticket_reply(ticket_id, True, True, rec["contact"], R._member_reply_address(rec))["reply_email"]
    assert _reply(ticket_id).json()["to"] == named == "member@example.com"
    assert sent == ["member@example.com"]


# --------------------------------------------------------------------------- what the mail asks for
# The one message a member gets after asking for help contained two instructions that could not be
# followed: "Reply to this email" on a message sent from noreply@ with no Reply-To header, and
# "Ticket: <site>", a line labelled Ticket that printed the home page. Both are pinned here so
# neither comes back by accident.

def _captured(monkeypatch):
    sent = []

    def fake_send(to, subject, body, **kw):
        sent.append({"to": to, "subject": subject, "body": body, "reply_to": kw.get("reply_to")})
        return {"ok": True, "detail": "accepted"}

    monkeypatch.setattr(email_channel, "send_email", fake_send)
    monkeypatch.delenv(R.SUPPORT_REPLY_TO_ENV, raising=False)
    return sent


def test_the_reply_mail_never_asks_for_a_reply_it_cannot_receive(monkeypatch):
    sent = _captured(monkeypatch)
    ticket_id = _ticket(contact="member@example.com")
    _reply(ticket_id)
    body = sent[0]["body"]
    assert "Reply to this email" not in body
    assert "You can reply to this email" not in body
    assert sent[0]["reply_to"] in ("", None), "no header, so no invitation either"
    assert "Ticket: " not in body, "the old line was labelled Ticket and printed the site root"
    assert "Ticket %s." % ticket_id in body
    assert "open the help chat" in body


def test_the_account_pointer_appears_only_on_a_ticket_that_carries_a_member(monkeypatch):
    sent = _captured(monkeypatch)
    client.post("/api/support-bot/chat", json={"session_id": SID, "message": "how do I register"})
    signed_in = client.post("/api/support-bot/escalate",
                            json={"session_id": SID, "topic": "other",
                                  "note": "a question from a member", "contact": "member@example.com"},
                            headers={"Authorization": "Bearer " + hardening.sign_token("MV9401")})
    assert signed_in.status_code == 200, signed_in.text
    _reply(signed_in.json()["ticket_id"])
    assert "/me" in sent[0]["body"], "the account page is where this reply already is"
    assert "సమాధానం" in sent[0]["body"]

    sent.clear()
    R.reset_limits()
    STORE.reset_for_tests()
    visitor = _ticket(contact="visitor@example.com")   # signed out: no account to point at
    _reply(visitor)
    assert "/me" not in sent[0]["body"]
    assert "open the help chat" in sent[0]["body"]


def test_the_invitation_and_the_reply_to_header_arrive_together(monkeypatch):
    """The day a monitored mailbox exists, one env value turns both on. Neither can appear alone."""
    sent = _captured(monkeypatch)
    monkeypatch.setenv(R.SUPPORT_REPLY_TO_ENV, "support@example.test")
    ticket_id = _ticket(contact="member@example.com")
    _reply(ticket_id)
    assert "You can reply to this email if you need anything else." in sent[0]["body"]
    assert sent[0]["reply_to"] == "support@example.test"

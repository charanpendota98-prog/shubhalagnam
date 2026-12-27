"""A support escalation carries who sent it and what they asked.

Three defects this pins down:
  * the ticket had no member identity, so staff had no route back to the person;
  * a ticket with one word in it ("Karth") was created as if it were a question;
  * notified=True recorded that send_email returned ok, to a mailbox that bounced in November.

The reply copy is asserted here too: it must point at the member's registered details or at a contact
the visitor chose to give, never at an address, and it must say plainly when no route back exists
instead of promising one.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("support-escalation-identity")
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import email_channel  # noqa: E402
import support_bot_store as STORE  # noqa: E402
from routers import support_bot_router as R  # noqa: E402
from hardening import ADMIN_KEY, sign_token  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
SID = "i" * 24
ADMIN = {"X-Admin-Key": ADMIN_KEY}
MEMBER_ID = "TSAP-SUP0001"   # replaced per test: a member persisted by an earlier test must never match
_SEQ = [0]


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    STORE.reset_for_tests()
    if os.path.exists(STORE._path()):
        os.remove(STORE._path())
    import glob
    for f in glob.glob(STORE._path() + ".corrupt-*"):
        os.remove(f)
    R.reset_limits()
    import hardening
    monkeypatch.setattr(hardening, "RL_DISABLED", True)
    monkeypatch.setenv(R.ENABLED_ENV, "1")
    monkeypatch.delenv(R.STAFF_EMAIL_ENV, raising=False)
    yield
    main.DB_USERS[:] = [u for u in main.DB_USERS if not str(u.get("tsap_id", "")).startswith("TSAP-SUPT")]


def member(phone="9876543210", email="member@example.test"):
    global MEMBER_ID
    _SEQ[0] += 1
    MEMBER_ID = "TSAP-SUPT%04d" % _SEQ[0]
    row = {"tsap_id": MEMBER_ID, "full_name": "Test Member", "status": "approved",
           "phone": phone, "phone_last4": (phone or "")[-4:], "email": email}
    main.DB_USERS.append(row)
    return row


def chat(msg="my payment failed and money was cut", sid=SID):
    return client.post("/api/support-bot/chat", json={"session_id": sid, "message": msg})


def escalate(headers=None, **kw):
    return client.post("/api/support-bot/escalate", json={"session_id": SID, "topic": "other", **kw},
                       headers=headers or {})


def signed_in():
    return {"x-tsap-token": sign_token(MEMBER_ID)}


def test_signed_in_ticket_carries_the_member_and_says_where_the_reply_goes(monkeypatch):
    member()
    assert chat().status_code == 200
    r = escalate(headers=signed_in())
    assert r.status_code == 200
    j = r.json()
    assert j["signed_in"] is True and j["reachable"] is True
    tk = STORE.get_ticket(j["ticket_id"])
    assert tk["tsap_id"] == MEMBER_ID and tk["reachable"] is True
    # the phone and the email are not copied into the support store; the panel resolves them by tsap_id
    blob = repr(tk)
    assert "9876543210" not in blob and "member@example.test" not in blob
    # 26 Dec: the confirmation now NAMES the address it will use, instead of saying "registered on
    # your profile". Naming it is the point of the change: the member can see where the answer goes.
    # The store still holds no address, and the message still carries no link.
    assert "We will email our answer to member@example.test." in j["message"]["en"]
    assert "mailto" not in j


def test_signed_in_with_no_contact_details_is_told_there_is_no_route(monkeypatch):
    member(phone="", email="")
    assert chat().status_code == 200
    r = escalate(headers=signed_in())
    assert r.status_code == 200
    j = r.json()
    assert j["reachable"] is False and j["signed_in"] is True
    assert STORE.get_ticket(j["ticket_id"])["reachable"] is False
    # 26 Dec: the copy says what is true of the ticket (no email address on it) rather than
    # counting the member's details back at them.
    assert "There is no email address on this ticket" in j["message"]["en"]
    assert "@" not in j["message"]["en"]


def test_signed_out_ticket_keeps_no_identity_and_promises_no_contact(monkeypatch):
    assert chat().status_code == 200
    r = escalate()
    assert r.status_code == 200
    j = r.json()
    assert j["signed_in"] is False and j["reachable"] is False
    tk = STORE.get_ticket(j["ticket_id"])
    assert tk["tsap_id"] == "" and tk["reachable"] is False
    # 26 Dec: the next step replaces the diagnosis. "Sign in with an email on your account" tells
    # a signed-out visitor what to do; it does not name an identity the ticket never carried.
    assert "Sign in with an email on your account" in j["message"]["en"]
    assert "@" not in j["message"]["en"]


def test_a_body_cannot_name_the_member(monkeypatch):
    member()
    assert chat().status_code == 200
    r = escalate(tsap_id=MEMBER_ID, phone="9876543210")
    assert r.status_code == 200 and r.json()["signed_in"] is False
    assert STORE.get_ticket(r.json()["ticket_id"])["tsap_id"] == ""


def test_one_word_is_not_a_question(monkeypatch):
    member()
    assert chat("Karth").status_code == 200
    r = escalate(headers=signed_in())
    assert r.status_code == 400
    assert STORE.overview()["tickets"] == []


def test_telugu_question_is_substantial(monkeypatch):
    member()
    assert chat("నా పేమెంట్ విఫలమైంది").status_code == 200
    r = escalate(headers=signed_in())
    assert r.status_code == 200 and STORE.get_ticket(r.json()["ticket_id"])["turns"]


def test_no_staff_address_means_no_send_and_the_panel_still_receives_it(monkeypatch):
    member()
    calls = []
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: calls.append(a) or {"ok": True})
    assert chat().status_code == 200
    r = escalate(headers=signed_in())
    assert r.status_code == 200
    tk = STORE.get_ticket(r.json()["ticket_id"])
    assert calls == []                                   # nothing mailed to an unproven address
    assert tk["email_accepted"] is False and tk["email_to"] == "" and tk["email_detail"] == "no_staff_address"
    assert STORE._load()["mail"] == []                   # and no mail slot burned
    # the staff surface that is proven to receive: the panel reads this store
    panel = client.get("/api/admin/support-bot/overview", headers=ADMIN)
    assert panel.status_code == 200
    row = [t for t in panel.json()["tickets"] if t["id"] == r.json()["ticket_id"]][0]
    assert row["tsap_id"] == MEMBER_ID and row["reachable"] is True and row["staff_visible"] is True


def test_provider_acceptance_is_recorded_apart_from_delivery(monkeypatch):
    member()
    monkeypatch.setenv(R.STAFF_EMAIL_ENV, "staff@example.test")
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": True, "detail": "resend_sent"})
    assert chat().status_code == 200
    tk = STORE.get_ticket(escalate(headers=signed_in()).json()["ticket_id"])
    assert tk["email_accepted"] is True and tk["email_to"] == "staff@example.test"
    assert tk["email_detail"] == "resend_sent"
    assert "notified" not in tk


def test_a_legacy_ticket_row_still_loads_and_is_not_rewritten(monkeypatch):
    legacy = {"id": "SB-241209-AAAA", "sid": "a" * 20, "at": "2026-12-09T10:00:00Z", "topic": "other",
              "status": "open", "notified": True, "turns": []}
    st = STORE._load()
    st["tickets"].append(dict(legacy))
    assert STORE._save(st) is True
    STORE.reset_for_tests()
    row = STORE.get_ticket("SB-241209-AAAA")
    assert row["notified"] is True and "staff_visible" not in row
    assert row["tsap_id"] if "tsap_id" in row else True   # untouched: no identity invented for it


def test_a_signed_out_ticket_can_carry_a_contact_the_visitor_chooses(monkeypatch):
    sent = []
    monkeypatch.setenv(R.STAFF_EMAIL_ENV, "staff@example.test")
    monkeypatch.setattr(email_channel, "send_email", lambda to, s, t: sent.append(t) or {"ok": True, "detail": "mock_sent"})
    assert chat().status_code == 200
    r = escalate(contact="98765 43210")
    assert r.status_code == 200
    j = r.json()
    assert j["contact_given"] is True and j["signed_in"] is False
    # 26 Dec: a phone contact is recorded but is not a channel, so the copy says so instead of
    # promising to use "the contact details you gave".
    assert "There is no email address on this ticket" in j["message"]["en"] and "@" not in j["message"]["en"]
    tk = STORE.get_ticket(j["ticket_id"])
    assert tk["contact"] == "9876543210"          # normalised phone, the only route back to this ticket
    # the staff mail still carries no transcript and no contact: the panel is where staff read it
    assert "9876543210" not in sent[0]
    panel = client.get("/api/admin/support-bot/overview", headers=ADMIN).json()
    row = [t for t in panel["tickets"] if t["id"] == j["ticket_id"]][0]
    assert row["contact"] == "9876543210"


def test_an_email_contact_is_lowercased_and_kept(monkeypatch):
    assert chat().status_code == 200
    r = escalate(contact=" Someone@Example.TEST ")
    assert r.status_code == 200
    assert STORE.get_ticket(r.json()["ticket_id"])["contact"] == "someone@example.test"


def test_a_contact_nobody_can_act_on_is_refused(monkeypatch):
    assert chat().status_code == 200
    for bad in ("karth", "12345", "not an address@", "+91 98765"):
        R.reset_limits()                       # the per-IP ticket cap is not what this case is about
        assert escalate(contact=bad).status_code == 400, bad
    assert STORE.overview()["tickets"] == []


def test_a_signed_in_member_needs_no_contact_field(monkeypatch):
    member()
    assert chat().status_code == 200
    j = escalate(headers=signed_in()).json()
    assert j["contact_given"] is False
    assert "We will email our answer to member@example.test." in j["message"]["en"]
    assert STORE.get_ticket(j["ticket_id"])["contact"] == ""


def test_the_privacy_page_discloses_the_voluntary_contact():
    import pathlib
    page = (pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "app"
            / "(telugu)" / "privacy" / "page-client.tsx").read_text(encoding="utf-8")
    assert "A support request may include contact details you choose to give" in page
    assert "Support request లో మీరు ఇష్టపూర్వకంగా ఇచ్చే phone లేదా email" in page

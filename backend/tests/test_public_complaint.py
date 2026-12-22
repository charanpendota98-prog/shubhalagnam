"""A person who cannot log in can still raise a complaint.

The site publishes a 24-hour acknowledgement and a 7-day resolution on six pages,
and every support surface it had needed a session: the member ticket route answers
401 without one, /help is a link index, and /contact printed a mailbox that hard
bounced on 20 December 2026. This suite is the gate on the route that closes that
gap, and on the parts that make it worth having rather than decorative:

  * a signed-out caller gets a reference, and the ticket lands in the queue staff
    already work, stamped with the clocks the site publishes;
  * no member record is read, and no public complaint can appear in a member's own
    list or be answered with member data;
  * the abuse controls actually fire: honeypot, typo refusal, minimum substance,
    duplicate suppression, the per-IP rule and the global ceiling;
  * no public complaint content is emailed; staff can log a call or close as reviewed.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("public-complaint")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforced")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import ecosystem3 as E  # noqa: E402
import email_channel  # noqa: E402
import hardening  # noqa: E402
import main  # noqa: E402
from routers import ecosystem_router as ECOROUTER  # noqa: E402

ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


@pytest.fixture(autouse=True)
def clean_state():
    ECOROUTER.reset_complaint_ceiling()
    # The per-IP rule is keyed on the caller's address, and every request in this
    # suite comes from the same test client: without clearing the bucket between
    # tests, the sixth request of the suite would be refused by the rule that one
    # test is here to prove.
    hardening._RL_BUCKETS.clear()
    state = E._ensure_loaded()
    state["support_tickets"] = []
    E.save_state()
    yield
    hardening._RL_BUCKETS.clear()
    state = E._ensure_loaded()
    state["support_tickets"] = []
    E.save_state()


@pytest.fixture
def client():
    return TestClient(main.app, raise_server_exceptions=False)


def _complaint(**over):
    body = {
        "category": "account_access",
        "subject": "Cannot log in to my account",
        "message": "My account says it is blocked and I cannot sign in to ask why.",
        "contact": "person@example.com",
        "profile_reference": "",
    }
    body.update(over)
    return body


def test_a_signed_out_person_raises_a_complaint_and_gets_a_reference(client):
    r = client.post("/api/complaints", json=_complaint())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True
    assert body["reference"].startswith("CMP-")
    assert body["duplicate"] is False
    assert body["contact_reachable"] is True
    assert body["reference"] in body["message"]["en"]
    assert "within" not in body["message"]["en"]
    assert any("\u0c00" <= ch <= "\u0c7f" for ch in body["message"]["te"])

    tickets = [t for t in E.list_admin_tickets("all") if t.get("ticket_id") == body["reference"]]
    assert len(tickets) == 1
    ticket = tickets[0]
    assert ticket["source"] == "public"
    assert ticket["tsap_id"] == ""
    assert ticket["contact"] == "person@example.com"
    assert ticket["contact_kind"] == "email"
    assert ticket["messages"][0]["text"] == _complaint()["message"]
    # The published clocks are stamped on the record, not left for staff to hold in
    # their heads: 24 hours to acknowledge, 7 days to resolve.
    created = datetime.fromisoformat(ticket["created_at"])
    assert datetime.fromisoformat(ticket["ack_due_at"]) == created + timedelta(hours=24)
    assert datetime.fromisoformat(ticket["resolve_due_at"]) == created + timedelta(days=7)


def test_the_complaint_reaches_the_admin_queue_with_its_clock(client):
    made = client.post("/api/complaints", json=_complaint()).json()
    r = client.get("/api/admin/support/tickets?status=open", headers=ADMIN)
    assert r.status_code == 200, r.text
    rows = [t for t in r.json()["tickets"] if t.get("ticket_id") == made["reference"]]
    assert len(rows) == 1
    row = rows[0]
    assert row["source"] == "public"
    assert row["status"] == "open"
    assert row["ack_due_at"] and row["created_at"]
    assert row["messages"][0]["sender"] == "public"


def test_a_public_complaint_never_appears_in_a_members_own_list(client):
    made = client.post("/api/complaints", json=_complaint()).json()
    for member_id in ("", "ANYONE", "PH2M01"):
        assert E.list_member_tickets(member_id) == []
    # And the member read route cannot be used to fetch it: it is owner-gated and
    # the public ticket has no owner to be.
    r = client.get(f"/api/support/tickets/{made['reference']}")
    assert r.status_code in (401, 403, 404)


def test_a_filled_honeypot_issues_no_receipt_and_stores_nothing(client):
    r = client.post("/api/complaints", json=_complaint(website="https://spam.example"))
    assert r.status_code == 400, r.text
    assert "reference" not in r.json()
    assert E.list_admin_tickets("all") == []


def test_a_contact_that_is_a_typo_is_refused_rather_than_stored(client):
    r = client.post("/api/complaints", json=_complaint(contact="call me on my number"))
    assert r.status_code == 400, r.text
    detail = r.json()["detail"]
    assert detail["en"] and any("\u0c00" <= ch <= "\u0c7f" for ch in detail["te"])
    assert E.list_admin_tickets("all") == []


def test_a_stray_tap_is_not_a_ticket(client):
    r = client.post("/api/complaints", json=_complaint(subject="hi", message="help"))
    assert r.status_code == 400, r.text
    assert E.list_admin_tickets("all") == []


def test_no_contact_is_allowed_and_the_reply_says_there_is_no_way_back(client):
    r = client.post("/api/complaints", json=_complaint(contact=""))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["contact_reachable"] is False
    assert "no way to reply" in body["message"]["en"]
    ticket = next(t for t in E.list_admin_tickets("all") if t["ticket_id"] == body["reference"])
    assert ticket["reachable"] is False
    assert ticket["complaint_copy"]["status"] == "returned_in_receipt"


def test_the_same_complaint_twice_is_one_ticket(client):
    first = client.post("/api/complaints", json=_complaint()).json()
    second = client.post("/api/complaints", json=_complaint()).json()
    assert second["duplicate"] is True
    assert second["reference"] == first["reference"]
    assert len(E.list_admin_tickets("all")) == 1


def test_public_copy_is_only_in_receipt_and_staff_note_sends_no_mail(client, monkeypatch):
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *args: sent.append(args))
    made = client.post("/api/complaints", json=_complaint()).json()
    assert made["copy"] == {"subject": _complaint()["subject"], "message": _complaint()["message"]}
    row = client.post(f"/api/admin/support/tickets/{made['reference']}/reply",
                      json={"reply": "A private staff note.", "status": "closed"}, headers=ADMIN).json()["ticket"]
    assert row["status"] == "open" and row["reply_delivery"]["status"] == "not_sent"
    assert sent == []


def test_phone_staff_call_and_review_closure_are_distinct(client, monkeypatch):
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *args: sent.append(args))
    made = client.post("/api/complaints", json=_complaint(contact="+91 98765 43210")).json()
    url = f"/api/admin/support/tickets/{made['reference']}/reply"
    payload = {"reply": "Called, no answer.", "public_action": "record_call"}
    assert client.post(url, json=payload).status_code in (401, 403)
    logged = client.post(url, json=payload, headers=ADMIN).json()["ticket"]
    assert logged["status"] == "open" and logged["reply_delivery"]["status"] == "call_recorded"
    closed = client.post(url, json={"reply": "Reviewed; no further action.", "public_action": "close_reviewed"}, headers=ADMIN).json()["ticket"]
    assert closed["status"] == "closed" and closed["reply_delivery"]["status"] == "reviewed_no_delivery_claim"
    assert sent == []


def test_no_contact_can_be_reviewed_but_not_logged_as_a_call(client):
    made = client.post("/api/complaints", json=_complaint(contact="")).json()
    url = f"/api/admin/support/tickets/{made['reference']}/reply"
    r = client.post(url, json={"reply": "Synthetic staff note", "public_action": "record_call"}, headers=ADMIN)
    assert r.status_code == 400
    row = client.post(url, json={"reply": "Reviewed report with no return contact.", "public_action": "close_reviewed"}, headers=ADMIN).json()["ticket"]
    assert row["status"] == "closed" and row["reply_delivery"]["status"] == "reviewed_no_delivery_claim"


def test_the_per_ip_rule_refuses_the_sixth_complaint_in_an_hour(client, monkeypatch):
    # dev_mode() skips the limiter in a test box; this asserts the live rule, so the
    # switch is turned off for the duration rather than the rule being asserted away.
    monkeypatch.setattr(hardening, "dev_mode", lambda: False)
    monkeypatch.setattr(hardening, "RL_DISABLED", False)
    codes = []
    for i in range(6):
        r = client.post("/api/complaints", json=_complaint(subject=f"Cannot log in {i}",
                                                           message=f"My account is blocked, attempt {i}."))
        codes.append(r.status_code)
    assert codes[:5] == [200] * 5, codes
    assert codes[5] == 429, codes
    assert len(E.list_admin_tickets("all")) == 5


def test_the_global_ceiling_stops_a_flood_from_many_addresses(client, monkeypatch):
    monkeypatch.setattr(ECOROUTER, "PUBLIC_COMPLAINT_GLOBAL_PER_HOUR", 2)
    ECOROUTER.reset_complaint_ceiling()
    first = client.post("/api/complaints", json=_complaint())
    second = client.post("/api/complaints", json=_complaint(subject="Second complaint",
                                                            message="A different complaint entirely."))
    third = client.post("/api/complaints", json=_complaint(subject="Third complaint",
                                                           message="A third complaint entirely."))
    assert first.status_code == 200 and second.status_code == 200, (first.text, second.text)
    assert third.status_code == 429, third.text
    assert third.json()["detail"]["te"]



def test_review_closure_save_failure_leaves_ticket_open(client, monkeypatch):
    made = client.post("/api/complaints", json=_complaint()).json()
    monkeypatch.setattr(E, "save_state", lambda: False)
    r = client.post(f"/api/admin/support/tickets/{made['reference']}/reply",
                    json={"reply": "A staff note about the review.", "public_action": "close_reviewed"}, headers=ADMIN)
    assert r.status_code == 503, r.text
    monkeypatch.setattr(E, "_LOADED_PATH", None)
    assert [t["ticket_id"] for t in E.list_admin_tickets("open")] == [made["reference"]]


def test_a_quoted_script_token_keeps_the_complaint_but_not_a_telemetry_sample(client, monkeypatch):
    """Someone quoting page source is a normal complaint, not a leak.

    The sanitizer still strips the token and still records that it fired, because
    staff need to see that a message arrived with markup in it. What it must not
    do is keep the words around that token: the complaint record is where a
    person's complaint lives, and the abuse counters are not.
    """
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *args: sent.append(args))
    marker = "ZZSYNTHTELEMETRY"
    body = _complaint(
        subject="The complaint form page is broken",
        message=("%s The page source I copied showed onclick= and the form would not send." % marker),
        profile_reference="REF-%s" % marker,
    )
    before = len(hardening.ABUSE["events"])
    r = client.post("/api/complaints", json=body)
    assert r.status_code == 200, r.text
    made = r.json()
    assert marker in made["copy"]["message"]

    ticket = [t for t in E.list_admin_tickets("all") if t["ticket_id"] == made["reference"]][0]
    stored = ticket["messages"][0]["text"]
    assert marker in stored
    assert "onclick=" not in stored
    assert ticket["profile_reference"] == "REF-%s" % marker

    events = list(hardening.ABUSE["events"])[before:]
    assert any(e.get("kind") == "sanitize_xss" for e in events), "the sanitizer event must still be recorded"
    assert "message" in {e.get("where") for e in events if e.get("kind") == "sanitize_xss"}
    rendered = repr(events)
    assert marker not in rendered
    assert "onclick=" not in rendered

    snap = client.get("/api/admin/abuse", headers=ADMIN)
    assert snap.status_code == 200, snap.text
    assert marker not in snap.text and "onclick=" not in snap.text
    assert sent == []


def test_the_sanitizer_telemetry_keeps_no_input_text_at_all():
    """Every field that goes through clean() shares this path, so the guard is here.

    Verification notes, rejection reasons and public complaints all pass through
    it; one stored sample would be enough to put private prose in an admin view.
    """
    before = len(hardening.ABUSE["events"])
    out = hardening.clean("A private sentence mentioning onload= in passing.", 200, "verification_note")
    assert "onload=" not in out and out.startswith("A private sentence")
    events = list(hardening.ABUSE["events"])[before:]
    assert events, "the event itself must survive the change"
    for event in events:
        assert set((event.get("data") or {})) == {"chars"}
    assert "A private sentence" not in repr(events)

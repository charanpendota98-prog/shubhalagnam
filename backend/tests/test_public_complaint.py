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
  * a reply reaches an email contact, is recorded as a call to make for a phone
    contact, and says so plainly when the person gave no contact at all.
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
    assert ticket["complaint_copy"]["status"] == "shown_on_screen"


def test_the_same_complaint_twice_is_one_ticket(client):
    first = client.post("/api/complaints", json=_complaint()).json()
    second = client.post("/api/complaints", json=_complaint()).json()
    assert second["duplicate"] is True
    assert second["reference"] == first["reference"]
    assert len(E.list_admin_tickets("all")) == 1


def test_the_copy_of_the_complaint_is_emailed_to_a_given_address(client, monkeypatch):
    sent = []

    def fake_send(to, subject, text):
        sent.append((to, subject, text))
        return {"ok": True, "channel": "email", "detail": "mock_sent"}

    monkeypatch.setattr(email_channel, "send_email", fake_send)
    body = client.post("/api/complaints", json=_complaint()).json()
    assert len(sent) == 1
    to, subject, text = sent[0]
    assert to == "person@example.com"
    assert body["reference"] in subject and body["reference"] in text
    # Rule 4(5): the copy is the complaint as recorded, in the person's own words.
    assert _complaint()["message"] in text
    ticket = next(t for t in E.list_admin_tickets("all") if t["ticket_id"] == body["reference"])
    assert ticket["complaint_copy"]["status"] == "sent"


def test_a_staff_reply_reaches_an_email_contact(client, monkeypatch):
    sent = []

    def fake_send(to, subject, text):
        sent.append((to, subject, text))
        return {"ok": True, "channel": "email", "detail": "mock_sent"}

    monkeypatch.setattr(email_channel, "send_email", fake_send)
    made = client.post("/api/complaints", json=_complaint()).json()
    sent.clear()
    r = client.post(f"/api/admin/support/tickets/{made['reference']}/reply",
                    json={"reply": "Your account is unblocked. Please try signing in again.", "status": "closed"},
                    headers=ADMIN)
    assert r.status_code == 200, r.text
    assert r.json()["ticket"]["reply_delivery"]["status"] == "sent"
    assert len(sent) == 1
    to, subject, text = sent[0]
    assert to == "person@example.com"
    assert made["reference"] in subject and made["reference"] in text
    assert "Your account is unblocked" in text


def test_a_reply_to_a_phone_contact_is_recorded_as_a_call_to_make(client):
    made = client.post("/api/complaints", json=_complaint(contact="+91 98765 43210")).json()
    r = client.post(f"/api/admin/support/tickets/{made['reference']}/reply",
                    json={"reply": "We tried to call you and will try again today.", "status": "answered"},
                    headers=ADMIN)
    assert r.status_code == 200, r.text
    assert r.json()["ticket"]["reply_delivery"]["status"] == "call_required"
    assert r.json()["ticket"]["status"] == "open"


def test_a_reply_to_a_complaint_with_no_contact_says_there_is_no_route(client):
    made = client.post("/api/complaints", json=_complaint(contact="")).json()
    r = client.post(f"/api/admin/support/tickets/{made['reference']}/reply",
                    json={"reply": "Recorded and looked at.", "status": "closed"},
                    headers=ADMIN)
    assert r.status_code == 200, r.text
    assert r.json()["ticket"]["reply_delivery"]["status"] == "no_route"
    assert r.json()["ticket"]["status"] == "open"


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



def test_provider_refusal_keeps_ticket_in_open_queue_after_reload(client, monkeypatch):
    monkeypatch.setattr(email_channel, "send_email", lambda *args: {"ok": False, "detail": "test refusal"})
    made = client.post("/api/complaints", json=_complaint()).json()
    r = client.post(f"/api/admin/support/tickets/{made['reference']}/reply",
                    json={"reply": "A staff reply about your complaint.", "status": "closed"}, headers=ADMIN)
    assert r.status_code == 200, r.text
    assert r.json()["ticket"]["reply_delivery"]["status"] == "failed"
    monkeypatch.setattr(E, "_LOADED_PATH", None)
    rows = E.list_admin_tickets("open")
    assert [(t["ticket_id"], t["reply_delivery"]["status"]) for t in rows] == [(made["reference"], "failed")]

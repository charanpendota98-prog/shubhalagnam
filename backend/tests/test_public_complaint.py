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
import re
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
    # The published clock is stamped on the record, not left for staff to hold in
    # their heads: 48 hours to acknowledge, one month to redress.
    created = datetime.fromisoformat(ticket["created_at"])
    assert datetime.fromisoformat(ticket["ack_due_at"]) == created + timedelta(hours=48)
    assert datetime.fromisoformat(ticket["resolve_due_at"]) == created + timedelta(days=30)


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
    # One message leaves: the confirmation link, which carries no complaint text.
    # A staff note sends nothing.
    assert len(sent) == 1
    assert "token=" in sent[0][2]
    assert _complaint()["message"] not in sent[0][2] and _complaint()["subject"] not in sent[0][2]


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
    assert len(sent) == 1 and "token=" in sent[0][2]
    assert marker not in sent[0][2] and "onclick=" not in sent[0][2]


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


FOOTER = Path(__file__).resolve().parents[2] / "frontend" / "src" / "components" / "SiteFooter.tsx"


@pytest.mark.skipif(not FOOTER.exists(), reason="frontend tree is not part of this checkout")
def test_the_footer_line_and_the_route_it_points_at_agree(client):
    """The sentence and the route are one promise, so one test holds both.

    The footer used to tell a visitor to use a support control that is
    deployment-gated, for a ticket that needs a session. It now names the public
    form instead. If either side drifts - the wording stops describing what the
    route does, or the route stops being reachable without a session and stops
    returning a reference - this fails instead of the two quietly disagreeing on
    a live page.
    """
    source = FOOTER.read_text(encoding="utf-8")
    assert 'href="/complaint"' in source
    assert "raise a complaint without signing in" in source
    assert "reference number on screen" in source
    assert "లాగిన్ లేకుండా ఫిర్యాదు పెట్టండి" in source
    assert "reference number స్క్రీన్ మీద వస్తుంది" in source
    # And not the surface it used to promise, read from the copy a visitor gets
    # rather than from the comments that explain why it went. Matched as a
    # fragment so this assertion cannot be mistaken for a copy pin that still
    # expects the retired sentence.
    copy = re.sub(r"\{/\*.*?\*/\}", "", source, flags=re.S)
    copy = re.sub(r"//[^\n]*", "", copy)
    assert not re.search(r"tap\s+Support", copy, re.I)
    assert not re.search(r"Support\s+నొక్కి", copy)

    # The same signed-out request the line promises: no session, and the
    # reference comes back in the response rather than in a follow-up message.
    r = client.post("/api/complaints", json=_complaint())
    assert r.status_code == 200, r.text
    made = r.json()
    assert made["reference"].startswith("CMP-")
    assert made["reference"] in made["message"]["en"]
    assert made["reference"] in made["message"]["te"]


HELP_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "app" / "(telugu)" / "help" / "page-client.tsx"
REFUND_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "app" / "(telugu)" / "refund" / "page-client.tsx"


@pytest.mark.skipif(not HELP_PAGE.exists() or not REFUND_PAGE.exists(), reason="frontend tree is not part of this checkout")
def test_help_and_refund_copy_name_a_route_that_exists():
    """Two pages used to send people to a support channel this site does not have.

    The help page promised phone support on the contact page, where a number only
    appears when the deployment configures one, and the refund policy says in its
    own words that it is not configured. The refund policy then asked people to
    "tell support" to cancel, and to contact support before a chargeback, with
    nothing to act on. Both now name the address the pages already print.
    """
    help_source = HELP_PAGE.read_text(encoding="utf-8")
    refund_source = REFUND_PAGE.read_text(encoding="utf-8")

    # Read the copy, not the comment that explains why the sentence went.
    help_copy = re.sub(r"\{/\*.*?\*/\}", "", help_source, flags=re.S)
    help_copy = re.sub(r"//[^\n]*", "", help_copy)
    assert not re.search(r"phone support", help_copy, re.I)
    assert not re.search(r"ఫోన్ సహాయం", help_copy)

    for phrase in ("To cancel a plan, email", "Email <b>{POLICY_SUPPORT_EMAIL}</b> first",
                   "Plan cancel చెయ్యాలంటే", "ముందు <b>{POLICY_SUPPORT_EMAIL}</b> కి రాయండి"):
        assert phrase in refund_source, phrase


SAFETY_CONTENT = Path(__file__).resolve().parents[1] / "safety.py"
SUPPORT_KB = Path(__file__).resolve().parents[1] / "support_kb.py"


@pytest.mark.skipif(not SAFETY_CONTENT.exists() or not SUPPORT_KB.exists(), reason="backend tree is not part of this checkout")
def test_the_safety_page_and_the_bot_name_the_chat_that_exists():
    """/safety said the site had no chat while a chat pill sat on every route.

    The served line now says what is true - no chat between members, and the help
    chat cannot message anyone - and the bot's own answer names the label a
    visitor can see on the launcher and inside it, in both languages.
    """
    safety = SAFETY_CONTENT.read_text(encoding="utf-8")
    kb = SUPPORT_KB.read_text(encoding="utf-8")

    assert "No chat between members" in safety
    assert "there is no chat between members" in safety.lower()
    # Fragments, so these assertions are not read as pins that still expect the
    # retired sentences.
    assert not re.search(r"no chat on this\s+site", safety, re.I)
    assert not re.search(r"This site has\s+no chat", safety)

    assert "the support form (Help \u2192 Talk to a person)" in kb
    assert "support form (\u0c38\u0c39\u0c3e\u0c2f\u0c02 \u2192 \u0c2e\u0c3e team \u0c24\u0c4b \u0c2e\u0c3e\u0c1f\u0c4d\u0c32\u0c3e\u0c21\u0c02\u0c21\u0c3f)" in kb
    assert not re.search(r"\(Support \u2192 Talk to a person\)", kb)


REQUESTS_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "app" / "(telugu)" / "requests" / "page-client.tsx"
FAQ_FACTS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "faq-facts.mjs"


@pytest.mark.skipif(not REQUESTS_PAGE.exists() or not FAQ_FACTS.exists(), reason="frontend tree is not part of this checkout")
def test_the_requests_page_and_the_faq_state_the_same_chat_fact_as_safety():
    """One site, one statement. These carried the same words /safety had to lose."""
    requests_src = REQUESTS_PAGE.read_text(encoding="utf-8")
    faq_src = FAQ_FACTS.read_text(encoding="utf-8")

    assert "No chat between members" in requests_src
    assert "No member chat" in requests_src
    assert re.search(r"help chat answers from approved information", requests_src, re.I)
    assert not re.search(r"No in-app chat", requests_src)
    assert not re.search(r"No in-site chat", requests_src)

    assert "There is no chat between members" in faq_src
    assert re.search(r"help chat answers from approved information", faq_src, re.I)
    assert not re.search(r"no in-site chat", faq_src, re.I)


CLOCKS_TS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "complaint-clocks.ts"
BOT_ROUTER = Path(__file__).resolve().parents[1] / "routers" / "support_bot_router.py"


@pytest.mark.skipif(not CLOCKS_TS.exists(), reason="frontend tree is not part of this checkout")
def test_one_complaint_clock_across_the_pages_and_the_record():
    """Four clocks became one: 48 hours to acknowledge, one month to redress."""
    clocks = CLOCKS_TS.read_text(encoding="utf-8")
    assert "COMPLAINT_ACK_HOURS = 48" in clocks
    assert "COMPLAINT_REDRESS_DAYS = 30" in clocks
    assert E.PUBLIC_COMPLAINT_ACK_HOURS == 48
    assert E.PUBLIC_COMPLAINT_RESOLVE_DAYS == 30

    for page in ("contact", "terms", "privacy", "help"):
        src = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "app" / "(telugu)" / page / "page-client.tsx").read_text(encoding="utf-8")
        assert "complaintClock(" in src, page
        assert not re.search(r"complaint within 24 hours", src, re.I), page


@pytest.mark.skipif(not BOT_ROUTER.exists(), reason="backend tree is not part of this checkout")
def test_a_locked_out_person_is_not_told_to_sign_in():
    """The ticket confirmation is read by people who cannot sign in at all."""
    router = BOT_ROUTER.read_text(encoding="utf-8")
    assert not re.search(r"raise it again", router, re.I)
    assert "Keep this number" in router


def _capture_mail(monkeypatch):
    sent = []
    def fake(to, subject, text):
        sent.append((to, subject, text))
        return {"ok": True, "channel": "email", "detail": "sent"}
    monkeypatch.setattr(email_channel, "send_email", fake)
    return sent


def test_a_reference_returns_status_only(client):
    made = client.post("/api/complaints", json=_complaint(contact="")).json()
    r = client.get("/api/complaints/%s/status" % made["reference"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"success", "reference", "status", "created_at", "updated_at"}, body
    assert body["status"] == "open"
    assert made["copy"]["message"] not in r.text
    assert client.get("/api/complaints/CMP-000000-000000/status").status_code == 404


def test_staff_can_attach_a_contact_and_the_record_says_who_and_when(client, monkeypatch):
    sent = _capture_mail(monkeypatch)
    made = client.post("/api/complaints", json=_complaint(contact="")).json()
    ref = made["reference"]
    r = client.post("/api/admin/support/tickets/%s/contact" % ref, json={"contact": "later@example.test"}, headers=ADMIN)
    assert r.status_code == 200, r.text
    t = r.json()["ticket"]
    assert t["contact"] == "later@example.test" and t["contact_kind"] == "email"
    assert t["contact_verified"] is False
    assert t["contact_history"][-1]["by"] and t["contact_history"][-1]["at"]
    assert sent and "token=" in sent[-1][2]
    assert made["copy"]["message"] not in sent[-1][2]
    assert client.post("/api/admin/support/tickets/%s/contact" % ref,
                       json={"contact": "other@example.test"}, headers=ADMIN).status_code == 400
    replaced = client.post("/api/admin/support/tickets/%s/contact" % ref,
                           json={"contact": "other@example.test", "replace": True}, headers=ADMIN)
    assert replaced.status_code == 200
    assert replaced.json()["ticket"]["contact_history"][-1]["replaced_existing"] is True
    assert client.post("/api/admin/support/tickets/%s/contact" % ref,
                       json={"contact": "not-a-contact"}, headers=ADMIN).status_code == 400
    assert client.post("/api/admin/support/tickets/%s/contact" % ref,
                       json={"contact": "x@example.test"}).status_code in (401, 403)


def test_a_reply_is_sent_only_after_the_address_is_confirmed(client, monkeypatch):
    sent = _capture_mail(monkeypatch)
    made = client.post("/api/complaints", json=_complaint(contact="person@example.test")).json()
    ref = made["reference"]
    assert sent, "the form sends the confirmation link"
    token = sent[-1][2].split("token=")[1].split()[0].strip()
    assert token

    blocked = client.post("/api/admin/support/tickets/%s/reply" % ref,
                          json={"reply": "Synthetic reply", "public_action": "reply_email"}, headers=ADMIN)
    assert blocked.status_code == 400, blocked.text

    assert client.get("/api/complaints/verify?token=%s" % token).status_code == 200
    before = len(sent)
    ok = client.post("/api/admin/support/tickets/%s/reply" % ref,
                     json={"reply": "Synthetic reply body", "public_action": "reply_email"}, headers=ADMIN)
    assert ok.status_code == 200, ok.text
    t = ok.json()["ticket"]
    assert t["reply_delivery"]["status"] == "email_sent" and t["status"] == "answered"
    assert len(sent) == before + 1 and sent[-1][0] == "person@example.test"
    assert client.get("/api/complaints/%s/status" % ref).json()["status"] == "answered"


def test_a_refused_reply_leaves_the_ticket_exactly_as_it_was(client, monkeypatch):
    """A refusal must not be a half-action: no status change, no message, no mail."""
    sent = _capture_mail(monkeypatch)
    made = client.post("/api/complaints", json=_complaint(contact="person@example.test")).json()
    ref = made["reference"]
    before = [t for t in E.list_admin_tickets("all") if t["ticket_id"] == ref][0]
    mail_before = len(sent)
    r = client.post("/api/admin/support/tickets/%s/reply" % ref,
                    json={"reply": "Synthetic reply", "public_action": "reply_email"}, headers=ADMIN)
    assert r.status_code == 400
    after = [t for t in E.list_admin_tickets("all") if t["ticket_id"] == ref][0]
    assert after["status"] == before["status"] == "open"
    assert len(after["messages"]) == len(before["messages"])
    assert after.get("reply_delivery") == before.get("reply_delivery")
    assert len(sent) == mail_before


def test_a_confirmed_link_replays_as_the_same_fact_not_a_second_event(client, monkeypatch):
    """Used-and-confirmed describes a true thing; used-and-unknown does not.

    A refresh after confirming must not tell the person their link was rejected,
    and it must not be a second confirmation: the record does not move and nothing
    is sent. A token that was never issued is still a refusal.
    """
    sent = _capture_mail(monkeypatch)
    made = client.post("/api/complaints", json=_complaint(contact="person@example.test")).json()
    ref = made["reference"]
    token = sent[-1][2].split("token=")[1].split()[0].strip()
    assert client.get("/api/complaints/verify?token=%s" % token).status_code == 200
    first = [t for t in E.list_admin_tickets("all") if t["ticket_id"] == ref][0]
    mail_after_first = len(sent)

    again = client.get("/api/complaints/verify?token=%s" % token)
    assert again.status_code == 200, again.text
    assert "This address is confirmed" in again.text
    assert "already been used" not in again.text
    assert len(sent) == mail_after_first, "a replay must not send anything"
    second = [t for t in E.list_admin_tickets("all") if t["ticket_id"] == ref][0]
    assert second["contact_verified"] is True
    assert second["contact_verification"]["confirmed_at"] == first["contact_verification"]["confirmed_at"]
    assert second["updated_at"] == first["updated_at"]

    never = client.get("/api/complaints/verify?token=not-a-real-token")
    assert never.status_code == 400

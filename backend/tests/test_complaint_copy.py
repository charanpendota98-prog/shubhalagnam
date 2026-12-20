"""Rule 4(5): the member receives a copy of the complaint as recorded.

Consumer Protection (E-Commerce) Rules, 2020, r.4(5) as substituted by
G.S.R. 789(E) (in force 1 January 2027): the grievance officer "provides the
complainant with a copy of the complaint as recorded by the grievance officer".
"""
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ecosystem3 as E
import email_channel


@pytest.fixture(autouse=True)
def restore_module_state():
    previous = (E.STATE_FILE, E._LOADED_PATH, E._STATE)
    yield
    E.STATE_FILE, E._LOADED_PATH, E._STATE = previous


def test_member_receives_the_complaint_as_recorded(tmp_path, monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_ECOSYSTEM_FILE", str(tmp_path / "eco.json"))
    sent = []

    def fake_send(to, subject, text):
        sent.append((to, subject, text))
        return {"ok": True, "channel": "email", "detail": "mock_sent"}

    monkeypatch.setattr(email_channel, "send_email", fake_send)
    user = {"tsap_id": "FICTIONAL", "full_name": "Fictional member", "email": "fictional@example.com"}

    ok, msg, ticket = E.create_support_ticket(
        user, "billing", "Charged twice", "I was charged twice for the same plan.",
    )
    assert ok, msg
    assert ticket["complaint_copy"]["status"] == "sent"
    assert len(sent) == 1
    to, subject, text = sent[0]
    assert to == "fictional@example.com"
    assert ticket["ticket_id"] in subject
    assert ticket["ticket_id"] in text
    assert "I was charged twice for the same plan." in text
    # the stored ticket carries the outcome too, so the operator can see it
    assert E.list_member_tickets("FICTIONAL")[0]["complaint_copy"]["status"] == "sent"


def test_member_without_an_email_is_marked_not_sent(tmp_path, monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_ECOSYSTEM_FILE", str(tmp_path / "eco.json"))
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: sent.append(a) or {"ok": True})

    ok, msg, ticket = E.create_support_ticket(
        {"tsap_id": "PHONEONLY", "full_name": "Phone only"}, "general", "No email here", "This member has no email on file.",
    )
    assert ok, msg
    assert ticket["complaint_copy"]["status"] == "skipped_no_email"
    assert sent == []


def test_a_failed_copy_does_not_fail_the_complaint(tmp_path, monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_ECOSYSTEM_FILE", str(tmp_path / "eco.json"))
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": False, "detail": "resend_http:500"})

    ok, msg, ticket = E.create_support_ticket(
        {"tsap_id": "FICTIONAL", "full_name": "Fictional member", "email": "fictional@example.com"},
        "technical", "Upload fails", "The photo upload fails every time I try it.",
    )
    assert ok, msg
    assert ticket["complaint_copy"]["status"] == "failed"
    assert ticket["complaint_copy"]["detail"] == "resend_http:500"
    assert E.list_member_tickets("FICTIONAL")[0]["ticket_id"] == ticket["ticket_id"]

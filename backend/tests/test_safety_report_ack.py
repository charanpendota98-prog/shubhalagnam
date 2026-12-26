"""The safety page states two clocks; the reporter is now told them, or told nothing was sent.

Until this change api_report returned ack_telugu in its JSON and sent no email, so "acknowledged
within 24 hours" and "read by a person within 72 hours" were sentences on a page and nothing
else. These tests fail on that tree: send_report_ack does not exist there.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

os.environ.setdefault("APP_ENV", "test")
import email_channel  # noqa: E402
import safety  # noqa: E402


def _rec():
    return {"id": "REP-20261226-0007", "reporter_id": "MV1001", "target_id": "MV1002",
            "category": "money", "status": "open"}


def test_a_reporter_with_an_email_is_told_it_was_recorded(monkeypatch):
    sent = []

    def fake_send(to, subject, body, **kw):
        sent.append({"to": to, "subject": subject, "body": body})
        return {"ok": True, "detail": "accepted"}

    monkeypatch.setattr(email_channel, "send_email", fake_send)
    out = safety.send_report_ack(_rec(), {"tsap_id": "MV1001", "email": "member@example.com"})

    assert out["status"] == "sent"
    assert out["to"] == "member@example.com"
    assert len(sent) == 1
    assert sent[0]["to"] == "member@example.com"
    # the report id, and the two clocks the page states
    assert "REP-20261226-0007" in sent[0]["subject"]
    assert "within 24 hours" in sent[0]["body"]
    assert "within 72 hours" in sent[0]["body"]
    # and the promise the page does NOT make: the reporter is never told who was reported on
    assert "never told who reported it" in sent[0]["body"]


def test_a_reporter_with_no_email_is_recorded_as_not_sent(monkeypatch):
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: sent.append(a) or {"ok": True})

    out = safety.send_report_ack(_rec(), {"tsap_id": "MV1001", "email": ""})
    assert out["status"] == "skipped_no_email"
    assert sent == [], "nothing may be sent when there is no address"


def test_a_failed_send_is_not_recorded_as_sent(monkeypatch):
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": False, "detail": "smtp_550"})
    out = safety.send_report_ack(_rec(), {"tsap_id": "MV1001", "email": "member@example.com"})
    assert out["status"] == "failed"
    assert out["detail"] == "smtp_550"


def test_a_raising_sender_never_fails_the_report(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("provider down")

    monkeypatch.setattr(email_channel, "send_email", boom)
    out = safety.send_report_ack(_rec(), {"tsap_id": "MV1001", "email": "member@example.com"})
    assert out["status"] == "failed"
    assert "provider down" in out["detail"]

"""With the WhatsApp queue off, the person an interest request is FOR is still told.

The defect: nineteen call sites wrote to the WhatsApp queue, the queue refuses everything when
WHATSAPP_MODE is off, and no caller had a second channel. A member could send an interest request
and the recipient heard about it by no channel at all. These tests fail on the tree before this
change - the request records owner_queued False and nothing is sent anywhere.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

os.environ.setdefault("APP_ENV", "test")
import email_channel  # noqa: E402
import reach  # noqa: E402


def test_whatsapp_is_not_listed_when_the_queue_is_off():
    member = {"phone": "+919876543210", "email": "member@example.com"}
    assert reach.available_channels(member, "off") == ["email"]
    assert reach.available_channels(member, "bridge") == ["whatsapp", "email"]


def test_off_and_an_email_means_the_email_carries_it(monkeypatch):
    sent = []
    monkeypatch.setattr(email_channel, "send_email",
                        lambda to, subject, body, **kw: sent.append({"to": to, "subject": subject, "body": body})
                        or {"ok": True, "detail": "accepted"})
    out = reach.deliver({"phone": "+91987", "email": "member@example.com"}, "A request is waiting",
                        wa_mode="off", subject="Interest request", kind="interest_to_owner")
    assert out["channel"] == "email" and out["sent"] is True
    assert len(sent) == 1 and sent[0]["to"] == "member@example.com"
    assert sent[0]["body"] == "A request is waiting"


def test_off_and_no_email_records_that_nobody_was_reachable(monkeypatch):
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: sent.append(a) or {"ok": True})
    out = reach.deliver({"phone": "+91987", "email": ""}, "text", wa_mode="off", kind="interest_to_owner")
    assert out["sent"] is False
    assert out["channel"] == ""
    assert out["detail"]["reason"] == "no_reachable_channel"
    assert sent == []


def test_a_failed_email_is_not_reported_as_sent(monkeypatch):
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": False, "detail": "smtp_550"})
    out = reach.deliver({"email": "member@example.com"}, "text", wa_mode="off")
    assert out["sent"] is False
    assert out["detail"]["email"]["detail"] == "smtp_550"


def test_whatsapp_queueing_wins_when_the_queue_is_live(monkeypatch):
    import publisher
    monkeypatch.setattr(publisher, "enqueue_whatsapp", lambda *a, **k: {"queued": True, "added": 1})
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: (_ for _ in ()).throw(AssertionError("email must not be used when the queue took it")))
    out = reach.deliver({"phone": "+91987", "email": "member@example.com"}, "text", wa_mode="bridge")
    assert out["channel"] == "whatsapp" and out["sent"] is True


def test_a_queue_error_falls_through_to_email(monkeypatch):
    import publisher
    def boom(*a, **k):
        raise RuntimeError("bridge down")
    monkeypatch.setattr(publisher, "enqueue_whatsapp", boom)
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": True, "detail": "accepted"})
    out = reach.deliver({"phone": "+91987", "email": "member@example.com"}, "text", wa_mode="bridge")
    assert out["channel"] == "email" and out["sent"] is True

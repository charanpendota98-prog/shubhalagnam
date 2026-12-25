"""The refund confirmation is attempted, and its failure is the operator's problem.

Checkout is off, so no refund has ever been issued and this flow has never run once. A test
that needed a live refund would never run; this one calls the confirmation with a fixture order
and asserts the send was ATTEMPTED, which is the property the promise on /refund depends on.

Three outcomes, and the third is the one that matters:
  - a member with an address gets one message, naming the order and the refund reference;
  - a member with no address is not sent to, and the operator can see why;
  - a send that fails does not turn the refund into a failure - it returns a status the admin
    endpoint reports, and the member's own result is untouched.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import email_channel  # noqa: E402
import refund_confirmation as R  # noqa: E402


ORDER = {"id": "order_FICTIONAL01", "tsap_id": "TSAP-FICTIONAL", "status": "refunded",
         "refund_id": "rfnd_FICTIONAL01", "refunded_at": "2026-12-25T17:00:00+05:30"}
MEMBER = {"tsap_id": "TSAP-FICTIONAL", "full_name": "Fictional member", "email": "Fictional@Example.com"}


def test_member_is_sent_one_confirmation_naming_the_order_and_the_reference(monkeypatch):
    sent = []

    def fake_send(to, subject, text):
        sent.append((to, subject, text))
        return {"ok": True, "channel": "email", "detail": "mock_sent"}

    monkeypatch.setattr(email_channel, "send_email", fake_send)
    result = R.send_refund_confirmation(ORDER, MEMBER, refund_id="rfnd_FICTIONAL01")

    assert result["status"] == "sent", result
    assert len(sent) == 1, "one refund, one message"
    to, subject, text = sent[0]
    assert to == "fictional@example.com", "the address is normalised, not used as typed"
    assert "refund" in subject.lower()
    assert ORDER["id"] in text
    assert "rfnd_FICTIONAL01" in text
    assert "₹" not in text and "amount" not in text.lower(), (
        "the amount is deliberately absent: final_amount is paise on the Razorpay rail and a "
        "note on the manual one, so a figure assembled here could be wrong by 100x"
    )


def test_a_member_without_an_address_is_not_sent_to_and_says_why():
    called = []

    def fake_send(to, subject, text):  # pragma: no cover - must not be reached
        called.append(to)
        return {"ok": True, "channel": "email", "detail": "mock_sent"}

    result = R.send_refund_confirmation(ORDER, {"tsap_id": "TSAP-FICTIONAL"}, send=fake_send)
    assert result["status"] == R.NO_ADDRESS, result
    assert called == [], "no address, no send attempt"


def test_a_failed_send_returns_a_status_instead_of_raising():
    def failing_send(to, subject, text):
        return {"ok": False, "channel": "email", "detail": "email_mode_off"}

    result = R.send_refund_confirmation(ORDER, MEMBER, send=failing_send)
    assert result["status"] == "not_sent:email_mode_off", result


def test_a_transport_that_raises_is_reported_not_propagated():
    def exploding_send(to, subject, text):
        raise TimeoutError("resend timed out")

    result = R.send_refund_confirmation(ORDER, MEMBER, send=exploding_send)
    assert result["status"] == "not_sent:exception:TimeoutError", result
    assert "resend timed out" in result["detail"]

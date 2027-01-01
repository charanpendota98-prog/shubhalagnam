"""A successful payment is followed by a receipt, and its failure is the operator's problem.

Checkout is off, so no payment has ever been taken through this code in production and the
receipt has never been sent. A test that needed a live payment would never run; these call the
receipt with a fixture order and assert the send was ATTEMPTED, which is the property the
sentence on /refund and the support bot's answer depend on.

Units are asserted, not assumed: final_amount is rupees on a pay order (create_order publishes
checkout_amount_paise = final_amount * 100), so a Rs 200 order must not print Rs 20000.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import email_channel  # noqa: E402
import payment_receipt as R  # noqa: E402


ORDER = {"id": "order_FICTIONAL02", "tsap_id": "TSAP-FICTIONAL", "purpose": "credits",
         "ref": "gold", "final_amount": 200, "discount": 50, "payment_id": "pay_FICTIONAL02"}
MEMBER = {"tsap_id": "TSAP-FICTIONAL", "email": "Member@Example.com", "credits": 12}


def test_a_successful_payment_sends_one_receipt_with_the_right_amount(monkeypatch):
    sent = []

    def fake_send(to, subject, text):
        sent.append((to, subject, text))
        return {"ok": True, "channel": "email", "detail": "mock_sent"}

    monkeypatch.setattr(email_channel, "send_email", fake_send)
    result = R.send_payment_receipt(ORDER, MEMBER)

    assert result["status"] == "sent", result
    assert len(sent) == 1, "one payment, one receipt"
    to, subject, text = sent[0]
    assert to == "member@example.com", "the address is normalised, not used as typed"
    assert ORDER["id"] in subject and ORDER["id"] in text
    assert "Rs 200" in text, "final_amount is rupees - 200 must not print as 20000"
    assert "Rs 20000" not in text
    assert "Rs 50" in text, "the discount is shown when there is one"
    assert "pay_FICTIONAL02" in text
    assert "gold" in text


def test_a_member_without_an_address_is_not_sent_to():
    called = []

    def fake_send(to, subject, text):  # pragma: no cover - must not be reached
        called.append(to)
        return {"ok": True, "channel": "email", "detail": "mock_sent"}

    result = R.send_payment_receipt(ORDER, {"tsap_id": "TSAP-FICTIONAL"}, send=fake_send)
    assert result["status"] == R.NO_ADDRESS, result
    assert called == []


def test_a_failed_send_returns_a_status_instead_of_raising():
    result = R.send_payment_receipt(ORDER, MEMBER, send=lambda to, s, t: {"ok": False, "detail": "email_mode_off"})
    assert result["status"] == "not_sent:email_mode_off", result


def test_a_transport_that_raises_is_reported_not_propagated():
    def exploding_send(to, subject, text):
        raise ConnectionError("resend unreachable")

    result = R.send_payment_receipt(ORDER, MEMBER, send=exploding_send)
    assert result["status"] == "not_sent:exception:ConnectionError", result
    assert "resend unreachable" in result["detail"]


def test_every_paid_rail_goes_through_the_receipt_wrapper():
    """The wrapper is only worth having if no rail still calls fulfill_order directly."""
    import re
    source = (Path(__file__).resolve().parents[1] / "paypro.py").read_text(encoding="utf-8")
    direct = re.findall(r"done = fulfill_order\(", source)
    assert direct == [], "a paid rail calls fulfill_order directly, so that rail sends no receipt"
    assert source.count("done = fulfill_and_receipt(") == 3, "expected the three paid rails"

"""Redaction: secrets and personal data are masked before anything is searched or stored."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import support_bot as B


@pytest.mark.parametrize("text,leak", [
    ("call me on 9876543210", "9876543210"),
    ("my number is 98765 43210", "43210"),
    ("my number is 98-76-54-32-10", "98-76"),
    ("whatsapp +91 98765.43210", "43210"),
    ("my aadhaar 4821 9374 1029", "9374"),
    ("card 4111-1111-1111-1111", "1111-1111"),
    ("mail me at someone.name@gmail.com", "someone.name"),
    ("pay to rahul@okhdfcbank", "rahul@"),
    ("PAN is ABCDE1234F", "ABCDE1234F"),
    ("my name is Ravi Kumar Reddy and I want a refund", "Ravi"),
    ("naa peru Lakshmi", "Lakshmi"),
    ("నా పేరు రవి కుమార్", "రవి"),
    ("password: hunter22", "hunter22"),
    ("otp 4821", "4821"),
    ("profile id TSAP-12345", "12345"),
    ("నా నంబర్ ౯౮౭౬౫౪౩౨౧౦", "౯౮౭౬"),
])
def test_value_never_survives(text, leak):
    red, kinds = B.redact(text)
    assert leak not in red, red
    assert kinds


def test_plan_prices_are_not_redacted():
    red, kinds = B.redact("is the 199 plan better than 299")
    assert "199" in red and "299" in red and not kinds


def test_secrets_trigger_warning_and_no_card():
    for q in ("my password is abc12345", "otp 482913", "upi pin: 4455", "card number 4111 1111 1111 1111"):
        r = B.answer(q)
        assert r["type"] == "pii_warning" and not r["cards"]
        assert "4111" not in r["redacted"] and "abc12345" not in r["redacted"]


def test_forgot_password_question_is_not_a_secret():
    assert B.answer("naa password marchipoyanu")["type"] == "card"


def test_pasted_biodata_is_dropped():
    bio = "Name: A\nHeight: 5.6\nGotram: X\nStar: Y\nSalary: 5 LPA\nFather: Z"
    red, kinds = B.redact(bio)
    assert red == "[biodata removed]" and "pasted_biodata" in kinds


def test_answer_never_returns_raw_secret_text():
    r = B.answer("my email is secret.person@example.com and my phone 9876543210, refund policy?")
    s = repr(r)
    assert "secret.person" not in s and "9876543210" not in s

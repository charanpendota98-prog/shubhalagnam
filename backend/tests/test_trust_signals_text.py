"""Scam and spam wording: cases that must fire, legitimate profiles that must
stay clear, and the evasions a plain word list misses.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import trust_signals as T  # noqa: E402


# ---- must fire ----

def test_advance_money_bio_is_high():
    sig = T.text_signals(
        "I am army officer posted in Syria. I want to settle in India. Please send money "
        "for my visa fee by UPI id, my whatsapp number is given below.")
    assert sig["band"] in ("review", "high")
    assert "money_request" in sig["categories"]
    assert sig["score"] >= 40


def test_telugu_money_request_is_flagged():
    sig = T.text_signals("నా ఖాతాలో డబ్బు పంపండి, అడ్వాన్స్ ఇవ్వండి, తర్వాత కలుద్దాం")
    assert "money_request" in sig["categories"]
    assert sig["band"] in ("review", "high")


def test_advertising_bio_is_flagged():
    sig = T.text_signals("Best loan offer! Instant loan, visit my website http://loans.example.com")
    assert "advertising" in sig["categories"]


def test_off_platform_number_in_a_bio_is_flagged():
    sig = T.text_signals("Call me on 9848012345 anytime")
    assert "off_platform_contact" in sig["categories"]


# ---- must stay clear: legitimate members write about visas and salaries ----

def test_software_engineer_bio_is_clear():
    sig = T.text_signals(
        "I work as a software engineer in Hyderabad. I am on an H1B visa and plan to return "
        "to India next year. I like reading and travelling with family.")
    assert sig["band"] == "clear", sig


def test_urgent_word_alone_is_not_a_scam():
    assert T.text_signals("Looking for an urgent alliance, family is very traditional.")["band"] == "clear"


def test_legitimate_telugu_bio_is_clear():
    sig = T.text_signals("మా అమ్మాయి చదువుకున్నది, మంచి కుటుంబం. మీరు ఇష్టపడితే కలవచ్చు.")
    assert sig["band"] == "clear", sig


def test_salary_and_abroad_job_are_not_scam_signals():
    sig = T.text_signals("Working in Dubai as a nurse, salary 12 lakh per year. Family in Guntur.")
    assert sig["band"] == "clear", sig


def test_empty_bio_is_clear():
    assert T.text_signals("")["score"] == 0


# ---- evasions a plain word list misses ----

def test_spaced_out_letters_are_caught():
    assert "off_platform_contact" in T.text_signals("w h a t s a p p me on my number")["categories"]


def test_leet_substitution_is_caught():
    assert "money_request" in T.text_signals("please send m0ney by upi")["categories"]


def test_zero_width_characters_do_not_hide_the_phrase():
    assert "money_request" in T.text_signals("send mo\u200bney by upi id")["categories"]


def test_upi_handle_alone_is_a_money_signal():
    sig = T.text_signals("you can reach me at ravi.kumar@okhdfcbank")
    assert "money_request" in sig["categories"]


# ---- repetition: the same pitch to many members ----

def test_identical_messages_to_several_members_are_flagged():
    pitch = "Hello, I liked your profile. Please send your photo and number on whatsapp."
    sig = T.repetition_signals(pitch, [pitch, pitch, pitch])
    assert sig["score"] >= 40 and "MESSAGE_REPEATED" in sig["reasons"]


def test_near_identical_messages_count_as_repetition():
    a = "Hello madam, I liked your profile very much. Please reply"
    b = "Hello madam, I liked your profile very much. Please reply soon"
    assert T.repetition_signals(a, [a, b, b])["score"] >= 25


def test_two_different_notes_are_not_repetition():
    a = "We liked your daughter's profile. Our son works in Hyderabad."
    b = "Namaste, please see our profile and tell us if the horoscopes match."
    assert T.repetition_signals(a, [b])["score"] == 0


def test_repetition_ignores_word_order_noise():
    a = "Please share your photo and number on whatsapp"
    b = "on whatsapp please share number and photo your"
    assert T.message_fingerprint(a) == T.message_fingerprint(b)

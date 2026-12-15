"""Contact-quality and account-cluster signals: each detector has a case that
must fire and a look-alike case that must not.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import trust_signals as T  # noqa: E402


# ---- email ----

def test_disposable_email_is_flagged():
    sig = T.email_signals("fake123@mailinator.com")
    assert sig["disposable"] and "EMAIL_DISPOSABLE" in sig["reasons"]
    assert T.band_for(sig["score"]) in ("review", "high")


def test_ordinary_gmail_is_clear():
    sig = T.email_signals("charan.pendota98@gmail.com")
    assert not sig["disposable"] and sig["score"] == 0
    assert sig["band"] if "band" in sig else T.band_for(sig["score"]) == "clear"


def test_company_address_is_clear():
    assert T.email_signals("priya@infosys.com")["score"] == 0


def test_role_account_is_flagged():
    sig = T.email_signals("info@manavivaha.in")
    assert sig["role_account"] and "EMAIL_ROLE_ACCOUNT" in sig["reasons"]


def test_misspelled_provider_is_flagged():
    sig = T.email_signals("ravi.kumar@gmal.com")
    assert sig["typo_of"] == "gmail.com"


def test_aliases_of_one_mailbox_collapse_to_one_key():
    """A second account opened with the same Gmail plus a dot or a tag is the
    same mailbox, so the cluster signal must see it."""
    assert T.canonical_email("ravi.kumar+matrimony@gmail.com") == T.canonical_email("ravikumar@gmail.com")


def test_different_mailboxes_do_not_collapse():
    assert T.canonical_email("ravi.kumar@gmail.com") != T.canonical_email("ravi.kumari@gmail.com")


def test_missing_and_malformed_email_do_not_raise():
    assert T.email_signals("")["present"] is False
    assert T.email_signals("not-an-email")["reasons"] == ["EMAIL_INVALID_FORMAT"]


# ---- phone ----

def test_valid_indian_mobile_is_clear():
    assert T.phone_signals("+91 98480 13579")["score"] == 0


def test_repeated_and_sequential_numbers_are_flagged():
    assert T.phone_signals("9999999999")["repeated_digits"]
    assert T.phone_signals("9876543210")["sequential_digits"]
    assert T.phone_signals("1234567890")["invalid_prefix"]


def test_short_number_is_flagged():
    assert T.phone_signals("98765")["invalid_length"]


def test_nri_profile_with_an_indian_family_number_is_not_flagged():
    """Families manage NRI profiles from an Indian phone. That is normal, so the
    country pair must be recorded as information and never scored."""
    sig = T.phone_signals("9848013579", is_nri=True, country="United States")
    assert sig["country_mismatch"] is False and sig["score"] == 0


# ---- account clusters ----

def _account(**kw):
    base = {"tsap_id": "MV1001", "phone": "9848013579", "email": "ravi@gmail.com",
            "name": "Ravi Kumar", "dob": "1995-04-12", "device_hash": "abc", "photo_fp": None}
    base.update(kw)
    return base


def test_two_unrelated_members_score_clear():
    sig = T.registration_signals(
        phone="9701122334", email="sita.p@gmail.com", name="Sita Reddy", dob="1997-08-01",
        device_hash="zzz", existing_accounts=[_account()], country="India")
    assert sig["band"] == "clear", sig


def test_second_account_on_one_phone_is_flagged():
    sig = T.registration_signals(
        phone="9848013579", email="ravi2@gmail.com", name="Ravi K", dob="1995-04-12",
        device_hash="other", existing_accounts=[_account()])
    assert "PHONE_ALREADY_REGISTERED" in [r["code"] for r in sig["reasons"]]
    assert sig["band"] in ("review", "high")


def test_same_name_and_birthday_is_flagged():
    sig = T.registration_signals(
        phone="9701122334", email="rk2@gmail.com", name="Ravi Kumar", dob="1995-04-12",
        device_hash="other", existing_accounts=[_account()])
    assert "NAME_AND_DOB_MATCH" in [r["code"] for r in sig["reasons"]]


def test_two_family_members_sharing_one_device_are_only_watched():
    """A father registering for two children from the same phone browser is
    normal: device reuse alone must not reach 'review'."""
    sig = T.registration_signals(
        phone="9701122334", email="sita.p@gmail.com", name="Sita Reddy", dob="1997-08-01",
        device_hash="abc", existing_accounts=[_account()])
    assert "DEVICE_REUSED" in [r["code"] for r in sig["reasons"]]
    assert sig["band"] in ("clear", "watch")


def test_reused_photo_is_the_strongest_cluster_signal():
    import photo_dup
    sys.path.insert(0, str(HERE / "scripts"))
    import calibrate_photo_dup as corpus

    im, box = corpus.portrait(4)
    fp = photo_dup.fingerprint(corpus._encode(im), box)
    sig = T.registration_signals(
        phone="9701122334", email="new@gmail.com", name="Someone Else", dob="1990-01-01",
        device_hash="new", photo=fp,
        existing_accounts=[_account(photo_fp=fp)])
    assert "PHOTO_ALREADY_USED" in [r["code"] for r in sig["reasons"]]
    assert sig["band"] in ("review", "high")


def test_registration_signals_never_raise_on_odd_input():
    sig = T.registration_signals(phone=None, email=None, name=None, dob=None,
                                 device_hash=None, existing_accounts=[None, "x", {}])
    assert 0 <= sig["score"] <= 100 and sig["band"] in T.BAND_ORDER

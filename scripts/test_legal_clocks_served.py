"""The legal-clock check asserts a CLOCK, not one spelling of it.

/en/contact serves "Complaint: acknowledged within 24h, resolved within 7 days" - the same
commitment /en/privacy is required to state as "acknowledged within 24h" - and the check failed
it for not containing the literal "within 24 hours". A check that fails a page for using the
words another page is required to use is asserting a spelling, and it is the check that is wrong.

These tests fail on the previous script: the first case reports "within 24 hours" missing.
"""
import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "legal_clocks_served", Path(__file__).with_name("legal-clocks-served.py"))
M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(M)


def test_the_abbreviation_states_the_same_clock():
    served = ("Contact us. Complaint: acknowledged within 24h, resolved within 7 days. "
              "Telegram: @TSAP_MATRIMONY (community channel, not for support).")
    assert M.missing_from(served, [M.CLOCK_24H, M.CLOCK_7D]) == []


def test_the_long_form_still_passes():
    served = "We acknowledge a complaint within 24 hours and resolve it within 7 days."
    assert M.missing_from(served, [M.CLOCK_24H, M.CLOCK_7D]) == []


def test_a_page_with_no_clock_still_fails():
    """The point of the check survives: a page that states no clock is still a failure."""
    served = "Contact us. Raise a ticket in the Help centre. Telegram: @TSAP_MATRIMONY."
    missing = M.missing_from(served, [M.CLOCK_24H, M.CLOCK_7D])
    assert len(missing) == 2


def test_the_wrong_clock_still_fails():
    """A superseded clock must not satisfy the requirement by being close to it."""
    served = "We acknowledge within 48 hours and resolve within 15 days."
    assert M.missing_from(served, [M.CLOCK_24H, M.CLOCK_7D]) != []


def test_plain_strings_are_unchanged():
    assert M.missing_from("nothing here", ["24 గంటల్లో"]) == ["24 గంటల్లో"]
    assert M.missing_from("అందినట్టు 24 గంటల్లో తెలియజేస్తాం", ["24 గంటల్లో"]) == []

"""Caste destinations are off by default; a member's explicit opt-in is required.

Policy ruling (every-page review, batches 2 and 3): a profile is only ever routed
to a caste-specific destination with that member's explicit opt-in, because
publishing a named woman into a Scheduled-Caste listing is a public statement
about her that no default may make.

These checks run against the routing choke point with synthetic destinations, so
they describe the code path rather than any real channel's availability. Nothing
here contacts Telegram or WhatsApp.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import channels_config as C  # noqa: E402

PROFILE = {"full_name": "FICTIONAL-MEMBER", "gender": "Bride", "state": "TS", "religion": "Hindu",
           "caste": "Mala", "age": 26, "district": "Hyderabad"}


@pytest.fixture(autouse=True)
def synthetic_destinations(monkeypatch):
    """Every listing gets an isolated destination, so routing is what is measured."""
    for key, row in C.CHANNELS.items():
        monkeypatch.setitem(row, "routing_destination", "@test_" + key)
        monkeypatch.setitem(row, "live", True)
    yield


def caste_keys(keys):
    return [k for k in keys if str((C.CHANNELS.get(k) or {}).get("tier") or "") == "L3_CASTE"]


def test_no_caste_destination_without_opt_in():
    routed = C.route_profile(dict(PROFILE))
    assert caste_keys(routed["keys"]) == [], routed["keys"]
    assert any("has not opted in to a caste-specific listing" in note for note in routed["notes"])
    # The member's own non-caste choices still route: this is a caste rule, not a freeze.
    assert "ts_bride" in routed["keys"]


@pytest.mark.parametrize("value", [True, "true", "yes", "1", "on"])
def test_explicit_opt_in_enables_the_caste_destination(value):
    routed = C.route_profile({**PROFILE, "community_channel_opt_in": value})
    assert caste_keys(routed["keys"]), routed["keys"]


@pytest.mark.parametrize("value", [False, "false", "no", "0", "", None, "maybe"])
def test_anything_but_an_explicit_yes_keeps_caste_destinations_off(value):
    routed = C.route_profile({**PROFILE, "community_channel_opt_in": value})
    assert caste_keys(routed["keys"]) == [], routed["keys"]


def test_the_rule_holds_for_every_hindu_caste_in_the_registry():
    """No caste in the registry may route by default, whatever its cluster."""
    seen = set()
    for raw in ("Reddy", "Kamma", "Mala", "Madiga", "Kapu", "Vysya", "Brahmin", "Lambadi", "Padmasali"):
        routed = C.route_profile({**PROFILE, "caste": raw})
        seen.update(caste_keys(routed["keys"]))
        assert caste_keys(routed["keys"]) == [], (raw, routed["keys"])
        opted = C.route_profile({**PROFILE, "caste": raw, "community_channel_opt_in": True})
        assert caste_keys(opted["keys"]), raw
    assert seen == set()

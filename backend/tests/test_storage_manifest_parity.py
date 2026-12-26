"""The storage inventory is written down twice, and a path in one and not the other is a hole.

main.py's _production_storage_paths is what the app reports and what the restore path reads.
production_gates.configured_paths is what the boot gate checks. A path the GATE does not know about
is a path whose loss no boot refuses - the protection exists, and the code that would defend it does
not know it is there.

The member audit trail is the case that shipped. MANA_VIVAHA_MEMBER_AUDIT_FILE was set on the box on
2026-12-26 and pointed into the stores directory that mv-backup.sh already ships, and NEITHER list
named the path, so a release could have lost the record of who deleted a member with every check
green. These tests are the assertion between the two lists, and the last one is required to FAIL on
the shape that shipped rather than merely pass on the shape that was fixed.
"""
import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import main as M  # noqa: E402
import production_gates as PG  # noqa: E402


PRODUCTION_ENV = {
    "APP_ENV": "production",
    "MANA_VIVAHA_STATE_DIR": "/tmp/parity-state",
    "MANA_VIVAHA_MEDIA_DIR": "/tmp/parity-media",
    "MANA_VIVAHA_MEMBER_AUDIT_FILE": "/tmp/parity-state/stores/member_audit.jsonl",
}


def _gate_paths(env=None):
    return PG.configured_paths(dict(env or PRODUCTION_ENV))


def _storage_paths():
    return M._production_storage_paths()


def test_the_two_inventories_name_the_same_paths(monkeypatch):
    for key, value in PRODUCTION_ENV.items():
        monkeypatch.setenv(key, value)
    mismatches = PG.inventory_mismatches(_storage_paths(), _gate_paths())
    assert mismatches == [], (
        "the storage inventory and the boot gate's inventory disagree: %r. A path the gate does not "
        "know about is a path whose loss no boot refuses." % (mismatches,)
    )


def test_the_member_audit_trail_is_in_both(monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_MEMBER_AUDIT_FILE", PRODUCTION_ENV["MANA_VIVAHA_MEMBER_AUDIT_FILE"])
    storage = {label: path for label, path, _d in _storage_paths()}
    gate = {label: path for label, path, _d in _gate_paths()}
    assert "member audit trail" in storage, "main.py does not report the member audit trail"
    assert "member audit trail" in gate, "the boot gate does not check the member audit trail"
    assert storage["member audit trail"].endswith("member_audit.jsonl")
    assert gate["member audit trail"].endswith("member_audit.jsonl")


def test_the_parity_check_reports_a_path_only_one_side_knows():
    left = [("state directory", "/s", True), ("member audit trail", "/s/stores/member_audit.jsonl", False)]
    right = [("state directory", "/s", True)]
    assert PG.inventory_mismatches(left, right) == [
        ("member audit trail", "named by main.py's storage inventory, unknown to the boot gate")
    ]
    assert PG.inventory_mismatches(right, left) == [
        ("member audit trail", "named by the boot gate, absent from main.py's storage inventory")
    ]


def test_the_parity_check_FAILS_on_the_shape_that_shipped(monkeypatch):
    """The state of the tree before 2026-12-26: the entry existed nowhere in either list.

    This is the case that makes the assertion worth having. It removes the entry from BOTH sides the
    way the tree actually was - the audit trail configured on the box and named by neither inventory
    - and requires the check to say so. A parity check that only passes on a good tree proves
    nothing; this one is required to fail on the bad one.
    """
    monkeypatch.setenv("MANA_VIVAHA_MEMBER_AUDIT_FILE", PRODUCTION_ENV["MANA_VIVAHA_MEMBER_AUDIT_FILE"])
    shipped = [(l, p, d) for l, p, d in _storage_paths() if l != "member audit trail"]
    assert len(shipped) == len(_storage_paths()) - 1
    # The gate side of the shipped tree DID carry nothing either; the hole was the missing pair.
    mismatches = PG.inventory_mismatches(shipped, _gate_paths())
    assert mismatches, "removing the entry from one inventory produced no mismatch"
    assert any(label == "member audit trail" for label, _why in mismatches)

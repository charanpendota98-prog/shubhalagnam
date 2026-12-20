"""The delivery rules in front of the push transport.

These tests exist because the first version of this feature was "wired" and dead
at the same time: the endpoint returned preview, no screen offered the control,
and no event ever called the sender. A green check on a component name hid it for
weeks. So every decision that can silence a notification, and every rule that
stops one being sent twice or at 11pm, is asserted here against the module itself.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import push_events  # noqa: E402

FLAG = {"PUSH_EVENTS": "on"}
# 09:00 UTC is 14:30 IST: inside the day, outside quiet hours.
MIDDAY = datetime(2026, 12, 20, 9, 0)


@pytest.fixture(autouse=True)
def _clean():
    push_events.reset()
    yield
    push_events.reset()


def _recorder():
    sent = []

    def send(tsap_id, payload):
        sent.append((tsap_id, payload))
        return {"success": True, "mode": "live", "queued": 1, "sent": 1}

    return sent, send


def _row(tsap_id, at, kind="interest_received", record_id="r1", mode="live"):
    return {"tsap_id": tsap_id, "kind": kind, "mode": mode,
            "payload": {"record_id": record_id}, "at": at.isoformat()}


def _member(**extra):
    base = {"tsap_id": "TSAP-T-1", "phone": "9300000000"}
    base.update(extra)
    return base


def test_flag_off_sends_nothing():
    sent, send = _recorder()
    push_events.configure(send=send)
    out = push_events.notify("interest_received", _member(), record_id="req-1", now=MIDDAY, env={})
    assert out["sent"] is False
    assert out["reason"] == "flag_off"
    assert sent == []


def test_activity_on_by_default_and_match_off():
    assert push_events.prefs_for({}) == {"activity": True, "match": False, "security": True}


def test_category_off_silences_only_that_category():
    sent, send = _recorder()
    push_events.configure(send=send)
    member = _member(push_prefs={"activity": False})
    out = push_events.notify("interest_received", member, record_id="req-1", now=MIDDAY, env=FLAG)
    assert out["reason"] == "pref_off"
    assert sent == []
    # The member's own security mail is a different category and still goes.
    out2 = push_events.notify("security", member, record_id="pw-1", now=MIDDAY, env=FLAG)
    assert out2["sent"] is True


def test_blocked_pair_is_never_announced():
    sent, send = _recorder()
    push_events.configure(send=send, blocked=lambda a, b: True)
    out = push_events.notify("interest_received", _member(), actor={"tsap_id": "TSAP-T-2"},
                             record_id="req-1", now=MIDDAY, env=FLAG)
    assert out["reason"] == "blocked_pair"
    assert sent == []


def test_block_check_failure_fails_closed():
    def boom(a, b):
        raise RuntimeError("store unavailable")

    sent, send = _recorder()
    push_events.configure(send=send, blocked=boom)
    out = push_events.notify("interest_received", _member(), actor={"tsap_id": "TSAP-T-2"},
                             record_id="req-1", now=MIDDAY, env=FLAG)
    assert out["reason"] == "block_check_failed"
    assert sent == []


def test_hidden_actor_is_not_announced():
    """The recipient would open the app and find nothing they are entitled to see."""
    sent, send = _recorder()
    push_events.configure(send=send, visible=lambda profile: False)
    out = push_events.notify("interest_received", _member(), actor={"tsap_id": "TSAP-T-2"},
                             record_id="req-1", now=MIDDAY, env=FLAG)
    assert out["reason"] == "actor_not_visible"
    assert sent == []


def test_digest_opt_out_stops_match_mail_but_not_activity():
    sent, send = _recorder()
    push_events.configure(send=send, opted_out=lambda user: True)
    member = _member(push_prefs={"match": True})
    assert push_events.notify("match_digest", member, record_id="d1", now=MIDDAY,
                              env=FLAG)["reason"] == "opted_out"
    assert push_events.notify("interest_received", member, record_id="req-9", now=MIDDAY,
                              env=FLAG)["sent"] is True


def test_quiet_hours_hold_activity_but_not_security():
    # 17:00 UTC is 22:30 IST.
    late = datetime(2026, 12, 20, 17, 0)
    sent, send = _recorder()
    push_events.configure(send=send)
    assert push_events.notify("interest_received", _member(), record_id="req-1", now=late,
                              env=FLAG)["reason"] == "quiet_hours"
    assert push_events.notify("security", _member(), record_id="pw-1", now=late,
                              env=FLAG)["sent"] is True


def test_quiet_hours_wrap_past_midnight():
    # 02:30 UTC is 08:00 IST, the first minute that is no longer quiet.
    assert push_events.in_quiet_hours(datetime(2026, 12, 20, 2, 29)) is True
    assert push_events.in_quiet_hours(datetime(2026, 12, 20, 2, 30)) is False
    assert push_events.in_quiet_hours(datetime(2026, 12, 20, 15, 29)) is False
    assert push_events.in_quiet_hours(datetime(2026, 12, 20, 15, 30)) is True


def test_daily_cap_stops_the_fourth():
    rows = [_row("TSAP-T-1", MIDDAY - timedelta(hours=h)) for h in (4, 3, 2)]
    sent, send = _recorder()
    push_events.configure(send=send, queue=lambda: rows)
    out = push_events.notify("interest_received", _member(), record_id="req-4", now=MIDDAY, env=FLAG)
    assert out["reason"] == "daily_cap"
    assert sent == []


def test_minimum_gap_between_pushes():
    rows = [_row("TSAP-T-1", MIDDAY - timedelta(minutes=20))]
    sent, send = _recorder()
    push_events.configure(send=send, queue=lambda: rows)
    out = push_events.notify("interest_received", _member(), record_id="req-2", now=MIDDAY, env=FLAG)
    assert out["reason"] == "min_gap"
    assert sent == []


def test_preview_entries_do_not_consume_the_allowance():
    """Nothing left the box in preview mode, so it must not count as a send."""
    rows = [_row("TSAP-T-1", MIDDAY - timedelta(minutes=5), mode="preview")]
    sent, send = _recorder()
    push_events.configure(send=send, queue=lambda: rows)
    out = push_events.notify("interest_received", _member(), record_id="req-3", now=MIDDAY, env=FLAG)
    assert out["sent"] is True


def test_same_record_is_announced_once():
    rows = [_row("TSAP-T-1", MIDDAY - timedelta(hours=5), record_id="req-1")]
    sent, send = _recorder()
    push_events.configure(send=send, queue=lambda: rows)
    out = push_events.notify("interest_received", _member(), record_id="req-1", now=MIDDAY, env=FLAG)
    assert out["reason"] == "duplicate"
    assert sent == []


def test_one_match_push_per_day():
    rows = [_row("TSAP-T-1", MIDDAY - timedelta(hours=2), kind="match_digest", record_id="d0")]
    sent, send = _recorder()
    push_events.configure(send=send, queue=lambda: rows)
    out = push_events.notify("match_digest", _member(push_prefs={"match": True}), record_id="d1",
                             now=MIDDAY, env=FLAG)
    assert out["reason"] == "one_match_push_per_day"


def test_payload_carries_the_record_and_no_third_party_detail():
    sent, send = _recorder()
    push_events.configure(send=send)
    actor = {"tsap_id": "TSAP-T-2", "full_name": "Ravi Kumar", "phone": "9876543210",
             "caste": "Kamma", "district": "Guntur"}
    out = push_events.notify("interest_received", _member(), actor=actor, record_id="req-7",
                             now=MIDDAY, env=FLAG)
    assert out["sent"] is True
    _tsap, payload = sent[0]
    assert payload["record_id"] == "req-7"
    blob = (payload["title"] + " " + payload["body"] + " " + str(payload["i18n"]))
    for leaked in ("Ravi", "9876543210", "Kamma", "Guntur"):
        assert leaked not in blob
    assert payload["url"].startswith("/")


def test_no_profile_view_kind_exists():
    """A "someone viewed you" push would give away the paid who-viewed feature."""
    assert "profile_viewed" not in push_events.KINDS
    assert "view" not in " ".join(push_events.KINDS)


def test_clean_prefs_rejects_guesses():
    assert push_events.clean_prefs({"match": "false"})["success"] is False
    assert push_events.clean_prefs({"everything": True})["success"] is False
    ok = push_events.clean_prefs({"match": True}, {"activity": True, "match": False, "security": True})
    assert ok["success"] is True
    assert ok["prefs"] == {"activity": True, "match": True, "security": True}


def test_match_digest_uses_the_digest_engines_queue():
    sent, send = _recorder()
    push_events.configure(send=send)

    def batch():
        return {"queue": [{"tsap_id": "TSAP-T-1", "dedup_key": "k1", "matches_count": 3,
                           "saved_hits": 0, "interests_received": 0}]}

    out = push_events.match_digest([_member(push_prefs={"match": True})], [], batch,
                                   now=MIDDAY, env=FLAG)
    assert out["sent"] == 1
    assert "3" in sent[0][1]["body"]


def test_unknown_kind_is_refused():
    sent, send = _recorder()
    push_events.configure(send=send)
    out = push_events.notify("profile_viewed", _member(), record_id="v1", now=MIDDAY, env=FLAG)
    assert out["reason"] == "unknown_kind"
    assert sent == []

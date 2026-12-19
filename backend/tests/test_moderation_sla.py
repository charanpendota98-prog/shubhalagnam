"""The published SLA, the waiting clock and the monthly summary.

Every figure in the summary is counted from stored rows, and the same clock
arithmetic serves the member's view and the reviewer's queue.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import moderation_sla as S  # noqa: E402


def _iso(dt):
    return dt.isoformat(timespec="seconds")


NOW = datetime(2026, 12, 16, 12, 0, 0)


def test_the_published_numbers_are_the_ones_the_copy_quotes():
    published = S.sla()
    assert published["report_first_response_hours"] == S.REPORT_FIRST_RESPONSE_HOURS
    assert published["appeal_decision_days"] == S.APPEAL_DECISION_DAYS
    assert str(S.REPORT_ACK_HOURS) in published["message_en"]
    assert str(S.REPORT_ACK_HOURS) in published["message_telugu"]
    assert str(S.REPORT_FIRST_RESPONSE_HOURS) in published["message_en"]
    assert str(S.APPEAL_DECISION_DAYS) in published["message_en"]
    assert str(S.APPEAL_DECISION_DAYS) in published["appeal_next_step_en"]
    assert published["message_telugu"] and published["appeal_next_step_telugu"]


def test_the_clock_counts_days_and_hours_and_says_when_it_is_overdue():
    open_short = S.wait_clock(_iso(NOW - timedelta(hours=5)), limit_hours=72, now=NOW)
    assert open_short["known"] is True
    assert open_short["hours"] == 5.0
    assert open_short["overdue"] is False
    assert "5 hours" in open_short["text_en"]

    open_long = S.wait_clock(_iso(NOW - timedelta(days=2, hours=4)), limit_hours=72, now=NOW)
    assert open_long["hours"] == 52.0
    assert "2 days 4 hours" in open_long["text_en"]
    assert open_long["overdue"] is False

    overdue = S.wait_clock(_iso(NOW - timedelta(days=9)), limit_hours=7 * 24, now=NOW)
    assert overdue["overdue"] is True
    assert overdue["hours_left"] < 0
    assert "9 days" in overdue["text_en"]
    assert "9 రోజుల" in overdue["text_te"]


def test_an_unusable_timestamp_says_unknown_rather_than_guessing():
    for value in ("", None, "not-a-date"):
        clock = S.wait_clock(value, limit_hours=72, now=NOW)
        assert clock["known"] is False
        assert clock["hours"] is None
        assert clock["overdue"] is False
        assert "unknown" in clock["text_en"]


def test_the_monthly_summary_counts_only_what_is_in_the_month():
    reports = [
        # in month, resolved inside the 72h window
        {"id": "R1", "status": "resolved", "action": "hide", "at": _iso(NOW - timedelta(days=10)),
         "resolved_at": _iso(NOW - timedelta(days=9, hours=12))},
        # in month, resolved late (outside the window)
        {"id": "R2", "status": "resolved", "action": "ban", "at": _iso(NOW - timedelta(days=8)),
         "resolved_at": _iso(NOW - timedelta(days=1))},
        # open and overdue
        {"id": "R3", "status": "open", "at": _iso(NOW - timedelta(days=6))},
        # open, inside the window
        {"id": "R4", "status": "open", "at": _iso(NOW - timedelta(hours=3))},
        # previous month: must not be counted as received this month
        {"id": "R0", "status": "open", "at": _iso(NOW - timedelta(days=45))},
    ]
    appeals = [
        {"id": "A1", "status": "resolved", "resolution": "overturned",
         "created_at": _iso(NOW - timedelta(days=12)), "resolved_at": _iso(NOW - timedelta(days=5))},
        {"id": "A2", "status": "resolved", "resolution": "upheld",
         "created_at": _iso(NOW - timedelta(days=9)), "resolved_at": _iso(NOW - timedelta(days=2))},
        {"id": "A3", "status": "open", "created_at": _iso(NOW - timedelta(days=9))},
    ]
    summary = S.monthly_summary(reports, appeals, "2026-12", now=NOW)

    assert summary["month"] == "2026-12"
    assert summary["reports"]["received"] == 4          # R1..R4, not the 45-day-old row
    assert summary["reports"]["resolved"] == 2
    assert summary["reports"]["by_action"] == {"hide": 1, "ban": 1}
    assert summary["reports"]["within_sla"] == 1
    assert summary["reports"]["within_sla_percent"] == 50.0
    assert summary["reports"]["median_first_response_hours"] == 90.0  # 12h and 168h
    assert summary["reports"]["open_backlog"] == 3
    assert summary["reports"]["open_overdue"] == 2      # R3 and the 45-day-old row
    assert summary["appeals"]["received"] == 3   # A1, A2 and the still-open A3
    assert summary["appeals"]["decided"] == 2
    assert summary["appeals"]["by_outcome"] == {"overturned": 1, "upheld": 1}
    assert summary["appeals"]["average_wait_days"] == 7.0
    assert summary["appeals"]["open_backlog"] == 1
    assert summary["appeals"]["open_overdue"] == 1
    assert summary["generated_at"] == _iso(NOW)


def test_an_empty_month_is_zero_not_none():
    summary = S.monthly_summary([], [], "2026-12", now=NOW)
    assert summary["reports"]["received"] == 0
    assert summary["reports"]["resolved"] == 0
    assert summary["reports"]["within_sla_percent"] is None
    assert summary["appeals"]["average_wait_days"] is None
    assert summary["reports"]["open_backlog"] == 0

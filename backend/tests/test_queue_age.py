"""Queue age: how many are waiting, and for how long.

Synthetic records only. Every dict here is written in this test; no member data
is read.

What the tests hold:
  - a pending photo's own upload time is its clock, not the profile's creation;
  - a record with no readable timestamp is still counted, and cannot invent an
    age or hide the oldest real one;
  - a member can be pending twice, once on each queue, and each queue reports
    its own age;
  - the log line carries counts and ages and nothing that identifies a member.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import queue_age  # noqa: E402

NOW = datetime(2026, 12, 18, 8, 0, 0)


def _ago(hours: float) -> str:
    return (NOW - timedelta(hours=hours)).isoformat()


def test_empty_queues_report_zero_and_no_age():
    snap = queue_age.snapshot([], NOW)
    assert snap["photos_pending"] == 0
    assert snap["profiles_pending"] == 0
    assert snap["oldest_photo_hours"] is None
    assert snap["oldest_profile_hours"] is None
    assert queue_age.log_line(snap) == (
        "[QUEUE] photos_pending=0 oldest_photo_h=None "
        "profiles_pending=0 oldest_profile_h=None"
    )


def test_photo_uses_its_own_upload_time_not_the_profile_creation():
    """A profile approved months ago can still have replaced its photo yesterday."""
    users = [
        {"tsap_id": "T1", "created_at": _ago(24 * 200), "photo_status": "pending",
         "photo_uploaded_at": _ago(2)},
        {"tsap_id": "T2", "created_at": _ago(24 * 100), "photo_status": "pending",
         "photo_uploaded_at": _ago(30)},
    ]
    snap = queue_age.snapshot(users, NOW)
    assert snap["photos_pending"] == 2
    assert snap["photos_pending_dated"] == 2
    assert snap["oldest_photo_hours"] == 30.0


def test_missing_photo_upload_time_falls_back_to_creation():
    users = [{"tsap_id": "T1", "created_at": _ago(48), "photo_status": "pending"}]
    snap = queue_age.snapshot(users, NOW)
    assert snap["photos_pending_dated"] == 1
    assert snap["oldest_photo_hours"] == 48.0


def test_unreadable_timestamp_is_counted_but_never_dated():
    """One bad record can neither hide the queue's age nor invent one."""
    users = [
        {"tsap_id": "T1", "photo_status": "pending", "photo_uploaded_at": "not a date"},
        {"tsap_id": "T2", "photo_status": "pending", "photo_uploaded_at": ""},
        {"tsap_id": "T3", "photo_status": "pending", "photo_uploaded_at": _ago(5)},
    ]
    snap = queue_age.snapshot(users, NOW)
    assert snap["photos_pending"] == 3
    assert snap["photos_pending_dated"] == 1
    assert snap["oldest_photo_hours"] == 5.0


def test_approved_photos_are_not_in_the_queue():
    users = [
        {"tsap_id": "T1", "photo_status": "approved", "photo_uploaded_at": _ago(500)},
        {"tsap_id": "T2", "photo_status": "rejected", "photo_uploaded_at": _ago(400)},
        {"tsap_id": "T3", "photo_status": "pending", "photo_uploaded_at": _ago(3)},
    ]
    snap = queue_age.snapshot(users, NOW)
    assert snap["photos_pending"] == 1
    assert snap["oldest_photo_hours"] == 3.0


def test_the_two_queues_have_separate_ages():
    """Approving a photo does not approve a profile, so the waits differ."""
    users = [{"tsap_id": "T1", "created_at": _ago(72), "status": "pending",
              "photo_status": "approved", "photo_uploaded_at": _ago(80)}]
    snap = queue_age.snapshot(users, NOW)
    assert snap["photos_pending"] == 0
    assert snap["profiles_pending"] == 1
    assert snap["oldest_profile_hours"] == 72.0
    assert snap["oldest_photo_hours"] is None


def test_a_timezone_aware_timestamp_is_understood():
    aware = (NOW.replace(tzinfo=timezone.utc) - timedelta(hours=10)).isoformat()
    users = [{"tsap_id": "T1", "photo_status": "pending", "photo_uploaded_at": aware}]
    snap = queue_age.snapshot(users, NOW)
    assert snap["oldest_photo_hours"] == 10.0


def test_a_future_timestamp_reads_as_zero_not_negative():
    users = [{"tsap_id": "T1", "photo_status": "pending", "photo_uploaded_at": _ago(-5)}]
    assert queue_age.snapshot(users, NOW)["oldest_photo_hours"] == 0.0


def test_junk_input_never_raises():
    assert queue_age.snapshot(None, NOW)["photos_pending"] == 0
    assert queue_age.snapshot([None, "x", 3, {}], NOW)["profiles_pending"] == 1


def test_the_log_line_carries_no_member_identifier():
    users = [{"tsap_id": "TSAP-SECRET-1", "phone": "6304996088", "full_name": "Cherry",
              "created_at": _ago(10), "photo_status": "pending", "photo_uploaded_at": _ago(9),
              "status": "pending"}]
    line = queue_age.log_line(queue_age.snapshot(users, NOW))
    assert "TSAP-SECRET-1" not in line
    assert "6304996088" not in line
    assert "Cherry" not in line
    assert line.startswith("[QUEUE] ")
    assert "photos_pending=1" in line and "oldest_photo_h=9.0" in line

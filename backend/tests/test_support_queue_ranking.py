"""The staff queue shows an unanswered ticket first, and says how many are waiting.

The defect this covers is not that the queue is hard to read. It is that "unanswered" existed
only as the ABSENCE of a last reply, in a list ordered by creation time and cut at the newest 50 -
so a ticket nobody had written on looked exactly like one that had been handled, and the oldest
ticket fell out of the panel entirely when the 51st arrived. Rank at the source, because the panel
renders the list in the order it arrives.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("support-queue-ranking")
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402

import support_bot_store as STORE  # noqa: E402


def _ticket(tid, at, status="open", replies=0, topic="other"):
    return {
        "id": tid, "at": at, "sid": "sid-" + tid, "topic": topic, "note": "note for " + tid,
        "status": status, "turns": [], "staff_visible": True, "tsap_id": "", "reachable": False,
        "contact": "", "email_accepted": False, "email_to": "", "email_detail": "",
        "replies": [{"at": at, "author": "staff", "text": "answer %d" % i} for i in range(replies)],
    }


def _store(tickets):
    STORE.reset_for_tests()
    if os.path.exists(STORE._path()):
        os.remove(STORE._path())
    st = STORE._load()
    st["tickets"] = list(tickets)
    assert STORE._save(st)


@pytest.fixture(autouse=True)
def _clean():
    yield
    STORE.reset_for_tests()
    if os.path.exists(STORE._path()):
        os.remove(STORE._path())


def test_a_ticket_nobody_answered_arrives_first_even_when_it_is_the_oldest():
    _store([
        _ticket("SB-OLD-OPEN", "2026-12-20T09:00:00Z"),
        _ticket("SB-MID-CLOSED", "2026-12-26T09:00:00Z", status="closed", replies=1),
    ])
    ov = STORE.overview()
    assert [t["id"] for t in ov["tickets"]] == ["SB-OLD-OPEN", "SB-MID-CLOSED"]


def test_the_three_bands_are_unanswered_then_in_progress_then_closed():
    _store([
        _ticket("SB-C", "2026-12-22T09:00:00Z", status="closed", replies=2),
        _ticket("SB-B", "2026-12-23T09:00:00Z", status="in_progress", replies=1),
        _ticket("SB-A", "2026-12-24T09:00:00Z"),
        _ticket("SB-A2", "2026-12-21T09:00:00Z"),
    ])
    ov = STORE.overview()
    assert [t["id"] for t in ov["tickets"]] == ["SB-A2", "SB-A", "SB-B", "SB-C"]


def test_a_reply_alone_marks_a_ticket_answered_even_if_its_status_was_never_moved():
    _store([
        _ticket("SB-REPLIED", "2026-12-19T09:00:00Z", status="open", replies=1),
        _ticket("SB-SILENT", "2026-12-25T09:00:00Z"),
    ])
    ov = STORE.overview()
    assert [t["id"] for t in ov["tickets"]] == ["SB-SILENT", "SB-REPLIED"]
    assert ov["unanswered_count"] == 1


def test_the_counts_and_the_oldest_are_reported_for_the_whole_queue():
    _store([
        _ticket("SB-1", "2026-12-18T09:00:00Z"),
        _ticket("SB-2", "2026-12-19T09:00:00Z"),
        _ticket("SB-3", "2026-12-20T09:00:00Z", status="in_progress", replies=1),
        _ticket("SB-4", "2026-12-21T09:00:00Z", status="closed", replies=1),
    ])
    ov = STORE.overview()
    assert ov["open_count"] == 3
    assert ov["unanswered_count"] == 2
    assert ov["oldest_open_at"] == "2026-12-18T09:00:00Z"
    assert ov["oldest_unanswered_at"] == "2026-12-18T09:00:00Z"


def test_the_oldest_unanswered_survives_the_cap():
    many = [_ticket("SB-CLOSED-%02d" % i, "2026-12-26T%02d:00:00Z" % (i % 24), status="closed", replies=1)
            for i in range(60)]
    _store([_ticket("SB-WAITING", "2026-12-01T09:00:00Z")] + many)
    ov = STORE.overview(limit=5)
    ids = [t["id"] for t in ov["tickets"]]
    assert ids[0] == "SB-WAITING"
    assert len(ids) == 5, "the cap still holds"
    assert ov["unanswered_count"] == 1, "the count is over every ticket, not over the slice"


def test_an_empty_queue_reports_zero_rather_than_failing():
    _store([])
    ov = STORE.overview()
    assert ov["tickets"] == []
    assert ov["open_count"] == 0 and ov["unanswered_count"] == 0
    assert ov["oldest_open_at"] == "" and ov["oldest_unanswered_at"] == ""


def test_the_existing_projection_fields_are_still_there():
    _store([_ticket("SB-1", "2026-12-20T09:00:00Z")])
    ov = STORE.overview()
    for key in ("killed", "retention_days", "turns_kept", "off_topic_count", "daily",
                "top_unanswered", "thumbs_down", "tickets"):
        assert key in ov, key
    for key in ("id", "at", "topic", "status", "replies", "called_at", "called_by", "contact"):
        assert key in ov["tickets"][0], key

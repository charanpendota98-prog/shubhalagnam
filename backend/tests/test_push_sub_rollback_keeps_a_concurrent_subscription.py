"""A subscription made while a push write is failing must survive that write's rollback.

push_unsubscribe and push_notify both snapshot PUSH_SUBS, change it, save, and on a failed
save restore the snapshot with ``PUSH_SUBS[:] = previous``. That is atomic under the GIL but
still replaces the whole list, so a subscription that landed between the snapshot and the
rollback is deleted. Nothing tells that member: they pressed "alerts on", the request looked
successful to whoever handled it, and the match alerts simply never arrive.

push_notify's queue rollback had the same shape in a sharper form: ``del
PUSH_QUEUE[queue_before:]`` deletes everything after the snapshot, including an alert another
request queued while this one was saving.

SEAMS. ``save_push`` is replaced because it is the failing write the routes react to, and it
is where a concurrent subscription is committed. Nothing else is stubbed: the filter, the
rollback and the return value are the real code. The stub appends on its first call only,
and each test asserts how many times it ran and how many times it appended, so a future edit
that makes the instrument manufacture the answer is caught rather than believed.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from test_storage import isolate_test_stores

isolate_test_stores("push-rollback-merge")
os.environ.update(APP_ENV="test", TSAP_AUTH_MODE="enforce")

import advanced11 as A11  # noqa: E402


def _sub(sub_id: str, tsap_id: str, endpoint: str) -> dict:
    return {"sub_id": sub_id, "tsap_id": tsap_id, "endpoint": endpoint,
            "keys": {"p256dh": "harness-key", "auth": "harness-auth"}, "ua": "harness",
            "created_at": "2026-12-22T00:00:00", "updated_at": "2026-12-22T00:00:00",
            "fail_count": 0}


def test_unsubscribe_keeps_a_subscription_made_while_its_save_failed(monkeypatch):
    A11.PUSH_SUBS.clear()
    A11.PUSH_QUEUE.clear()
    A11.PUSH_SUBS.extend([_sub("PUSH-00001", "T1", "https://push.example/a"),
                          _sub("PUSH-00002", "T2", "https://push.example/b")])

    calls = {"save": 0, "appends": 0}

    def save_that_fails_with_a_new_subscription_inside_it():
        calls["save"] += 1
        if calls["save"] == 1:
            # A member turns alerts on in another request, inside this one's window.
            A11.PUSH_SUBS.append(_sub("PUSH-00003", "T3", "https://push.example/c"))
            calls["appends"] += 1
        return False

    monkeypatch.setattr(A11, "save_push", save_that_fails_with_a_new_subscription_inside_it)

    result = A11.push_unsubscribe(tsap_id="", endpoint="https://push.example/a")

    assert result["success"] is False
    assert result["reason"] == "persistence_failed"
    assert calls == {"save": 1, "appends": 1}, "the stub ran or appended a different number of times"

    ids = [s["sub_id"] for s in A11.PUSH_SUBS]
    assert ids == ["PUSH-00001", "PUSH-00002", "PUSH-00003"], (
        "the rollback replaced PUSH_SUBS with its pre-state, so the subscription made during "
        "the failed save was deleted: " + repr(ids))


def test_notify_keeps_a_subscription_and_a_queued_alert_made_during_its_failed_save(monkeypatch):
    A11.PUSH_SUBS.clear()
    A11.PUSH_QUEUE.clear()
    A11.PUSH_SUBS.append(_sub("PUSH-00010", "TSAP-1", "https://push.example/x"))

    calls = {"save": 0, "appends": 0}

    def save_that_fails_with_a_concurrent_write_inside_it():
        calls["save"] += 1
        if calls["save"] == 1:
            A11.PUSH_SUBS.append(_sub("PUSH-00011", "T9", "https://push.example/y"))
            A11.PUSH_QUEUE.append({"queue_id": "PQ-OTHER", "tsap_id": "T9", "payload": {},
                                   "targets": 0, "attempted": 0, "sent": 0, "failed": 0,
                                   "mode": "preview", "at": "2026-12-22T00:00:00"})
            calls["appends"] += 1
        return False

    monkeypatch.setattr(A11, "save_push", save_that_fails_with_a_concurrent_write_inside_it)

    result = A11.push_notify("TSAP-1", "New match", "A new profile matches your preferences")

    assert result["success"] is False
    assert result["reason"] == "persistence_failed"
    assert calls == {"save": 1, "appends": 1}, "the stub ran or appended a different number of times"

    sub_ids = [s["sub_id"] for s in A11.PUSH_SUBS]
    assert sub_ids == ["PUSH-00010", "PUSH-00011"], (
        "the rollback replaced PUSH_SUBS with its pre-state, so the subscription made during "
        "the failed save was deleted: " + repr(sub_ids))

    queue_ids = [q["queue_id"] for q in A11.PUSH_QUEUE]
    assert queue_ids == ["PQ-OTHER"], (
        "the rollback truncated the queue tail, which deleted an alert another request queued "
        "during the failed save (this run's own entry is the one that must go): " + repr(queue_ids))

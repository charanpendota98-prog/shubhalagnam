"""A second caller waits its turn instead of being told our photo check failed.

The gate takes one child at a time and must keep doing so: two ~170 MiB children at once can
OOM the box, which is why the lock exists. What changes is the loser's answer. It used to be
immediate - acquire(blocking=False) returned False and the member read "our photo check could
not run", which was true and useless, because the upload had been refused for a lock.

Measured before the change (two processes, 15 calls each, 25 Dec): one 15/15 FACE_ELIGIBLE, the
other 15/15 FACE_CHECK_UNAVAILABLE. Total for whoever loses, not intermittent.

These tests use a stubbed child, so they are about the gate, not about OpenCV.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import photo_face  # noqa: E402
import photo_gate  # noqa: E402

_PAYLOAD = json.dumps({"faces": 1, "w": 1000, "h": 800, "box": [10, 10, 200, 200]}).encode()


class _SlowChild:
    """A child that takes `seconds` and never overlaps another child."""

    def __init__(self, seconds):
        self.seconds = seconds
        self.running = 0
        self.max_running = 0
        self.calls = 0
        self._lock = threading.Lock()

    def __call__(self, *a, **k):
        with self._lock:
            self.running += 1
            self.calls += 1
            self.max_running = max(self.max_running, self.running)
        try:
            time.sleep(self.seconds)
            return subprocess.CompletedProcess([], 0, _PAYLOAD, b"")
        finally:
            with self._lock:
                self.running -= 1


def _no_bypass(monkeypatch):
    monkeypatch.setattr(photo_face.sandbox_gates, "face_bypass_allowed", lambda: (False, "test"))


def test_second_caller_waits_and_still_gets_one_child_at_a_time(monkeypatch):
    _no_bypass(monkeypatch)
    child = _SlowChild(0.4)
    monkeypatch.setattr(photo_face.subprocess, "run", child)
    out = {}

    def call(tag, delay):
        time.sleep(delay)
        out[tag] = photo_face.check_photo_face(b"\xff\xd8fake")

    a = threading.Thread(target=call, args=("a", 0.0))
    b = threading.Thread(target=call, args=("b", 0.05))
    a.start(); b.start(); a.join(10); b.join(10)
    assert out["a"]["reason"] == "FACE_ELIGIBLE"
    # Before the change this was FACE_CHECK_UNAVAILABLE: the second caller failed the instant
    # the lock was held.
    assert out["b"]["reason"] == "FACE_ELIGIBLE"
    # And the safety property the lock exists for: never two children at once.
    assert child.max_running == 1


def test_the_wait_is_bounded_and_does_not_hang(monkeypatch):
    _no_bypass(monkeypatch)
    child = _SlowChild(1.2)
    monkeypatch.setattr(photo_face.subprocess, "run", child)
    monkeypatch.setattr(photo_face, "_GATE_WAIT_S", 0.2)
    out = {}

    def hold():
        out["holder"] = photo_face.check_photo_face(b"\xff\xd8fake")

    t = threading.Thread(target=hold)
    t.start()
    time.sleep(0.05)
    started = time.monotonic()
    out["waiter"] = photo_face.check_photo_face(b"\xff\xd8fake")
    waited = time.monotonic() - started
    t.join(10)
    assert out["holder"]["reason"] == "FACE_ELIGIBLE"
    assert out["waiter"]["reason"] == "FACE_CHECK_UNAVAILABLE"
    # Bounded: it gave up near its own budget, not after the 1.2 s child and not never.
    assert 0.15 <= waited < 0.9, waited


def test_the_cross_process_gate_waits_when_asked(monkeypatch):
    """The fd lock is the one that matters across gunicorn workers: two processes, not two
    threads. It still serialises; a caller that asks to wait gets the lock when it is freed."""
    first = photo_gate.acquire_photo_gate()
    assert first not in (None, -1), "precondition: the lock file is usable here"
    got = {}

    def wait_for_it():
        got["fd"] = photo_gate.acquire_photo_gate(wait_s=1.0)

    t = threading.Thread(target=wait_for_it)
    t.start()
    time.sleep(0.2)
    photo_gate.release_photo_gate(first)
    t.join(10)
    assert got["fd"] not in (None, -1)
    photo_gate.release_photo_gate(got["fd"])


def test_the_cross_process_gate_still_gives_up_when_the_wait_is_short():
    first = photo_gate.acquire_photo_gate()
    assert first not in (None, -1)
    got = {}

    def wait_briefly():
        got["fd"] = photo_gate.acquire_photo_gate(wait_s=0.05)

    t = threading.Thread(target=wait_briefly)
    t.start()
    time.sleep(0.2)
    photo_gate.release_photo_gate(first)
    t.join(10)
    assert got["fd"] is None

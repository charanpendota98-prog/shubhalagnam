"""A 503 from the face check must say WHICH path refused, and must not tell the member.

WHY: on 2026-12-20 /api/register answered 503 twice, 64 seconds apart, for one member
with the same 703,637-byte photo. Caddy stores no body and the backend logged nothing,
because four of the five refusal paths returned FACE_CHECK_UNAVAILABLE without a line.
Two paths were indistinguishable afterwards: the single-worker lock at _GATE (a second
caller does not wait) and the worker dying under its caps. This pins that each path now
carries its own code in the log and in the response body, that the sentence a member
reads is unchanged, and that an image rejection does not gain a code.

The retry advice deliberately does NOT vary by code yet: that needs new member-facing
copy in both languages, which is a product decision, not a diagnostic one.
"""
from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import photo_face  # noqa: E402

MEMBER_EN, MEMBER_TE = photo_face._MESSAGES["FACE_CHECK_UNAVAILABLE"]


def _refusal(data=b"\xff\xd8\xff"):
    return photo_face.check_photo_face(data)


def _assert_our_fault(verdict, code):
    assert verdict["reason"] == "FACE_CHECK_UNAVAILABLE", verdict
    assert verdict["code"] == code, verdict
    # the member sentence is the same one for every fault, and never names the fault
    assert verdict["en"] == MEMBER_EN
    assert verdict["te"] == MEMBER_TE
    assert code not in verdict["en"] and code not in verdict["te"]


def test_no_bytes_names_itself():
    _assert_our_fault(_refusal(b""), "BAD_INPUT_EMPTY")


def test_an_oversize_photo_names_itself():
    _assert_our_fault(_refusal(b"x" * (5 * 1024 * 1024 + 1)), "BAD_INPUT_SIZE")


def test_a_lock_collision_is_distinguishable_from_a_dead_worker():
    """The two paths that were indistinguishable on 2026-12-20 now read differently."""
    assert photo_face._GATE.acquire(blocking=False)
    try:
        _assert_our_fault(_refusal(), "LOCK_BUSY")
    finally:
        photo_face._GATE.release()


def test_a_missing_detector_names_itself(monkeypatch):
    monkeypatch.setattr(photo_face, "_MODEL", Path("/nonexistent/face_detection_yunet.onnx"))
    _assert_our_fault(_refusal(), "MODEL_MISSING")


def test_a_timeout_is_not_the_same_fault_as_a_crash(monkeypatch):
    def boom(*a, **k):
        raise subprocess.TimeoutExpired(cmd="worker", timeout=5)

    monkeypatch.setattr(photo_face.subprocess, "run", boom)
    _assert_our_fault(_refusal(), "WORKER_TIMEOUT")


def test_a_worker_exit_names_itself(monkeypatch):
    class P:
        returncode, stdout, stderr = 1, b"", b"MemoryError"

    monkeypatch.setattr(photo_face.subprocess, "run", lambda *a, **k: P())
    _assert_our_fault(_refusal(), "WORKER_EXIT")


def test_a_worker_error_names_itself(monkeypatch):
    class P:
        returncode, stdout, stderr = 0, b'{"error":"internal_thing"}', b""

    monkeypatch.setattr(photo_face.subprocess, "run", lambda *a, **k: P())
    _assert_our_fault(_refusal(), "WORKER_ERROR")


def test_an_unusable_face_count_names_itself(monkeypatch):
    class P:
        returncode, stdout, stderr = 0, b'{"faces":99999}', b""

    monkeypatch.setattr(photo_face.subprocess, "run", lambda *a, **k: P())
    _assert_our_fault(_refusal(), "WORKER_BAD_COUNT")


def test_an_image_rejection_does_not_gain_a_code():
    """The member's own photo is not an incident and must not look like one."""
    verdict = photo_face._failure("FACE_CHECK_IMAGE_TOO_SMALL")
    assert "code" not in verdict
    assert verdict["reason"] == "FACE_CHECK_IMAGE_TOO_SMALL"


def test_the_code_is_logged_once_per_refusal(capsys):
    photo_face.check_photo_face(b"")
    out = capsys.readouterr().out
    assert "FACE_CHECK_UNAVAILABLE code=BAD_INPUT_EMPTY" in out
    assert out.count("FACE_CHECK_UNAVAILABLE") == 1


def test_the_single_worker_gate_is_released_after_a_refusal():
    photo_face.check_photo_face(b"")
    assert photo_face._GATE.acquire(blocking=False), "the gate leaked on a refusal path"
    photo_face._GATE.release()

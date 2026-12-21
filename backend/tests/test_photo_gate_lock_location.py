"""Where the photo-check lock lives, and what happens when it cannot be opened.

On 2026-12-01 a fixed lock path in world-writable /tmp was created by one user. The backend
runs as another, could not open it, and acquire_photo_gate() returned None - the same value
it returns when another check is running. None means "defer to staff review", so for twenty
days every photo upload failed with FACE_CHECK_UNAVAILABLE and members were told their photo
was the problem. Nothing in the code said a word.

These tests pin both halves of the fix: the lock cannot be borrowed across users by default,
and a lock that cannot be opened says so instead of looking like ordinary contention.
"""
import errno
import importlib
import os
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import photo_gate  # noqa: E402


@pytest.fixture(autouse=True)
def restore_module():
    """Every test may reload the module with a different environment; put it back after."""
    env = dict(os.environ)
    yield
    os.environ.clear()
    os.environ.update(env)
    importlib.reload(photo_gate)


def reload_with(**env):
    for key in ("PHOTO_CHECK_LOCK", "MANA_VIVAHA_STATE_DIR"):
        os.environ.pop(key, None)
    for key, value in env.items():
        os.environ[key] = value
    return importlib.reload(photo_gate)


def test_default_lock_lives_in_the_service_owned_state_dir(tmp_path):
    gate = reload_with(MANA_VIVAHA_STATE_DIR=str(tmp_path))
    assert gate._LOCK_PATH == tmp_path / "photo-check.lock"
    assert gate.lock_location_problem() is None, gate.lock_location_problem()


def test_fallback_without_a_state_dir_cannot_be_borrowed_across_users():
    gate = reload_with()
    # The regression this pins: a fixed shared name in /tmp, which one user can create and
    # another then cannot open. A uid-keyed name cannot be inherited by a different user.
    assert gate._LOCK_PATH.name == "manavivaha-photo-check-%d.lock" % os.geteuid()
    assert gate._LOCK_PATH.parent == Path("/tmp")


def test_explicit_override_still_wins(tmp_path):
    target = tmp_path / "custom.lock"
    gate = reload_with(PHOTO_CHECK_LOCK=str(target), MANA_VIVAHA_STATE_DIR="/ignored")
    assert gate._LOCK_PATH == target


def test_empty_disables_the_file_lock():
    gate = reload_with(PHOTO_CHECK_LOCK="")
    assert gate._LOCK_PATH is None
    assert gate.acquire_photo_gate() == -1
    gate.release_photo_gate(-1)  # must stay a safe no-op


def test_lock_in_a_world_writable_directory_is_flagged(tmp_path):
    world = tmp_path / "shared"
    world.mkdir()
    world.chmod(0o777)
    gate = reload_with(PHOTO_CHECK_LOCK=str(world / "photo-check.lock"))
    problem = gate.lock_location_problem()
    assert problem and "world-writable" in problem, problem


def test_the_first_of_december_shape_is_reported_not_swallowed(tmp_path):
    """A lock file that exists and cannot be opened must not look like a busy lock."""
    target = tmp_path / "photo-check.lock"
    target.write_text("")
    target.chmod(0o000)
    gate = reload_with(PHOTO_CHECK_LOCK=str(target))
    assert gate.last_error() is None
    fd = gate.acquire_photo_gate()
    if os.geteuid() == 0:  # root opens anything; the shape cannot be reproduced as root
        pytest.skip("running as root: a 000 file is still openable")
    assert fd is None
    error = gate.last_error()
    assert error is not None, "an unopenable lock was swallowed: it will read as 'busy'"
    assert error["errno"] == errno.EACCES
    assert error["path"] == str(target)


def test_a_busy_lock_is_busy_and_says_nothing_about_errors(tmp_path):
    """Contention must stay silent: only a real failure is recorded."""
    target = tmp_path / "photo-check.lock"
    gate = reload_with(PHOTO_CHECK_LOCK=str(target))
    held = gate.acquire_photo_gate()
    assert held not in (None, -1)
    try:
        assert gate.acquire_photo_gate() is None
        assert gate.last_error() is None
    finally:
        gate.release_photo_gate(held)

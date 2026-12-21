"""Shared cross-process gate for on-server photo check children.

Both the face check and the text check spawn memory-heavy subprocesses
(~170 MiB peak RSS each on the 1GB Oracle VM). Two children at once could
OOM the site, so every photo check child across ALL backend processes must
hold this one file lock. This intentionally serializes face and text checks
across gunicorn/pm2 workers: under a burst, extra checks defer to staff
review (fail-open) instead of running concurrently. Non-blocking: if another
check is running, the caller defers to staff review, exactly like the
per-process semaphores.

Set PHOTO_CHECK_LOCK="" (empty) to disable the file lock and fall back to
the per-process locks only, e.g. after a VM upgrade to 2GB. Set
PHOTO_CHECK_LOCK to a custom path to relocate the lock file.
"""
import fcntl
import os
from pathlib import Path

# PHOTO_CHECK_LOCK still wins when it is set, and "" still disables the file lock. What changed
# is the default. It used to be a fixed path in world-writable /tmp, which meant two things: any
# local user could pre-create that name and deny the photo check to the whole site, and a test
# run as one user left a 0600 file the service could not open. The second was not theoretical:
# from 2026-12-01 to 2026-12-21 the live backend ran as manavivaha while
# /tmp/manavivaha-photo-check.lock was owned by ubuntu, so EVERY photo upload failed with
# FACE_CHECK_UNAVAILABLE and members were told their photo was the problem. The state directory
# is already created 0700 and owned by the service account, so the lock belongs there.
_LOCK_ENV = os.environ.get("PHOTO_CHECK_LOCK")
if _LOCK_ENV is None:
    _STATE_DIR = os.environ.get("MANA_VIVAHA_STATE_DIR", "").strip()
    _LOCK_ENV = (str(Path(_STATE_DIR) / "photo-check.lock") if _STATE_DIR
                 else "/tmp/manavivaha-photo-check.lock")
_LOCK_PATH = Path(_LOCK_ENV) if _LOCK_ENV else None


def acquire_photo_gate():
    """Return an open fd holding the exclusive lock, or None if busy.
    Returns -1 (always acquired, release-safe) when the lock is disabled."""
    if _LOCK_PATH is None:
        return -1
    try:
        fd = os.open(_LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o600)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def release_photo_gate(fd):
    if fd is None or fd == -1:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)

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
import errno
import fcntl
import time
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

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
    if _STATE_DIR:
        _LOCK_ENV = str(Path(_STATE_DIR) / "photo-check.lock")
    else:
        # No state dir. Fall back to /tmp, but keyed on the uid: a fixed name there was the
        # whole of the 2026-12-01 outage, where the file was created by one user and the
        # service runs as another, so every photo check failed to open it and members were
        # told their photo was the problem. A uid-keyed name cannot be inherited across
        # users, so the same fault cannot arrive through the fallback either.
        _LOCK_ENV = "/tmp/manavivaha-photo-check-%d.lock" % os.geteuid()
_LOCK_PATH = Path(_LOCK_ENV) if _LOCK_ENV else None


_LAST_ERROR = None

# How often a waiting caller re-tries the lock. Small enough that the handover costs
# milliseconds against a child that runs for a quarter of a second, large enough that a
# waiter is not spinning on the filesystem.
_POLL_S = 0.02


def last_error():
    """The last reason the lock could not be opened, or None.

    A lock that cannot be opened used to be indistinguishable from a lock that is busy:
    acquire_photo_gate() returned None for both, and None means "defer to staff review", so
    a broken path looked exactly like ordinary contention and the member was told their photo
    could not be checked. This keeps the return contract unchanged and makes the difference
    visible in the log and to a test.
    """
    return _LAST_ERROR


def lock_location_problem():
    """A sentence about why this lock path is a bad place, or None if it is fine.

    Called at import so the answer is in the log on the first request after a deploy, not
    twenty days later.
    """
    if _LOCK_PATH is None:
        return None
    parent = _LOCK_PATH.parent
    try:
        st = os.stat(parent)
    except OSError as exc:
        return "lock directory %s is not usable: %s" % (parent, exc.strerror or exc)
    if st.st_mode & 0o002:
        return ("lock directory %s is world-writable, so any local user can pre-create %s "
                "and deny the photo check to the service" % (parent, _LOCK_PATH.name))
    if st.st_uid != os.geteuid():
        return ("lock directory %s is owned by uid %d and this process is uid %d, so it "
                "cannot create its own lock there" % (parent, st.st_uid, os.geteuid()))
    return None


def _record_failure(exc):
    global _LAST_ERROR
    _LAST_ERROR = {"errno": getattr(exc, "errno", None), "path": str(_LOCK_PATH),
                   "error": getattr(exc, "strerror", None) or str(exc)}
    logger.warning("photo gate lock %s could not be opened: %s", _LOCK_PATH, _LAST_ERROR["error"])
    return None


def acquire_photo_gate(wait_s=0.0):
    """Return an open fd holding the exclusive lock, or None if busy.

    wait_s is the longest this call will wait for the lock before giving up; the default of
    0.0 keeps the old non-blocking contract for every existing caller. A caller that waits
    still runs one child at a time - the lock is not weakened, only the loser's answer
    changes from "our photo check failed" to "I waited my turn".
    Returns -1 (always acquired, release-safe) when the lock is disabled."""
    if _LOCK_PATH is None:
        return -1
    try:
        fd = os.open(_LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o600)
    except OSError as exc:
        return _record_failure(exc)
    deadline = time.monotonic() + max(0.0, float(wait_s))
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except OSError:
            if time.monotonic() >= deadline:
                os.close(fd)
                return None
            time.sleep(_POLL_S)


def release_photo_gate(fd):
    if fd is None or fd == -1:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


_PROBLEM = lock_location_problem()
if _PROBLEM:
    logger.warning("photo gate lock location: %s", _PROBLEM)

"""Test-suite isolation for the shared photo-check lock.

photo_gate resolves its lock path once, at import time, from PHOTO_CHECK_LOCK. Left unset, a
suite run leaves a lock file owned by whichever user ran it, and a service running as a
different user then cannot open it. That is not hypothetical: from 2026-12-01 to 2026-12-21
every photo upload on the live site failed because /tmp/manavivaha-photo-check.lock had been
created by a run as user ubuntu while the backend runs as manavivaha.

Setting it here, before any test module imports the application, means no run can create a
shared lock at a predictable path, whatever user it runs as and whatever order the modules
import in. Per-process, so parallel runs do not fight over one file.
"""
import os
import tempfile

os.environ.setdefault(
    "PHOTO_CHECK_LOCK",
    os.path.join(tempfile.gettempdir(), "manavivaha-photo-check-test-%d.lock" % os.getpid()),
)

# Environment variables a test needs belong in a fixture, not at module scope: every
# child process in the suite is built from os.environ, so a key set at import in one
# file reaches another file's children. See docs/SUBPROCESS-STARTUP-TESTS.md
# ("Pitfalls") for the run that made this real.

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

"""Cross-module isolation for the member store and the rate-limit buckets.

Why this exists: the backend suite passes one file per process and does not pass as a
suite. Measured on 7c789abd, one process: 91 failed, 1689 passed in 336s. The three
biggest clusters pass alone - test_enterprise_explicit_consent.py 58 passed, and 57 of
those fail in the combined run; test_growth_staff_surface.py 23 passed against 9 failed;
test_profile_contact_details.py 22 passed against 3 failed. So the failures are not in
those files, they are in what the file before them left behind.

Two kinds of leftover, both module-level:
  * main.DB_USERS - a file replaces or clears the store, so a later test's seeded member
    is gone and a route answers 404 "not found" where the test expects a 400 validation.
  * hardening._RL_BUCKETS - a file spends a bucket and the next file gets 429s from a
    limit it never touched.

The fixture snapshots the store when a module starts and puts it back when the module
ends, so each module begins from the state it imported (its own import-time seeds intact)
and cannot hand its mutations to the next one. Buckets are cleared at the end of every
module: they are per-run ephemeral, and a bucket that outlives the module that spent it
is never what a test means.
"""
import sys

import pytest


"""ONE FILE PER PROCESS IS NOT THE SAME SHAPE AS ONE PROCESS FOR THE WHOLE SUITE.

Everything below exists for the second shape: several test modules sharing a process, so
what one module leaves in main.DB_USERS or in a rate-limit bucket is still there when the
next one runs. The gate runs the first shape - `python -m pytest tests/test_x.py -q`, one
file, one process, then exit - where nothing can leak in from an earlier module because
there is no earlier module.

In that shape these fixtures were not repairing anything, they were causing damage: both
import the application (main, or hardening which main imports) before the module's own
fixtures have run, and every module in this suite that isolates its stores or sets its
test environment does it in a module-scoped fixture, expecting to be the first thing that
touches the app. Fifteen modules guard their isolation with `if "main" not in sys.modules`,
which was therefore never true, so they read the repository's own data_db.json instead of
a disposable store - and a module that sets MEMBER_COOKIE_SESSIONS in its fixture set it
for a process that had already frozen the flag off, so its requests went out signed out.

So in the one-file shape both fixtures step aside and let the module be the first importer,
which is the order every one of those modules was written for. The multi-module shape keeps
both fixtures exactly as they were.
"""


def _one_test_file_per_process():
    """True when this process was pointed at exactly one test file, as the gate does it."""
    targets = [a for a in sys.argv[1:] if not a.startswith("-")]
    return len(targets) == 1 and targets[0].endswith(".py")


ONE_FILE_PER_PROCESS = _one_test_file_per_process()


@pytest.fixture(autouse=True, scope="module")
def _isolate_module_state():
    from copy import deepcopy

    if ONE_FILE_PER_PROCESS:
        # Nothing earlier in this process to undo, and importing main here is what stopped
        # the module's own `if "main" not in sys.modules` isolation from ever running.
        yield
        return

    import main as M

    baseline = deepcopy(M.DB_USERS)
    # _MEMBER_TRAFFIC is the third leftover, and it was the one nobody reset. A module that
    # serves one member sets main._MEMBER_TRAFFIC["served"] = True and never puts it back, so
    # the next module's store-reload route answers 409 reload_refused_member_served where its
    # test expects 200 - a refusal about traffic that the module never sent. It is per-process
    # by design (the route refuses once this process has answered a member), so restoring it
    # between modules is the only thing that makes the multi-module shape mean what the
    # one-file-per-process gate means.
    traffic = deepcopy(getattr(M, "_MEMBER_TRAFFIC", None))
    try:
        yield
    finally:
        M.DB_USERS[:] = deepcopy(baseline)
        if traffic is not None and getattr(M, "_MEMBER_TRAFFIC", None) is not None:
            M._MEMBER_TRAFFIC.clear()
            M._MEMBER_TRAFFIC.update(deepcopy(traffic))
        try:
            import hardening

            hardening._RL_BUCKETS.clear()
        except Exception:
            pass


"""The enforced admin/staff keys are frozen at import; the environment is not.

hardening.py reads ADMIN_KEY and STAFF_KEY once, at module import, and enforces those
values for the whole process. A test module that writes its own value into os.environ and
then builds its request header from os.environ is therefore reading the value it wrote,
not the value the app is enforcing - so as soon as any earlier module has imported
hardening, its header carries a key the app has never seen and the route answers 403
where the test expects 200 (or 404, when a flag check sits behind the same guard).

Measured on 7c789abd after the store and bucket reset above: 30 failures remain in one
process, and 15 of them are a 403 where 200 was expected. This fixture makes the
environment say what is actually enforced before every test, so a module's own write
becomes harmless instead of load-bearing.
"""


@pytest.fixture(autouse=True)
def _environment_matches_enforced_keys():
    import os as _os

    if ONE_FILE_PER_PROCESS:
        # Same reason: importing hardening here freezes the flags the module sets in its
        # own fixture, which is how a module that asks for member cookie sessions got a
        # process that had already read the flag as off.
        yield
        return

    try:
        import hardening
    except Exception:
        yield
        return
    if hardening.ADMIN_KEY:
        _os.environ["ADMIN_KEY"] = hardening.ADMIN_KEY
    if hardening.STAFF_KEY:
        _os.environ["STAFF_KEY"] = hardening.STAFF_KEY
    yield

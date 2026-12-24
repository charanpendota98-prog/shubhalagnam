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
import pytest


@pytest.fixture(autouse=True, scope="module")
def _isolate_module_state():
    from copy import deepcopy

    import main as M

    baseline = deepcopy(M.DB_USERS)
    try:
        yield
    finally:
        M.DB_USERS[:] = deepcopy(baseline)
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

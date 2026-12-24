"""The guards module fixture puts the environment back, and the constants with it.

This file exists because the leak it guards was invisible for a day: the fixture in
test_member_endpoint_guards.py set five environment variables, imported hardening after
the update and restored nothing, and the only reason it did no visible harm is that one
of those five defaults to the same value it was being set to. A fixture that restores
its environment is invisible unless something proves the restore, so this drives the
fixture directly - set up, then teardown - and reads both layers afterwards.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hardening  # noqa: E402

VARS = ("APP_ENV", "ENV", "TSAP_AUTH_MODE", "OTP_DEV_MODE", "MEMBER_COOKIE_SESSIONS")


def _recompute():
    hardening.MEMBER_COOKIE_SESSIONS_OPT_OUT = hardening._flag("MEMBER_COOKIE_SESSIONS") in ("0", "false", "no", "off")
    hardening.MEMBER_COOKIE_SESSIONS = hardening.PRODUCTION or not hardening.MEMBER_COOKIE_SESSIONS_OPT_OUT


def test_the_guards_fixture_restores_the_five_variables_and_the_constants():
    import test_member_endpoint_guards as guards

    saved = {k: os.environ.get(k) for k in VARS}
    os.environ["MEMBER_COOKIE_SESSIONS"] = "0"   # a value the fixture will overwrite with "true"
    _recompute()
    before = {k: os.environ.get(k) for k in VARS}
    try:
        setup = guards.env.__wrapped__()
        next(setup)
        try:
            # The fixture really did change the environment it is about to restore.
            # Its constants are not asserted here: the fixture imports hardening after the
            # update, so they only follow when hardening is imported for the first time
            # inside it, which is exactly the accident the restore removes the need for.
            assert os.environ.get("MEMBER_COOKIE_SESSIONS") == "true"
        finally:
            setup.close()
        # Both layers: the variables, and the constants hardening computed from them at
        # import. Restoring only the first leaves the second true, which is the same leak
        # one layer down and the half that is easy to miss.
        assert {k: os.environ.get(k) for k in VARS} == before
        assert hardening.MEMBER_COOKIE_SESSIONS_OPT_OUT is True
        assert hardening.MEMBER_COOKIE_SESSIONS is False
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        _recompute()

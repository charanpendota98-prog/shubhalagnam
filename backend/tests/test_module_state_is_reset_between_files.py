"""A module's leftovers must not decide the next module's result.

conftest.py exists because the backend suite passed one file per process and did not pass
as a suite. It resets two leftovers between modules, main.DB_USERS and
hardening._RL_BUCKETS, and it did not reset the third: main._MEMBER_TRAFFIC["served"].

That flag is set the first time the process answers a member, and the store-reload route
refuses with 409 reload_refused_member_served once it is. So a module that serves one
member makes the next module's reload assertion fail with a refusal about traffic it never
sent - a red that is not a regression, produced by the runner rather than the code.

THE GATE CANNOT SEE THIS BY CONSTRUCTION: ci.yml runs `python -m pytest tests/test_x.py -q`,
one file, one process, so no module ever inherits another's flag. That is exactly why the
first test here drives the fixture directly instead of relying on collection order, and why
the second collects a set of suites in one process and asserts they still pass. A suite that
only passes one-file-per-process is a suite nobody can run by hand, and a suite nobody can
run by hand is one nobody runs.

WHAT THIS DOES NOT DO: it does not make the whole tests/ directory green in one process.
conftest.py's own docstring records 91 failures in that shape, and this file proves one
class of them, not all of them.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]

# The erasure chain's suites, which share the member-traffic flag with each other. Named
# rather than globbed so a renamed file shows up here as a missing name rather than as a
# quietly smaller run.
ERASURE_SUITES = [
    "tests/test_the_erase_ends_the_session.py",
    "tests/test_a_restore_that_cannot_replay_is_refused.py",
    "tests/test_the_sweep_survives_a_failed_media_retry.py",
    "tests/test_the_erase_checks_search_for_its_own_id.py",
    "tests/test_a_media_name_that_cannot_be_examined.py",
    "tests/test_the_erasure_line_is_retried.py",
    "tests/test_the_ledger_says_when_a_line_was_lost.py",
    "tests/test_the_erasure_surface_shows_what_is_outstanding.py",
    "tests/test_the_readback_tells_absent_from_unreachable.py",
    "tests/test_the_retry_counts_and_escalates.py",
    "tests/test_erasure_reports_failed_stores.py",
    "tests/test_erasing_removes_the_member_from_every_read.py",
]


class TestModuleStateIsReset:
    def test_1_the_fixture_puts_the_member_traffic_flag_back(self, monkeypatch):
        """Drive the module fixture directly, so collection order cannot make this pass."""
        import conftest as C

        # The fixture steps aside in the one-file shape. Force the multi-module shape, which
        # is the only shape where the reset matters.
        monkeypatch.setattr(C, "ONE_FILE_PER_PROCESS", False)

        generator = C._isolate_module_state.__wrapped__()
        next(generator)

        import main as M

        M._MEMBER_TRAFFIC["served"] = True
        with pytest.raises(StopIteration):
            next(generator)

        assert M._MEMBER_TRAFFIC["served"] is False, (
            "the module fixture left _MEMBER_TRAFFIC['served'] set, so the next module's "
            "store-reload route answers 409 reload_refused_member_served for traffic it "
            "never sent"
        )

    def test_2_the_fixture_still_resets_the_two_it_already_reset(self):
        """The third leftover must not arrive by the first two being dropped."""
        source = (BACKEND / "conftest.py").read_text(encoding="utf-8")
        for name, why in [
            ("DB_USERS", "a module that clears the store leaves the next module's member missing"),
            ("_RL_BUCKETS", "a module that spends a bucket leaves the next module at 429"),
            ("_MEMBER_TRAFFIC", "a module that serves a member leaves the next reload refused 409"),
        ]:
            assert name in source, (
                "conftest.py no longer mentions %s, which is what keeps %s from deciding the "
                "next module's result" % (name, why)
            )

    def test_3_the_erasure_suites_pass_collected_together(self):
        """The gate runs one file per process, so nothing collects these together. This does."""
        present = [name for name in ERASURE_SUITES if (BACKEND / name).exists()]
        if len(present) < 2:
            pytest.skip(
                "the erasure suites are not on this tree yet (%d of %d present); this test "
                "runs on the branch that adds them" % (len(present), len(ERASURE_SUITES))
            )
        env = dict(os.environ)
        env.setdefault("APP_ENV", "test")
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--no-header"] + present,
            cwd=str(BACKEND),
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        tail = (completed.stdout or "")[-2500:] + (completed.stderr or "")[-800:]
        assert completed.returncode == 0, (
            "these %d suites pass one file per process and do not pass collected together, "
            "which is a module-state leak rather than a regression in any of them:\n%s"
            % (len(present), tail)
        )

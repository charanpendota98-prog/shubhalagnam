"""A build that cannot replay the erasure ledger must not serve one that has lines.

The failure this guards is silent and looks healthy: the site boots, health is green, and every
member erased since the ledger existed is simply there again. So the guard refuses to start, and
the three cases below are the whole of it:

  1. ledger has lines, this build cannot replay them -> REFUSES, in terms an operator can act on.
  2. ledger is empty -> stays quiet, whatever this build can do. A fresh install has no deletions
     to honour, and refusing there would be a false alarm on every new box. This is the case that
     will be got wrong, because it is the one where the check does nothing and nothing is also
     what a broken check does.
  3. ledger has lines, this build can replay them -> stays quiet, and the replay runs.
"""
import asyncio
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
from test_storage import isolate_test_stores
isolate_test_stores("erasure-ledger-guard")
import erasure_ledger as LEDGER
import main as M

LINE = {"tsap_id": "MV-GUARD-001", "erased_at": "2026-12-24T00:00:00",
        "requested_at": "2026-12-10T00:00:00", "source": "test"}


def write_ledger_line():
    path = LEDGER.ledger_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(__import__("json").dumps(LINE) + "\n")
    return path


def clear_ledger():
    path = LEDGER.ledger_path()
    if os.path.exists(path):
        os.remove(path)


class TheBootGuard(unittest.TestCase):
    def setUp(self):
        self._real_occurrences = M._erasure_ledger_replay_occurrences
        clear_ledger()

    def tearDown(self):
        M._erasure_ledger_replay_occurrences = self._real_occurrences
        clear_ledger()

    def _run_startup(self):
        """Drive the real lifespan's startup half and return nothing; raises what it raises."""
        async def go():
            async with M._app_lifespan(M.app):
                pass
        asyncio.run(go())

    # 1. The case the guard exists for.
    def test_1_a_build_that_cannot_replay_refuses_when_the_ledger_has_lines(self):
        path = write_ledger_line()
        M._erasure_ledger_replay_occurrences = lambda path="": 0
        decision = M._erasure_ledger_boot_guard()
        self.assertFalse(decision["ok"], decision)
        self.assertEqual(decision["lines"], 1, decision)
        message = decision["message"]
        self.assertIn(path, message, "an operator has to be told which file")
        self.assertIn("1", message, "and how many lines it holds")
        self.assertIn("refus", message.lower(), message)
        with self.assertRaises(RuntimeError):
            self._run_startup()
        self.assertFalse(M.app.state.ready, "a refusing boot must not leave the app ready")

    # 2. The case that must never fire: nothing to honour, nothing to refuse.
    def test_2_an_empty_ledger_never_refuses_whatever_the_build_can_do(self):
        clear_ledger()
        M._erasure_ledger_replay_occurrences = lambda path="": 0
        decision = M._erasure_ledger_boot_guard()
        self.assertTrue(decision["ok"], decision)
        self.assertEqual(decision["lines"], 0, decision)

        open(LEDGER.ledger_path(), "w", encoding="utf-8").close()   # exists, and empty
        decision = M._erasure_ledger_boot_guard()
        self.assertTrue(decision["ok"], decision)
        self.assertEqual(decision["lines"], 0, decision)

    # 3. Lines and a build that can replay: quiet, and the lines are still there to replay.
    def test_3_lines_and_a_build_that_can_replay_stay_quiet(self):
        write_ledger_line()
        decision = M._erasure_ledger_boot_guard()
        self.assertTrue(decision["ok"], decision)
        self.assertTrue(decision["can_replay"], decision)
        self.assertEqual(decision["lines"], 1, decision)
        self.assertIn("replay", decision["reason"])
        self.assertEqual(len(LEDGER.entries()), 1, "the replay must still see the line")

    # 4. Not knowing is not the same as knowing the ledger is empty.
    def test_4_an_unreadable_ledger_with_no_replay_refuses(self):
        path = LEDGER.ledger_path()
        os.makedirs(path, exist_ok=True)   # a directory where the file should be: opening it raises
        M._erasure_ledger_replay_occurrences = lambda path="": 0
        try:
            decision = M._erasure_ledger_boot_guard()
        finally:
            os.rmdir(path)
        self.assertFalse(decision["ok"], decision)
        self.assertIn("could not be read", decision["message"])

    # 5. The guard reads the artefact's own source, and does not count its own text.
    def test_5_it_counts_the_replay_calls_in_a_source_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as handle:
            handle.write("x = 1\n")
            plain = handle.name
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as handle:
            handle.write("ERASURE_LEDGER.replay(DB_USERS, _erase_account_now)\n")
            one = handle.name
        try:
            self.assertEqual(M._erasure_ledger_replay_occurrences(plain), 0)
            self.assertEqual(M._erasure_ledger_replay_occurrences(one), 1)
            self.assertEqual(M._erasure_ledger_replay_occurrences("/nonexistent/main.py"), -1)
        finally:
            os.remove(plain)
            os.remove(one)
        # This build really does replay, so the guard's own needle must not be the only match.
        self.assertGreaterEqual(M._erasure_ledger_replay_occurrences(), 2)

    # 6. Case 2 at the real boot rather than at the decision: an empty ledger must let the app
    #    come up. This is the case where the check does nothing, and a check that wrongly refuses
    #    takes the whole site down - so it is proved on the app, not only on the function.
    def test_6_an_empty_ledger_lets_the_app_come_up(self):
        clear_ledger()
        M._erasure_ledger_replay_occurrences = lambda path="": 0
        from fastapi.testclient import TestClient
        with TestClient(M.app) as client:
            self.assertEqual(client.get("/api/health").status_code, 200)
            self.assertTrue(M.app.state.ready)

    # 7. A replay that RAISED refuses too, and this one overturns an earlier decision.
    #    Measured before it was written: two ledger lines, a raise on the second, and the first
    #    entry applied while the app served with health 200 - some members erased, some not, and
    #    the only record a log line pm2 shows as green.
    def test_7_a_replay_that_raised_refuses_rather_than_half_serving(self):
        write_ledger_line()
        real_replay = LEDGER.replay
        LEDGER.replay = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("replay exploded"))
        try:
            with self.assertRaises(RuntimeError):
                self._run_startup()
        finally:
            LEDGER.replay = real_replay
        self.assertFalse(M.app.state.ready, "a refusing boot must not leave the app ready")


if __name__ == "__main__":
    unittest.main(verbosity=2)

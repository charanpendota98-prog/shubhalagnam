"""The service owns its own file directories, and they are not in /tmp.

On 2026-12-20 every /api/og/* endpoint answered 500 on live. The service ran as
manavivaha, its preview cache was /tmp/previews owned by ubuntu, and `chmod 1777`
did not fix it because the sticky bit stops one user replacing another user's file.
The repair was a chown by hand, and /tmp is tmpfs, so a reboot would have undone it.

Two things are asserted here, and they are the two that failed:
  1. the default preview directory is under the directory this process owns, not /tmp;
  2. the directory is created by the process that writes into it, on demand.

The defaults are read in a child process with a clean environment, because both
paths are computed at import time and a test that reused an already-imported module
would assert nothing about the default.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest

BACKEND = os.path.dirname(os.path.abspath(__file__))


def run_child(code: str, env_extra: dict) -> str:
    env = {k: v for k, v in os.environ.items()
           if k not in {"PREVIEW_DIR", "MANA_VIVAHA_STATE_DIR", "MANA_VIVAHA_APP_STATE_DIR",
                        "MANA_VIVAHA_MEDIA_DIR"}}
    env.update(env_extra)
    env["PYTHONPATH"] = BACKEND
    proc = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env=env,
                          capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise AssertionError(proc.stderr[-2000:] or proc.stdout[-2000:])
    return proc.stdout.strip()


class PreviewDirectoryTest(unittest.TestCase):
    def test_default_preview_dir_is_under_the_process_home_not_the_shared_tmp_path(self):
        # A temporary HOME is itself under /tmp, so "not under /tmp" is the wrong
        # assertion: the defect was the SHARED path /tmp/previews, owned by whoever
        # ran first. What matters is that the default is inside the directory this
        # process owns.
        with tempfile.TemporaryDirectory() as home:
            out = run_child("import preview; print(preview.PREVIEW_DIR)", {"HOME": home})
            self.assertEqual(out, os.path.join(home, ".manavivaha", "previews"))
            self.assertNotEqual(out, "/tmp/previews")

    def test_default_follows_the_state_directory_when_one_is_set(self):
        with tempfile.TemporaryDirectory() as state:
            out = run_child("import preview; print(preview.PREVIEW_DIR)",
                            {"MANA_VIVAHA_STATE_DIR": state})
            self.assertEqual(out, os.path.join(state, "previews"))

    def test_the_writer_creates_the_directory_it_writes_into(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "nested", "previews")
            out = run_child(
                "import os, preview; preview.PREVIEW_DIR = %r; print(preview.ensure_preview_dir()); "
                "print(os.path.isdir(%r))" % (target, target),
                {"HOME": tmp},
            )
            self.assertEqual(out.splitlines()[0], target)
            self.assertEqual(out.splitlines()[-1], "True")

    def test_media_root_default_is_not_tmp(self):
        # main.py is too heavy to import here; the default is read from the source,
        # which is the thing that was wrong.
        with open(os.path.join(BACKEND, "main.py"), encoding="utf-8") as fh:
            source = fh.read()
        line = next(l for l in source.splitlines() if l.startswith("MEDIA_ROOT = "))
        self.assertIn("_state_root()", line, line)
        self.assertNotIn('"/tmp"', line, line)


if __name__ == "__main__":
    unittest.main(verbosity=2)

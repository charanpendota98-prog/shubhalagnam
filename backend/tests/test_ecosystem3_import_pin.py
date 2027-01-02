"""Importing ecosystem3 must leave `hardening` loaded in that interpreter.

ecosystem3.py imports `clean, sign_token` from hardening at module level. That import is
load-bearing in a way that is easy to delete while tidying: the file's own body uses those
two names, so removing the line is not a no-op - but the failure it causes is a NameError
on the first appeal or signed-token call, not at import time, so nothing notices until a
member hits that path.

THE ASSERTION LIVES IN A CHILD PROCESS, NOT HERE. The parent running pytest has already
imported half the backend, so `'hardening' in sys.modules` in the parent would be true no
matter what ecosystem3.py does. A fresh interpreter is the only place the question means
anything, and `python -c` is that interpreter.

AND IT IS A PYTEST FUNCTION ON PURPOSE. A script-style runner (`python this_file.py`)
executes nothing here and exits 0, which would be a pass that measured nothing - the same
shape as a gate whose instrument disappeared. Run it under pytest, or as
`python -m pytest backend/tests/test_ecosystem3_import_pin.py`.
"""
import os
import subprocess
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_importing_ecosystem3_loads_hardening_in_a_fresh_interpreter():
    probe = (
        "import sys;"
        "import ecosystem3;"
        "print('PIN=' + str('hardening' in sys.modules))"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        env={**os.environ, "MANA_VIVAHA_STATE_DIR": os.path.join(BACKEND, "tests", "fixtures")},
    )
    assert result.returncode == 0, f"importing ecosystem3 failed:\n{result.stderr}"
    marker = [line for line in result.stdout.splitlines() if line.startswith("PIN=")]
    assert marker == ["PIN=True"], (
        "ecosystem3 imported without loading hardening, so `from hardening import clean, "
        f"sign_token` is gone from ecosystem3.py and its callers will fail at run time "
        f"(child said {result.stdout[-200:]!r})"
    )

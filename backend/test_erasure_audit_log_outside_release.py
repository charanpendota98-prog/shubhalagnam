"""The erasure audit line must not live inside the release tree.

Measured on the live box at 23:13 on 8332ab92: MANA_VIVAHA_ERASURE_LOG_FILE was unset,
so erasure.audit_log_path() resolved to backend/erasure_log.jsonl inside the release
tree. The ledger was safe - main.py:284 names it in the production storage list, and it
resolves to the durable volume - but the audit log was named nowhere, so nothing refused
a boot that wrote there. The first member to complete an erasure would have written the
only record of it into the directory the next flip replaces.

Nothing had been lost at the time of the measurement: the ledger printed entries=0 at
every boot, so no erasure had ever been recorded on that box. The exposure was one
erasure wide, which is why this is a structural guard rather than an incident.

Both directions are asserted, because a guard that only proves it refuses is as
uninformative as one that only proves it allows:

  inside  the tree  -> the production gate raises, naming the audit log
  outside the tree  -> the gate stays quiet
  unset             -> the default itself resolves outside the tree, so a box that was
                       never configured is safe rather than refused
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("erasure-audit-log-outside-release")

import erasure as ERASURE  # noqa: E402
import erasure_ledger as ERASURE_LEDGER  # noqa: E402
import main as M  # noqa: E402
import production_gates as GATES  # noqa: E402

BACKEND = os.path.dirname(os.path.abspath(__file__))
failures = []


def check(name: str, ok: bool, detail="") -> None:
    print(("  ok " if ok else "  FAIL ") + name + ("" if ok else " -> %s" % (detail,)))
    if not ok:
        failures.append(name)


def gate(environment: str = "production") -> None:
    """Run the real production gate over the real path list."""
    GATES.assert_paths_outside_code(
        M._production_storage_paths(), code_dir=BACKEND, environment=environment)


def inside_tree(path: str) -> bool:
    code = os.path.realpath(BACKEND)
    return os.path.commonpath((code, os.path.realpath(path))) == code


_real_log = os.environ.get("MANA_VIVAHA_ERASURE_LOG_FILE")
try:
    # 1. The audit log is in the list the production gate reads.
    labels = [label for label, _value, _is_dir in M._production_storage_paths()]
    check("the production storage list names the erasure audit log",
          "erasure audit log" in labels, labels[-6:])

    # 2. A path inside the release tree is refused, and the refusal names this store.
    os.environ["MANA_VIVAHA_ERASURE_LOG_FILE"] = os.path.join(BACKEND, "erasure_log.jsonl")
    try:
        gate()
        check("a boot whose audit log resolves inside the code directory is refused",
              False, "the gate allowed it")
    except RuntimeError as exc:
        check("a boot whose audit log resolves inside the code directory is refused",
              "erasure audit log" in str(exc), str(exc)[:200])

    # 3. The same gate stays quiet when the path is outside the tree.
    outside = os.path.join(os.path.dirname(BACKEND), "state-outside-tree", "audit.jsonl")
    os.environ["MANA_VIVAHA_ERASURE_LOG_FILE"] = outside
    try:
        gate()
        check("a boot whose audit log resolves outside the code directory is allowed", True)
    except RuntimeError as exc:
        check("a boot whose audit log resolves outside the code directory is allowed",
              False, str(exc)[:200])

    # 4. The unset case is safe by itself: the default is outside the tree, and beside
    #    the ledger rather than in a directory of its own.
    os.environ.pop("MANA_VIVAHA_ERASURE_LOG_FILE", None)
    default = ERASURE.audit_log_path()
    check("the unset default does not resolve inside the release tree",
          not inside_tree(default), default)
    check("the unset default sits beside the ledger",
          os.path.dirname(default) == os.path.dirname(ERASURE_LEDGER.ledger_path()),
          (default, ERASURE_LEDGER.ledger_path()))
    try:
        gate()
        check("a boot with the audit log unset is allowed, not refused", True)
    except RuntimeError as exc:
        check("a boot with the audit log unset is allowed, not refused", False, str(exc)[:200])

    # 5. The gate is a production gate: a development process keeps its local fallback.
    os.environ["MANA_VIVAHA_ERASURE_LOG_FILE"] = os.path.join(BACKEND, "erasure_log.jsonl")
    try:
        gate(environment="development")
        check("a development process is not refused", True)
    except RuntimeError as exc:
        check("a development process is not refused", False, str(exc)[:200])
finally:
    if _real_log is None:
        os.environ.pop("MANA_VIVAHA_ERASURE_LOG_FILE", None)
    else:
        os.environ["MANA_VIVAHA_ERASURE_LOG_FILE"] = _real_log

print()
if failures:
    print("FAILED:", failures)
    sys.exit(1)
print("OK - the erasure audit line cannot be written inside the release tree")

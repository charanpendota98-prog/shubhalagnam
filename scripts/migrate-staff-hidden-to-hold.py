#!/usr/bin/env python3
"""Move records the site team already hid onto the shared hidden state.

Before this change, a staff hide wrote only ``is_approved=False`` and a ``hidden_reason``.
Those records are not on the shared hidden state, so the read mask never applied to them,
the account page still derived "visible", and the member was never told. New hides write the
shared state; this moves the ones that were made before it.

WHAT IT DOES, in order:

1. DRY RUN BY DEFAULT. It prints every record it would touch with its id, its current status,
   its ``hidden_reason`` and the state it would become. Nothing is written.
2. On ``--apply`` it takes a byte-for-byte backup of the store file next to the store, checks
   the copy parses and holds the same record count, and only then writes.
3. It then re-reads the store and checks every changed record is actually on the new state.

THE MATCH RULE is exact and narrow, and it is the whole safety of the job:

    hidden_reason starts with "admin: " or "auto_flag: "
    AND status is exactly "approved"
    AND the record has no hidden_from_status

``admin: `` becomes a site-team hold, ``auto_flag: `` becomes a report-review hold. A record
that carries one of those notes but does not fit the rule is REPORTED AND LEFT ALONE: it is
not inferred from a flag, and it is not guessed at. Read the report, then decide.

Usage:

    python scripts/migrate-staff-hidden-to-hold.py            # dry run, writes nothing
    python scripts/migrate-staff-hidden-to-hold.py --json     # the same list, machine-readable
    python scripts/migrate-staff-hidden-to-hold.py --apply    # backup, then write
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))

import db_store  # noqa: E402
import safety  # noqa: E402

ADMIN_PREFIX = "admin: "
AUTO_FLAG_PREFIX = "auto_flag: "


def hidden_by_for(reason: str) -> str:
    """The category a note belongs to, or "" when the note is not one of ours."""
    if reason.startswith(ADMIN_PREFIX):
        return safety.HIDDEN_BY_STAFF
    if reason.startswith(AUTO_FLAG_PREFIX):
        return safety.HIDDEN_BY_REPORT_REVIEW
    return ""


def classify(user: dict) -> dict:
    """What this job would do with one record, and why.

    ``state`` is "candidate", "reported" (has one of our notes but does not fit the rule) or
    "out_of_scope" (no note of ours at all, which is most records).
    """
    reason = str(user.get("hidden_reason") or "")
    by = hidden_by_for(reason)
    if not by:
        return {"state": "out_of_scope"}
    status = str(user.get("status") or "").strip().lower()
    if status != "approved" or "hidden_from_status" in user:
        return {"state": "reported", "hidden_by": by,
                "why": ("status is %r, not approved" % (status or None)) if status != "approved"
                       else "it already carries a hidden_from_status"}
    return {"state": "candidate", "hidden_by": by}


def becomes(by: str) -> dict:
    return {"status": "hidden", "is_approved": False, "is_active": False,
            "hidden_by": by, "hidden_from_status": "approved"}


def plan(payload: dict) -> tuple[list, list]:
    candidates, reported = [], []
    for user in payload.get("users") or []:
        if not isinstance(user, dict):
            continue
        verdict = classify(user)
        row = {"tsap_id": str(user.get("tsap_id") or ""),
               "status": str(user.get("status") or ""),
               "hidden_reason": str(user.get("hidden_reason") or "")}
        if verdict["state"] == "candidate":
            candidates.append({**row, "hidden_by": verdict["hidden_by"],
                               "becomes": becomes(verdict["hidden_by"])})
        elif verdict["state"] == "reported":
            reported.append({**row, "hidden_by": verdict["hidden_by"], "why": verdict["why"]})
    return candidates, reported


def print_plan(candidates: list, reported: list, total: int) -> None:
    print("DRY RUN - nothing is written by this command.")
    print("rule: hidden_reason starts with %r or %r, status is exactly 'approved', "
          "and there is no hidden_from_status" % (ADMIN_PREFIX, AUTO_FLAG_PREFIX))
    print("records read: %d" % total)
    print("")
    print("would be moved (%d):" % len(candidates))
    if not candidates:
        print("  none")
    for row in candidates:
        print("  %-14s status=%-9s hidden_by=%-14s becomes status=hidden hidden_from_status=approved"
              % (row["tsap_id"], row["status"], row["hidden_by"]))
        print("                 hidden_reason=%r" % row["hidden_reason"])
    print("")
    print("reported and left alone (%d):" % len(reported))
    if not reported:
        print("  none")
    for row in reported:
        print("  %-14s status=%-9s hidden_reason=%r" % (row["tsap_id"], row["status"], row["hidden_reason"]))
        print("                 why not moved: %s" % row["why"])
    print("")
    if reported:
        print("Read the reported rows before applying: this job does not guess at them.")
    else:
        print("Nothing needs a human decision.")


def backup_store(db_path: Path) -> Path:
    """Copy the store file before anything is written, and prove the copy is readable."""
    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    target = db_path.with_name("%s.pre-hold-migration-%s.json" % (db_path.name, stamp))
    raw = db_path.read_bytes()
    with open(target, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    if hashlib.sha256(target.read_bytes()).hexdigest() != hashlib.sha256(raw).hexdigest():
        raise SystemExit("Refusing to continue: the backup copy does not match the store.")
    try:
        restored = json.loads(target.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - any unreadable backup is a stop
        raise SystemExit("Refusing to continue: the backup cannot be parsed (%s)." % exc)
    if len(restored.get("users") or []) != len(json.loads(raw.decode("utf-8")).get("users") or []):
        raise SystemExit("Refusing to continue: the backup does not hold the same record count.")
    print("backup: %s (%d bytes, sha256 %s)" % (target, len(raw),
                                                hashlib.sha256(raw).hexdigest()))
    return target


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="", help="store file; defaults to the app's own path")
    parser.add_argument("--apply", action="store_true", help="write the change (default: dry run)")
    parser.add_argument("--json", action="store_true", help="print the plan as JSON")
    args = parser.parse_args(argv)

    db_path = Path(args.db or db_store.DB_FILE)
    # db_store resolves its write target once, at import. Point it at the file this run was
    # given, so a --db run can never write the app's default store by accident.
    db_store.DB_FILE = str(db_path)
    if not db_path.exists():
        print("No store at %s" % db_path, file=sys.stderr)
        return 2
    payload = json.loads(db_path.read_text(encoding="utf-8"))
    users = payload.get("users") or []
    candidates, reported = plan(payload)

    if args.json:
        print(json.dumps({"dry_run": not args.apply, "candidates": candidates,
                          "reported": reported, "records_read": len(users)}, indent=1))
    else:
        print_plan(candidates, reported, len(users))

    if not args.apply:
        return 0
    if not candidates:
        print("Nothing to apply.")
        return 0

    backup_store(db_path)

    moving = {row["tsap_id"] for row in candidates}
    changed = 0
    for user in users:
        if not isinstance(user, dict) or str(user.get("tsap_id") or "") not in moving:
            continue
        by = hidden_by_for(str(user.get("hidden_reason") or ""))
        if not safety.mark_hidden(user, by, str(user.get("hidden_reason") or "")):
            print("Could not move %s; nothing was saved." % user.get("tsap_id"), file=sys.stderr)
            return 3
        changed += 1

    payload["users"] = users
    if not db_store.save(payload, force=True):
        print("The store did not save; the backup above is the state to restore from.",
              file=sys.stderr)
        return 4

    # Read the file back rather than trusting the objects we just changed.
    written = json.loads(db_path.read_text(encoding="utf-8"))
    by_id = {str(u.get("tsap_id") or ""): u for u in written.get("users") or [] if isinstance(u, dict)}
    for row in candidates:
        record = by_id.get(row["tsap_id"], {})
        if (str(record.get("status") or "").lower() != "hidden"
                or str(record.get("hidden_by") or "") != row["hidden_by"]
                or str(record.get("hidden_from_status") or "").lower() != "approved"):
            print("Verification failed for %s; restore from the backup above." % row["tsap_id"],
                  file=sys.stderr)
            return 5
    print("moved %d record(s) onto the shared hidden state; %d reported and left alone."
          % (changed, len(reported)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

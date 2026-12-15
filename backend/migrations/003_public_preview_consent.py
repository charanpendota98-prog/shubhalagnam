#!/usr/bin/env python3
"""003 - public preview consent (member store).

Adds one nullable boolean to every member record: ``public_preview_consent``.
It answers a single question - may this member's profile appear to a visitor who
is not signed in - and it is the only thing that can put a profile in the
logged-out window (see ``/api/public/window`` in ``backend/main.py``).

Rules this migration obeys:
  * Additive only. No existing row is rewritten by ``up``, because a missing key
    already means "did not consent": the endpoint tests ``is True``, so absent,
    null, 0 and "true" all fail closed.
  * No backfill. Nobody is opted in by a migration. A member's consent is
    recorded by that member, one row at a time, and never in bulk.
  * ``down`` removes the key from rows that carry it, so the flag cannot linger
    after a rollback and quietly re-publish someone on a later deploy.

Usage (dry-run is the default; nothing is written without --apply):
    python backend/migrations/003_public_preview_consent.py up
    python backend/migrations/003_public_preview_consent.py up --apply
    python backend/migrations/003_public_preview_consent.py down
    python backend/migrations/003_public_preview_consent.py down --apply

The store path comes from TSAP_DB_FILE, exactly as the application reads it.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

FIELD = "public_preview_consent"


def store_path() -> Path:
    configured = os.getenv("TSAP_DB_FILE", "").strip()
    if not configured:
        raise SystemExit("TSAP_DB_FILE is not set; point it at the member store to migrate.")
    path = Path(configured)
    if not path.is_file():
        raise SystemExit(f"member store not found: {path}")
    return path


def load(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict) or not isinstance(payload.get("users"), list):
        raise SystemExit(f"unexpected store shape in {path}: expected {{'users': [...]}}")
    return payload


def write_atomic(path: Path, payload: dict) -> None:
    backup = path.with_suffix(path.suffix + ".pre-003-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    shutil.copy2(path, backup)
    os.chmod(backup, 0o600)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, default=str)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print(f"backup written: {backup}")


def up(payload: dict, apply: bool) -> None:
    users = payload["users"]
    consented = [u for u in users if isinstance(u, dict) and u.get(FIELD) is True]
    carrying = [u for u in users if isinstance(u, dict) and FIELD in u]
    print(f"rows: {len(users)}")
    print(f"rows carrying {FIELD}: {len(carrying)}")
    print(f"rows consented: {len(consented)}")
    print("up writes nothing: a missing key already means 'did not consent', "
          "and no member is opted in by a migration.")
    if not apply:
        print("dry run - no file written. Re-run with --apply to record the check.")


def down(payload: dict, apply: bool) -> None:
    users = payload["users"]
    carrying = [u for u in users if isinstance(u, dict) and FIELD in u]
    print(f"rows: {len(users)}")
    print(f"rows that would lose {FIELD}: {len(carrying)}")
    if not apply:
        print("dry run - no file written. Re-run with --apply to remove the key.")
        return
    if not carrying:
        print("nothing to remove.")
        return
    for record in carrying:
        record.pop(FIELD, None)
    write_atomic(store_path(), payload)
    print(f"removed {FIELD} from {len(carrying)} rows.")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("direction", choices=("up", "down"))
    parser.add_argument("--apply", action="store_true", help="write the store (default: dry run)")
    args = parser.parse_args(argv)
    payload = load(store_path())
    (up if args.direction == "up" else down)(payload, args.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""004 - phone-number digests that do not pretend to be anonymous.

Two changes to the identity SQLite database (``identity_phase2.sqlite3`` in the
state directory, or ``MANA_VIVAHA_IDENTITY_DB``):

  1. ``otp_challenges.phone_hash`` is DROPPED, with its index. It held
     ``sha256(normalise(phone))`` - no salt, no key - which is reversible by
     enumerating the ~4 billion possible Indian mobile numbers. Nothing read the
     column: the table's only statement in the codebase is the INSERT in
     ``identity_repo.record_otp_challenge``, there is no SELECT and no UPDATE of
     ``attempts`` anywhere. Removing it costs nothing and deletes the data.
     An index on ``expires_at`` replaces the dropped one, so the new retention
     prune (15 minutes past expiry) stays cheap.

  2. ``registration_idempotency.phone_hmac`` is ADDED. This column is functional
     (it binds a retry key to a phone and is compared on lookup), so it cannot be
     dropped; it becomes an HMAC-SHA256 under the application's phone-hash key,
     which keeps equality lookups exact and makes the value useless without the
     key. The legacy ``phone_hash`` column stays for one TTL (24 h) as a
     dual-write so in-flight retries survive the deploy, and is dropped by a
     later change once every row that could carry one has expired.

Nothing here touches ``identity_members.normalized_phone``. That column holds the
number in clear and is the one that actually decides whether a leak of this file
exposes phone numbers; it needs its own plan and its own approval.

Usage (dry run is the default; nothing is written without --apply):
    python backend/migrations/004_phone_hash_privacy.py up
    python backend/migrations/004_phone_hash_privacy.py up --apply
    python backend/migrations/004_phone_hash_privacy.py down --apply

``down`` restores the schema, not the data: a dropped digest cannot be recreated,
which is the point of dropping it.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

OTP_TABLE = "otp_challenges"
IDEM_TABLE = "registration_idempotency"
DROP_COLUMN = "phone_hash"
ADD_COLUMN = "phone_hmac"
DROP_INDEX = "idx_otp_challenges_phone_hash"
ADD_INDEX = "idx_otp_challenges_expires"


def db_path() -> Path:
    explicit = os.getenv("MANA_VIVAHA_IDENTITY_DB", "").strip()
    if explicit:
        path = Path(explicit)
    else:
        state_dir = os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
        if not state_dir:
            raise SystemExit("Set MANA_VIVAHA_STATE_DIR (or MANA_VIVAHA_IDENTITY_DB) to the identity database.")
        path = Path(state_dir) / "identity_phase2.sqlite3"
    if not path.is_file():
        raise SystemExit(f"identity database not found: {path}")
    return path


def columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


def indexes(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA index_list({table})")]


def up(path: Path, apply: bool) -> int:
    conn = sqlite3.connect(path)
    try:
        otp_cols = columns(conn, OTP_TABLE)
        idem_cols = columns(conn, IDEM_TABLE)
        otp_rows = conn.execute(f"SELECT COUNT(*) FROM {OTP_TABLE}").fetchone()[0]
        expired = conn.execute(
            f"SELECT COUNT(*) FROM {OTP_TABLE} WHERE expires_at < ?",
            (datetime.now(timezone.utc).replace(microsecond=0).isoformat(),),
        ).fetchone()[0]
        print(f"database: {path}")
        print(f"{OTP_TABLE}: {otp_rows} rows, {expired} already expired")
        print(f"{OTP_TABLE}.{DROP_COLUMN} present: {DROP_COLUMN in otp_cols}")
        print(f"{OTP_TABLE} index {DROP_INDEX} present: {DROP_INDEX in indexes(conn, OTP_TABLE)}")
        print(f"{IDEM_TABLE}.{ADD_COLUMN} present: {ADD_COLUMN in idem_cols}")
        if not apply:
            print("dry run - nothing written. Re-run with --apply to migrate.")
            return 0
        if DROP_COLUMN in otp_cols:
            conn.execute(f"DROP INDEX IF EXISTS {DROP_INDEX}")
            conn.execute(f"ALTER TABLE {OTP_TABLE} DROP COLUMN {DROP_COLUMN}")
            print(f"dropped {OTP_TABLE}.{DROP_COLUMN} and its index")
        else:
            print(f"{OTP_TABLE}.{DROP_COLUMN} already gone")
        conn.execute(f"CREATE INDEX IF NOT EXISTS {ADD_INDEX} ON {OTP_TABLE} (expires_at)")
        if ADD_COLUMN not in columns(conn, IDEM_TABLE):
            conn.execute(f"ALTER TABLE {IDEM_TABLE} ADD COLUMN {ADD_COLUMN} TEXT")
            print(f"added {IDEM_TABLE}.{ADD_COLUMN}")
        else:
            print(f"{IDEM_TABLE}.{ADD_COLUMN} already present")
        conn.commit()
        print("committed")
        return 0
    finally:
        conn.close()


def down(path: Path, apply: bool) -> int:
    conn = sqlite3.connect(path)
    try:
        otp_cols = columns(conn, OTP_TABLE)
        idem_cols = columns(conn, IDEM_TABLE)
        print(f"database: {path}")
        print(f"restores the schema only: {OTP_TABLE}.{DROP_COLUMN} comes back empty, "
              f"because the digests it held are what this migration deleted")
        print(f"{OTP_TABLE}.{DROP_COLUMN} present: {DROP_COLUMN in otp_cols}")
        print(f"{IDEM_TABLE}.{ADD_COLUMN} present: {ADD_COLUMN in idem_cols}")
        if not apply:
            print("dry run - nothing written. Re-run with --apply to revert the schema.")
            return 0
        if DROP_COLUMN not in columns(conn, OTP_TABLE):
            conn.execute(f"ALTER TABLE {OTP_TABLE} ADD COLUMN {DROP_COLUMN} TEXT NOT NULL DEFAULT ''")
            conn.execute(f"CREATE INDEX IF NOT EXISTS {DROP_INDEX} ON {OTP_TABLE} ({DROP_COLUMN}, created_at)")
            print(f"re-added {OTP_TABLE}.{DROP_COLUMN} (empty) and its index")
        if ADD_COLUMN in columns(conn, IDEM_TABLE):
            conn.execute(f"ALTER TABLE {IDEM_TABLE} DROP COLUMN {ADD_COLUMN}")
            print(f"dropped {IDEM_TABLE}.{ADD_COLUMN}")
        conn.commit()
        print("committed")
        return 0
    finally:
        conn.close()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("direction", choices=("up", "down"))
    parser.add_argument("--apply", action="store_true", help="write the database (default: dry run)")
    args = parser.parse_args(argv)
    path = db_path()
    return (up if args.direction == "up" else down)(path, args.apply)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

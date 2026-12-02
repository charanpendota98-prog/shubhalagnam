"""One-shot migration: archive the retired R2-R5 shadow ledger (JSONL, whole
rupees, pre-v2.3 economics) into the new SQLite ledger's archive table.

Shadow rows recorded what members WOULD have earned under the retired
economics. They are not money and must never become money rows, so they are
stored verbatim in archived_shadow_entries (append-only, idempotent on the
shadow key) and have no effect on balances, counts or entitlements.

Live state check (2026-12-02, read-only): no rewards_ledger.json exists on
production and MANA_VIVAHA_REWARDS_SHADOW was never set there, so on live
this migrates zero rows. It exists so any environment that did run the
shadow keeps its audit trail through the retirement.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, Optional

import referral_ledger as RL

DEFAULT_SHADOW_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "rewards_ledger.json")
SHADOW_FILE = os.environ.get("MANA_VIVAHA_REWARDS_LEDGER_FILE", DEFAULT_SHADOW_FILE)
SHADOW_FORMAT = "rewards-ledger-jsonl-v1"


def migrate_shadow(shadow_path: Optional[str] = None,
                   ledger_path: Optional[str] = None,
                   now: Optional[datetime] = None) -> Dict:
    """Import every complete shadow JSONL row into the archive table.
    Idempotent: rows already archived (same key) are skipped. A missing or
    empty shadow file is a clean no-op. A malformed line is recorded in
    errors and counted malformed, and the import CONTINUES with the next
    line (an unterminated final line is a crash fragment: counted malformed
    with no error). Nothing malformed is ever silently skipped."""
    path = shadow_path or SHADOW_FILE
    at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(timespec="seconds")
    result = {"shadow_file": path, "found": False, "imported": 0,
              "skipped_existing": 0, "malformed": 0, "errors": []}
    if not os.path.exists(path):
        return result
    result["found"] = True
    with open(path, "rb") as fh:
        raw = fh.read()
    if not raw.strip():
        return result

    conn = RL.connect(ledger_path)
    lines = raw.split(b"\n")
    if lines and lines[-1] == b"":
        lines = lines[:-1]
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            row = json.loads(line.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            # An unterminated final line is a crash fragment, not corruption.
            if i == len(lines) - 1:
                result["malformed"] += 1
                continue
            result["errors"].append(f"line {i + 1}: unparseable")
            result["malformed"] += 1
            continue
        if isinstance(row, dict) and row.get("format") == SHADOW_FORMAT:
            continue                      # header line
        if not isinstance(row, dict) or not isinstance(row.get("key"), str) or not row["key"]:
            result["errors"].append(f"line {i + 1}: missing key")
            result["malformed"] += 1
            continue
        seq = row.get("seq")
        try:
            RL.begin_immediate(conn)
            conn.execute(
                "INSERT INTO archived_shadow_entries (seq,key,raw,imported_at) VALUES (?,?,?,?)",
                (seq if isinstance(seq, int) else i + 1, row["key"], line.decode("utf-8"), at))
            conn.execute("COMMIT")
            result["imported"] += 1
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK")
            result["skipped_existing"] += 1
    conn.close()
    return result

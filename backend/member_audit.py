"""Durable, queryable trail of what happened to a member account.

Who hid a profile, who deleted one, who put it back, and when: the first question a
reviewer asks and the first question after an incident. Nothing wrote that down
before this module. The control audit is an in-process list plus an optional file,
so it dies on restart and cannot be queried for one member. The money audit records
a bare "admin" actor, which cannot tell a member acting on themselves from staff
acting on them.

One JSONL line per event, fsynced before the caller's response, never rotated: a
lifecycle trail that rotates away last year's deletion cannot answer the question it
exists for, and the volume is a handful of lines per member.

A failed write never blocks the member's action, because a member erasing their own
account must not be stopped by a logging problem. It is counted instead, and the
count is on the operational health payload: an audit failure nobody can see is the
same silent gap this module exists to close.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from typing import Dict, List, Optional

DEFAULT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "member_audit.jsonl")

# The four lifecycle events a member or the team can cause. A row whose action is
# not one of these is a bug in the caller, not a new event type.
ACTIONS = ("hide", "delete", "restore", "erase")
# The actions that take a member out of circulation. A restore is refused when the
# most recent one of these was done by staff.
REMOVALS = ("hide", "delete", "erase")

_LOCK = threading.RLock()
_WRITES = 0
_FAILURES = 0
_LAST_FAILURE = ""


def path() -> str:
    """Where the trail lives. Read per call so an isolated test can redirect it."""
    explicit = os.getenv("MANA_VIVAHA_MEMBER_AUDIT_FILE", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    # A state directory, when one is configured, is the durable home the rest of the
    # backend already writes to. Without this the fallback is the source tree, and a
    # test run or a dev server leaves a member trail inside the checkout.
    state_dir = os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
    if state_dir:
        return os.path.join(os.path.abspath(state_dir), "member_audit.jsonl")
    return DEFAULT_FILE


def _now() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def record(action: str, member_id: str, actor_kind: str, actor_id: str, route: str,
           from_status: str = "", to_status: str = "", details: Optional[Dict] = None) -> Dict:
    """Append one lifecycle event. Never raises into the request that caused it."""
    global _WRITES, _FAILURES, _LAST_FAILURE
    action = str(action or "").strip().lower()
    if action not in ACTIONS:
        raise ValueError("unknown member-audit action: %r" % action)
    rec = {
        "at": _now(),
        "action": action,
        "member_id": str(member_id or "").strip().upper(),
        "actor_kind": str(actor_kind or "").strip().lower(),
        "actor_id": str(actor_id or ""),
        "route": str(route or ""),
        "from_status": str(from_status or ""),
        "to_status": str(to_status or ""),
        "details": dict(details or {}),
    }
    try:
        target = path()
        directory = os.path.dirname(target) or "."
        os.makedirs(directory, mode=0o700, exist_ok=True)
        line = (json.dumps(rec, ensure_ascii=False, default=str) + "\n").encode("utf-8")
        with _LOCK:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, line)
                os.fsync(fd)
            finally:
                os.close(fd)
            _WRITES += 1
    except Exception as exc:  # pragma: no cover - the failure path is exercised by the test
        with _LOCK:
            _FAILURES += 1
            _LAST_FAILURE = "%s %s" % (_now(), str(exc)[:160])
        print("[MEMBER-AUDIT] write failed: %s" % str(exc)[:160])
    return rec


def _rows() -> List[Dict]:
    """Every row on disk, oldest first. Unreadable lines are skipped, not fatal."""
    out: List[Dict] = []
    try:
        with open(path(), encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    out.append(row)
    except FileNotFoundError:
        return []
    except OSError as exc:
        print("[MEMBER-AUDIT] read failed: %s" % str(exc)[:160])
        return []
    return out


def trail(member_id: str, limit: int = 100) -> List[Dict]:
    """This member's events, newest first. One member, one query."""
    wanted = str(member_id or "").strip().upper()
    if not wanted:
        return []
    try:
        limit = max(1, min(int(limit), 500))
    except (TypeError, ValueError):
        limit = 100
    rows = [row for row in _rows() if str(row.get("member_id") or "").upper() == wanted]
    rows.reverse()
    return rows[:limit]


def last_removal(member_id: str) -> Optional[Dict]:
    """The most recent event that took this member out of circulation, if any."""
    for row in trail(member_id, limit=500):
        if str(row.get("action") or "") in REMOVALS:
            return row
    return None


def health() -> Dict:
    """Counters for the operational health payload. A silent failure is the gap."""
    with _LOCK:
        return {
            "file": path(),
            "writes": _WRITES,
            "failures": _FAILURES,
            "last_failure": _LAST_FAILURE,
        }


def reset_counters() -> None:
    """Test helper: clear the process counters without touching the file."""
    global _WRITES, _FAILURES, _LAST_FAILURE
    with _LOCK:
        _WRITES = 0
        _FAILURES = 0
        _LAST_FAILURE = ""

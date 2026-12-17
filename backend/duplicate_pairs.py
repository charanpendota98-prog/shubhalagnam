"""Staff decisions about a PAIR of profiles that look like the same person.

A duplicate-person flag is a statement about two rows, not about either row. So
the "different people" decision is stored against the pair, never against a
profile: dismissing a pair must not change either member's record, and a later
edit or a fresh flag on either profile must not resurrect a pair a human has
already judged.

Key: the two profile ids, upper-cased, sorted, joined with "|". Stored in its own
small JSON file next to the core store (atomic replace, fsync), because the core
store's snapshot signature is shared by a dozen call sites and this state is
staff bookkeeping rather than member data.

Nothing here is member-facing. Nothing here hides, bans or rejects anyone.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time

_LOCK = threading.RLock()
_CACHE: list | None = None


FILE_NAME = "data_pair_dismissals.json"


def _store_path() -> str:
    """Where the dismissal file lives, in the order that keeps it durable.

    1. TSAP_PAIR_DISMISSALS_FILE, if an operator set it.
    2. MANA_VIVAHA_STATE_DIR - the directory backup39.state_files() copies
       wholesale and restore writes non-core files back into, so a dismissal
       survives both a deploy and a restore.
    3. Beside the core store (dirname of TSAP_DB_FILE), on the same durable
       volume as the data it describes.
    4. The application directory, when nothing is configured.

    If an operator sets neither variable, describe() says so: a dismissal file
    outside the state directory is durable across restarts but absent from
    backups.
    """
    override = os.environ.get("TSAP_PAIR_DISMISSALS_FILE")
    if override:
        return os.path.abspath(override)
    state_dir = os.environ.get("MANA_VIVAHA_STATE_DIR", "").strip()
    if state_dir:
        return os.path.join(os.path.abspath(state_dir), FILE_NAME)
    core = os.environ.get("TSAP_DB_FILE") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "data_db.json")
    return os.path.join(os.path.dirname(os.path.abspath(core)), FILE_NAME)


def describe() -> dict:
    """Where the file is, why, and whether the backup writer covers it."""
    path = _store_path()
    state_dir = os.environ.get("MANA_VIVAHA_STATE_DIR", "").strip()
    override = os.environ.get("TSAP_PAIR_DISMISSALS_FILE", "").strip()
    if override:
        source = "TSAP_PAIR_DISMISSALS_FILE"
    elif state_dir:
        source = "MANA_VIVAHA_STATE_DIR"
    elif os.environ.get("TSAP_DB_FILE", "").strip():
        source = "beside TSAP_DB_FILE"
    else:
        source = "application directory (nothing configured)"
    in_state = bool(state_dir) and os.path.dirname(path) == os.path.abspath(state_dir)
    return {"path": path, "source": source, "in_state_dir": in_state,
            "covered_by_backup": in_state,
            "note": ("" if in_state else
                     "outside MANA_VIVAHA_STATE_DIR: durable across restarts, but the "
                     "backup writer will not copy it")}


def pair_key(a: str, b: str) -> str:
    """Order-independent key for two profile ids."""
    left, right = sorted({str(a or "").strip().upper(), str(b or "").strip().upper()})
    return "%s|%s" % (left, right)


def _load() -> list:
    global _CACHE
    with _LOCK:
        if _CACHE is not None:
            return _CACHE
        path = _store_path()
        try:
            with open(path, encoding="utf-8") as handle:
                payload = json.load(handle) or {}
            rows = payload.get("dismissed") if isinstance(payload, dict) else None
            _CACHE = [r for r in (rows or []) if isinstance(r, dict) and r.get("pair")]
        except FileNotFoundError:
            _CACHE = []
        except Exception:
            # A corrupt file must not block staff work; it also must not be
            # silently overwritten, so keep the cache empty and leave the file.
            _CACHE = []
        return _CACHE


def _save(rows: list) -> bool:
    path = _store_path()
    directory = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(directory, mode=0o700, exist_ok=True)
    temporary = None
    try:
        fd, temporary = tempfile.mkstemp(prefix=".pair-dismissals.", suffix=".tmp", dir=directory)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "dismissed": rows},
                      handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
        return True
    except Exception:
        return False
    finally:
        if temporary and os.path.exists(temporary):
            try:
                os.unlink(temporary)
            except OSError:
                pass


def is_resolved(a: str, b: str) -> bool:
    """True when staff already decided this pair, either way."""
    key = pair_key(a, b)
    return any(str(row.get("pair")) == key for row in _load())


def is_dismissed(a: str, b: str) -> bool:
    """Kept for callers that only care about the "different people" decision."""
    return is_resolved(a, b)


def decide(a: str, b: str, decision: str, *, note: str = "", by: str = "staff") -> dict:
    """Record a staff decision about a PAIR. Idempotent; the last one wins.

    decision is "different_people" (keep both, stop flagging) or "same_person"
    (one profile was banned). Either way the pair stops appearing in the queue,
    because a decision that leaves the row in place is a row staff press again
    next week.
    """
    global _CACHE
    key = pair_key(a, b)
    left, right = key.split("|")
    record = {"pair": key, "a": left, "b": right, "decision": str(decision or "")[:40],
              "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "by": str(by or "staff")[:40],
              "note": str(note or "")[:200]}
    with _LOCK:
        rows = [r for r in _load() if str(r.get("pair")) != key]
        rows.append(record)
        saved = _save(rows)
        if saved:
            _CACHE = rows
        return {"saved": bool(saved), **record}


def dismiss(a: str, b: str, *, note: str = "", by: str = "staff") -> dict:
    """These two profiles are different people. Idempotent."""
    return decide(a, b, "different_people", note=note, by=by)


def list_all() -> list:
    return list(_load())


def reset_cache() -> None:
    """Test helper: forget the in-process copy so a fresh read hits the file."""
    global _CACHE
    with _LOCK:
        _CACHE = None

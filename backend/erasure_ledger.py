"""Durable ledger of erased accounts, carried by the backup and never written back by a restore.

Why it exists: an erasure removes the person from every live store, but a backup
snapshot taken before the erasure still holds them, and restoring that snapshot
would bring them back. Purging history out of backups is a worse thing to own
than the gap, so the gap is closed from the other side: every erasure is recorded
here, and after any restore the ledger is replayed so an erased account cannot
come back as a member.

Where it lives, and the two requirements this paragraph used to run together. The
file is at ``<state root>/erasure/ledger.jsonl``, outside the release tree, so a
deploy cannot replace the directory that holds it. Beyond that there are two
separate requirements, and only one of them is a prohibition:

  CARRIED BY THE BACKUP, so a rebuild has it. Since 2026-12-26 the hourly archive
  stages the whole erasure directory and lists ``ledger.jsonl`` as a member, and
  ``deploy/oci/mv-backup.sh`` asserts that membership by name. Without this, a
  rebuild onto a new box begins with no ledger at all, the replay below has
  nothing to replay, and every erased member comes back - the failure this file
  exists to prevent, arriving through the other door.

  NEVER OVERWRITTEN OR DELETED BY A RESTORE, so a restore cannot roll it back. An
  erasure ledger is additive: re-applying an erasure deletes data we may have been
  allowed to keep, while un-applying one keeps data we were obligated to delete
  and brings the member back with every check green. So a restore merges the
  archive's ledger with the box's by stamp and deduplicates by line, rather than
  replacing one with the other, and a member erased and later re-registered is
  re-erased by the union - the safe side.

This paragraph used to say the file was "invisible to both the backup and the
restore", which was true of an older backup script and argued for the second
requirement by denying the first. The backup script reversed that on 2026-12-26
and this docstring was not updated, which is how a sentence in one file came to
describe a decision another file had already made the other way. Keep both halves:
the earlier version is half an argument, and the half it drops is the one that
matters on a dead box.

What a line holds: the opaque account id, the erasure timestamp, when the member
asked, and whether the erase came from the sweep or a replay. No name, no phone,
no email - the same rule as the audit line.

One guard matters more than the rest. Ids must never be reissued: today they are
random MV###### minted against the stored ids and an erased row keeps its id, so a
ledger id can only belong to the account that was erased. If that ever stops being
true, replaying the ledger would delete a living member's profile. So replay
compares the row's creation time with the ledger's erasure time and refuses when
the row is newer - and it refuses when the row has no readable creation time,
because an unreadable date is not evidence that the id is the same account.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

_LOCK = threading.RLock()


def ledger_dir() -> str:
    """Where the ledger lives: a subdirectory of the state root, never the root."""
    explicit = os.getenv("MANA_VIVAHA_ERASURE_LEDGER_DIR", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    root = (os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
            or os.getenv("MANA_VIVAHA_APP_STATE_DIR", "").strip()
            or os.path.join(os.path.expanduser("~"), ".local", "share", "manavivaha", "state"))
    return os.path.join(os.path.abspath(root), "erasure")


def ledger_path() -> str:
    return os.path.join(ledger_dir(), "ledger.jsonl")


def conflicts_path() -> str:
    return os.path.join(ledger_dir(), "replay_conflicts.jsonl")


def _iso(moment: Optional[datetime] = None) -> str:
    return (moment or datetime.utcnow()).replace(microsecond=0).isoformat()


def _parse(value: Any) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(value or "").strip().replace("Z", "+00:00")).replace(tzinfo=None)
    except (TypeError, ValueError, OverflowError):
        return None


def _append(path: str, payload: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    line = json.dumps(payload, ensure_ascii=True, default=str)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def record(tsap_id: str, erased_at: str = "", requested_at: str = "", source: str = "sweep") -> bool:
    """Write one erasure to the ledger. Never raises into the erasure itself."""
    tid = str(tsap_id or "").strip().upper()
    if not tid:
        return False
    entry = {"tsap_id": tid, "erased_at": erased_at or _iso(),
             "requested_at": str(requested_at or ""), "source": str(source or "sweep"),
             "recorded_at": _iso()}
    try:
        with _LOCK:
            _append(ledger_path(), entry)
        _ID_CACHE["key"] = None
        return True
    except Exception as exc:  # pragma: no cover - a ledger write must not undo an erase
        print("[ERASURE-LEDGER] write failed for %s: %s" % (tid, str(exc)[:120]), file=os.sys.stderr)
        return False


def entries() -> List[Dict[str, Any]]:
    """Every recorded erasure, first line wins for an id, unreadable lines skipped.

    An ``aborted`` line withdraws the erasure it names. The erasure routine records its
    intent before it changes anything, so that a crash cannot leave an erased account with
    no ledger line; when it then fails cleanly and puts the member back, it writes the
    abort line and the ledger stops claiming an erasure that never happened. The line stays
    on disk - this file is append-only - but the claim does not.
    """
    path = ledger_path()
    if not os.path.exists(path):
        return []
    seen: Dict[str, Dict[str, Any]] = {}
    withdrawn: set = set()
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                tid = str(row.get("tsap_id") or "").strip().upper()
                if not tid:
                    continue
                if row.get("aborted"):
                    withdrawn.add(tid)
                    seen.pop(tid, None)
                    continue
                if tid in seen:
                    continue
                # A later erasure of the same id stands on its own: the abort withdrew the
                # earlier claim, not the account's right to be erased again.
                withdrawn.discard(tid)
                row["tsap_id"] = tid
                seen[tid] = row
    except OSError:
        return []
    return list(seen.values())


def line_for(tsap_id: str) -> Optional[Dict[str, Any]]:
    """The ledger line for one account, or None.

    entries() already applies the abort semantics - a withdrawn line does not claim an
    erasure - so this asks it rather than parsing the file a second way.
    """
    tid = str(tsap_id or "").strip().upper()
    if not tid:
        return None
    for row in entries():
        if row.get("tsap_id") == tid:
            return row
    return None


def abort(tsap_id: str, reason: str = "") -> bool:
    """Withdraw an erasure whose intent was recorded and whose work did not happen.

    Called only on the clean failure path, where the member is put back and the sweep will
    try again. A process that dies before it can write this line leaves the intent standing,
    which is the safe direction: the member had asked to be erased and their date had come.
    """
    tid = str(tsap_id or "").strip().upper()
    if not tid:
        return False
    entry = {"tsap_id": tid, "aborted": True, "reason": str(reason or "")[:160],
             "recorded_at": _iso()}
    try:
        with _LOCK:
            _append(ledger_path(), entry)
        _ID_CACHE["key"] = None
        return True
    except Exception as exc:  # pragma: no cover - a ledger write must not undo anything
        print("[ERASURE-LEDGER] abort write failed for %s: %s" % (tid, str(exc)[:120]),
              file=os.sys.stderr)
        return False


_ID_CACHE: Dict[str, Any] = {"key": None, "ids": frozenset()}


def erased_ids() -> frozenset:
    """The ledgered ids, cached until the file changes.

    A read path asks this per request, so it must not parse the file every time; one
    stat decides whether the cached answer is still the file's answer.
    """
    path = ledger_path()
    try:
        stat = os.stat(path)
        key = (path, stat.st_mtime_ns, stat.st_size)
    except OSError:
        _ID_CACHE["key"], _ID_CACHE["ids"] = None, frozenset()
        return _ID_CACHE["ids"]
    if _ID_CACHE["key"] != key:
        _ID_CACHE["ids"] = frozenset(row["tsap_id"] for row in entries())
        _ID_CACHE["key"] = key
    return _ID_CACHE["ids"]


def replay(users: List[Dict[str, Any]], erase_fn: Callable[..., Dict[str, Any]],
           source: str = "boot") -> Dict[str, Any]:
    """Erase again every ledgered account that a restore has brought back.

    ``erase_fn(tsap_id, source=...)`` is the real erasure, so a replay leaves the
    account in exactly the state the original erasure left it in. A row whose
    creation time is later than the erasure, or unreadable, is refused and
    recorded: that is a reissued id, and erasing it would delete a living member.
    """
    found = entries()
    out: Dict[str, Any] = {"ledger_entries": len(found), "replayed": [], "skipped_absent": [],
                           "conflicts": [], "failed": []}
    if not found:
        return out
    by_id = {}
    for row in users or []:
        if isinstance(row, dict):
            by_id[str(row.get("tsap_id") or "").strip().upper()] = row
    for entry in found:
        tid = entry["tsap_id"]
        row = by_id.get(tid)
        if row is None:
            out["skipped_absent"].append(tid)
            continue
        erased_at = _parse(entry.get("erased_at"))
        created_at = _parse(row.get("created_at"))
        conflict = ""
        if created_at is None:
            conflict = "row has no readable created_at, so the id cannot be shown to be the erased account"
        elif erased_at is not None and created_at > erased_at:
            conflict = ("row was created %s, after the erasure at %s: the id was reissued"
                        % (created_at.isoformat(), erased_at.isoformat()))
        if conflict:
            out["conflicts"].append({"tsap_id": tid, "reason": conflict})
            try:
                with _LOCK:
                    _append(conflicts_path(), {"tsap_id": tid, "reason": conflict,
                                               "source": source, "at": _iso()})
            except Exception:
                pass
            print("[ERASURE-LEDGER] REFUSING to replay %s: %s" % (tid, conflict), file=os.sys.stderr)
            continue
        try:
            result = erase_fn(tid, source=source)
            out["replayed"].append({"tsap_id": tid, "state": (result or {}).get("state")})
        except Exception as exc:
            out["failed"].append({"tsap_id": tid, "error": str(exc)[:160]})
            print("[ERASURE-LEDGER] replay failed for %s: %s" % (tid, str(exc)[:160]), file=os.sys.stderr)
    return out


def unreadable_lines() -> int:
    """How many ledger lines cannot be parsed into an erasure.

    entries() skips a line it cannot read, which is right: one bad byte must not make the
    whole ledger unusable. But a skipped line is an erasure that has stopped existing, and a
    count that is short with no signal is indistinguishable from a count that is small. This
    is the signal, and it goes wherever the count goes.
    """
    path = ledger_path()
    if not os.path.exists(path):
        return 0
    dropped = 0
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    dropped += 1
                    continue
                if not isinstance(row, dict) or not str(row.get("tsap_id") or "").strip():
                    dropped += 1
    except OSError:
        return 0
    return dropped


def describe() -> Dict[str, Any]:
    """One line for an operator, the same shape duplicate_pairs uses at boot."""
    path = ledger_path()
    root = os.path.abspath(os.getenv("MANA_VIVAHA_STATE_DIR", "").strip() or "")
    inside_top_level = bool(root) and os.path.dirname(os.path.abspath(path)) == root
    return {"path": path, "entries": len(entries()), "unreadable": unreadable_lines(),
            "outside_backup": not inside_top_level,
            "note": ("a subdirectory of the state root: backup39.state_files globs only the top level, "
                     "so this file is not exported and a restore does not overwrite it"
                     if not inside_top_level else
                     "WARNING: the ledger sits at the top level of the state root, where the backup "
                     "archives it and a restore can revert it")}

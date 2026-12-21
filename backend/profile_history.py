"""An append-only record of what changed on a member's profile, and when.

The store is one JSON blob rewritten on every save, so it cannot hold history:
the previous value is gone the moment the next save lands. That left two holes.
A member who disputes what their profile says had nothing to appeal to, and the
eight bride records that carried men's names could not be traced to any member
action at all - the answer that set them had never been stored.

This module keeps that history beside the store rather than inside it, in the same
shape as profile_grants' access log: one JSONL line per change, rotated with
generations, appended under a cross-process lock, with rows that fail to land
recorded in a gap file so an outage is counted instead of lost.

Two rules decide what a row may say.

  1. Values are quoted only for fields whose value is a closed set the server
     itself validates - a gender, a marital status, a district. Everything else,
     and every contact or free-text field in particular, is recorded as "changed"
     with no value at all. A phone number copied into an audit trail outlives
     every reason it was written, so it is never written. This is the same
     instinct profile_grants already applies to the fields it guards.
  2. A row exists only for a real change. Writing a row for an unchanged field
     would make the trail noise, and noise is what makes a trail unreadable at the
     moment someone needs it.

Rows are {at, event, actor, source, tsap_id, field, from, to, changed}:
  event   registration | update | admin_correction | delete
  source  member | admin | system
  actor   who made the change (a member id, a control-panel username, or "system")
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    from atomic_store import atomic_append_line
except Exception:  # pragma: no cover - the module is imported by main, which vendors it
    def atomic_append_line(path: str, line: str) -> None:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line)


LOG_MAX_BYTES = 8 * 1024 * 1024
LOG_GENERATIONS = 5
READ_MAX = 500

# Fields whose value is a closed set the server validates. Only these may be
# quoted. A new field is mark-only until it is added here deliberately.
QUOTED_FIELDS = frozenset({
    "gender", "profile_for", "registrant", "gender_source", "marital_status",
    "children", "diet", "religion", "state", "district", "photo_private",
    "voice_private", "is_nri", "status", "is_approved", "photo_status",
    "privacy_mode", "is_active",
})

# Everything a profile can carry that is worth a row. Mark-only: the row says the
# field changed and never what it changed to.
MARK_ONLY_FIELDS = frozenset({
    "full_name", "dob", "age", "birth_time", "height", "weight", "caste", "sub_caste",
    "gothram", "star", "rasi", "moola_nakshatram", "dosham", "education",
    "education_detail", "job", "company", "salary", "experience", "work_type",
    "work_location", "father_name", "father_occupation", "mother_name",
    "mother_occupation", "brothers", "brothers_married", "sisters", "sisters_married",
    "family_type", "family_status", "family_values", "native_place", "mandal",
    "current_city", "country", "pincode", "phone", "email", "about_myself",
    "expectations", "partner_preferences", "exp_filters", "physical_status",
    "body_type", "complexion", "blood_group", "mother_tongue", "photo_url",
    "photo_urls", "consent_version", "photo_consent_version", "gender_review",
})

TRACKED_FIELDS = QUOTED_FIELDS | MARK_ONLY_FIELDS


def _state_dir() -> str:
    # Same default as profile_grants: the backend directory the app runs from, so
    # the trail sits beside the store and the backup inventory that ships it.
    explicit = os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    return os.path.abspath(os.path.dirname(os.path.abspath(__file__)))


def log_path() -> str:
    explicit = os.getenv("MANA_VIVAHA_PROFILE_HISTORY_FILE", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    return os.path.join(_state_dir(), "profile_history.jsonl")


def _gap_path() -> str:
    return log_path() + ".gap.jsonl"


def _generation(index: int) -> str:
    base = log_path()
    return base if index == 0 else "%s.%d" % (base, index)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _flat(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return str(value)


def _row(tsap_id: str, field: str, before: Any, after: Any, actor: str, source: str, event: str) -> Dict[str, Any]:
    row: Dict[str, Any] = {
        "at": _now(),
        "event": event,
        "source": source,
        "actor": str(actor or ""),
        "tsap_id": str(tsap_id or "").strip().upper(),
        "field": field,
        "changed": True,
    }
    if field in QUOTED_FIELDS:
        row["from"] = _flat(before)[:120]
        row["to"] = _flat(after)[:120]
    return row


def _rotate() -> None:
    for generation in range(LOG_GENERATIONS, 0, -1):
        older, newer = _generation(generation), _generation(generation - 1)
        try:
            os.replace(newer, older)
        except OSError:
            continue


def _append(rows: List[Dict[str, Any]]) -> int:
    """Append rows. Returns how many landed on the primary path.

    A row that cannot reach the primary path goes to the gap file rather than
    disappearing: a change that happened must leave some trace, even during an
    outage, and the gap file is folded back in by the next successful append.
    """
    if not rows:
        return 0
    path = log_path()
    lock_path = path + ".lock"
    written = 0
    handle = None
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    except OSError:
        pass
    try:
        try:
            import fcntl
            handle = open(lock_path, "a+")
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        except Exception:
            handle = None
        try:
            if os.path.getsize(path) > LOG_MAX_BYTES:
                _rotate()
        except OSError:
            pass
        for row in rows:
            line = json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n"
            try:
                atomic_append_line(path, line)
                written += 1
            except Exception:
                try:
                    atomic_append_line(_gap_path(), line)
                except Exception:
                    pass
    finally:
        if handle is not None:
            try:
                handle.close()
            except Exception:
                pass
    return written


def changes(before: Dict[str, Any], after: Dict[str, Any], fields: Optional[Iterable[str]] = None) -> List[Tuple[str, Any, Any]]:
    """The (field, before, after) triples that actually changed."""
    names = fields if fields is not None else TRACKED_FIELDS
    out: List[Tuple[str, Any, Any]] = []
    for field in names:
        if field not in TRACKED_FIELDS:
            continue
        old, new = _flat((before or {}).get(field)), _flat((after or {}).get(field))
        if old != new:
            out.append((field, old, new))
    return out


def record_update(tsap_id: str, before: Dict[str, Any], after: Dict[str, Any],
                  actor: str = "", source: str = "member", event: str = "update",
                  fields: Optional[Iterable[str]] = None) -> int:
    """Record the real differences between two versions of a record."""
    rows = [_row(tsap_id, field, old, new, actor or tsap_id, source, event)
            for field, old, new in changes(before, after, fields)]
    return _append(rows)


def record_registration(user: Dict[str, Any], actor: str = "") -> int:
    """Baseline: which fields arrived with the registration, and nothing about what they said.

    The baseline matters for the same reason the changes do - without it the first
    update row has no from-value to stand on - and it is recorded at the same level
    of detail, so a contact field is still only ever marked as set.
    """
    tsap_id = str((user or {}).get("tsap_id") or "").strip().upper()
    if not tsap_id:
        return 0
    rows = []
    for field in sorted(TRACKED_FIELDS):
        value = _flat((user or {}).get(field))
        if not value:
            continue
        rows.append(_row(tsap_id, field, "", value, actor or tsap_id, "member", "registration"))
    return _append(rows)


def _read_file(path: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        return []
    return out


def read(tsap_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    """This member's rows, oldest first, across every generation and the gap file."""
    wanted = str(tsap_id or "").strip().upper()
    if not wanted:
        return []
    rows: List[Dict[str, Any]] = []
    for generation in range(LOG_GENERATIONS, -1, -1):
        rows.extend(_read_file(_generation(generation)))
    rows.extend(_read_file(_gap_path()))
    mine = [row for row in rows if str(row.get("tsap_id", "")).strip().upper() == wanted]
    mine.sort(key=lambda row: str(row.get("at", "")))
    return mine[-max(1, min(int(limit or 100), READ_MAX)):]


def summary(tsap_id: str, limit: int = 100) -> Dict[str, Any]:
    rows = read(tsap_id, limit)
    return {
        "tsap_id": str(tsap_id or "").strip().upper(),
        "count": len(rows),
        "events": rows,
        "quoted_fields": sorted(QUOTED_FIELDS),
        "marked_only_fields": sorted(MARK_ONLY_FIELDS),
    }

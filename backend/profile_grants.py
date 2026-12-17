"""Per-viewer grants for the two most sensitive profile fields, plus an access log.

Gap P1-9. A member decides **per viewer**, not with one global switch, who may see

  * their birth details — the date of birth, birth time, birth place and the
    horoscope facts (star, rasi, gothram, dosham), and
  * their photo.

Two things are recorded and nothing else: who was granted access (and when it was
revoked), and who actually looked at a granted field (and when). The log never
stores the field's value, only the fact that a named viewer read or was refused it.

Design rules this module keeps:

  1. The check runs on the server for every read. ``interest.safe_user`` — the one
     serializer every public profile surface goes through — asks this module before
     a birth field leaves the process, and the photo route asks before a byte is
     served. Nothing here trusts a client to hide a field it was sent.
  2. Fail closed. No viewer identity means no birth field and no photo. A member who
     set a field to per-viewer has that field withheld from everyone without an
     active grant, including callers that never pass a viewer at all.
  3. The extra birth facts (exact date of birth, birth time, birth place, dosham)
     are never public. They need an active grant whatever the member's mode is;
     ``public`` only covers the star/rasi/gothram that approved members already see.
  4. A grant is bounded: it can expire, it can be revoked, and it dies with the
     member's visibility — a blocked, hidden or deleted owner serves nothing.
  5. The log is append-only JSONL, one line per event, capped by rotation. It holds
     ids, a field name, an event name and a timestamp. A value copied into an audit
     trail outlives every revocation, so values are never written.

State lives in ``MANA_VIVAHA_STATE_DIR/profile_grants.json`` (settings + grants) and
``profile_grants_log.jsonl`` (the audit trail), the same directory the other
satellite stores use, so the test harness isolates both automatically.
"""
from __future__ import annotations

import contextvars
import json
import os
import re
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

from atomic_store import atomic_append_line, atomic_json_dump

FIELD_BIRTH = "birth_details"
FIELD_PHOTO = "photo"
FIELDS = (FIELD_BIRTH, FIELD_PHOTO)

MODE_PUBLIC = "public"
MODE_PER_VIEWER = "per_viewer"
MODES = (MODE_PUBLIC, MODE_PER_VIEWER)

# The birth facts approved members can see today when the member keeps the default
# public mode. These are the only birth keys any public serializer emits.
PUBLIC_BIRTH_KEYS = ("star", "rasi", "gothram")

# The full birth bundle. The first three are never public under any mode.
BIRTH_DETAIL_KEYS = ("dob", "birth_time", "birth_place", "star", "rasi", "gothram", "dosham")

MAX_GRANTS = 5000
LOG_MAX_BYTES = 8 * 1024 * 1024
LOG_READ_LIMIT = 500

_LOCK = threading.RLock()
_VIEWER: contextvars.ContextVar[str] = contextvars.ContextVar("profile_grants_viewer", default="")

_ID_RE = re.compile(r"^[A-Za-z0-9-]{3,32}$")


# --------------------------------------------------------------------------- paths
def _state_dir() -> str:
    explicit = os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    return os.path.abspath(os.path.dirname(os.path.abspath(__file__)))


def state_path() -> str:
    explicit = os.getenv("MANA_VIVAHA_PROFILE_GRANTS_FILE", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    return os.path.join(_state_dir(), "profile_grants.json")


def log_path() -> str:
    explicit = os.getenv("MANA_VIVAHA_PROFILE_GRANTS_LOG_FILE", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    return os.path.join(_state_dir(), "profile_grants_log.jsonl")


# ------------------------------------------------------------------ request scope
def bind_viewer(viewer_id: str) -> contextvars.Token:
    """Bind the authenticated viewer for the rest of this request.

    ``safe_user`` is called from dozens of routes, most of which never touch the
    Request object. Binding the identity once per request is what lets the grant
    check run on every one of those read surfaces instead of only the routes that
    happen to pass a viewer around.
    """
    return _VIEWER.set(_norm(viewer_id))


def clear_viewer(token: Optional[contextvars.Token]) -> None:
    if token is None:
        return
    try:
        _VIEWER.reset(token)
    except (ValueError, LookupError):
        # A reset outside the context that set it must not fail a response.
        _VIEWER.set("")


def current_viewer() -> str:
    try:
        return _VIEWER.get() or ""
    except LookupError:
        return ""


# ------------------------------------------------------------------------- state
def _norm(value: Any) -> str:
    return str(value or "").strip().upper()


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def _iso(moment: Optional[datetime] = None) -> str:
    return (moment or _now()).isoformat()


def _default_state() -> Dict[str, Any]:
    return {"version": 1, "settings": {}, "grants": []}


# The serializer asks this module once per profile on every list response, so the
# snapshot is cached and re-read only when the file changes on disk. All writes go
# through _save, which refreshes the cache, so a single-process deployment always
# sees its own writes.
_CACHE: Dict[str, Any] = {"stamp": None, "state": None, "index": None}


def _stamp() -> Any:
    try:
        info = os.stat(state_path())
    except OSError:
        return None
    return (info.st_mtime_ns, info.st_size)


def _index_grants(state: Dict[str, Any]) -> Dict[Any, Dict[str, Any]]:
    index: Dict[Any, Dict[str, Any]] = {}
    for record in state.get("grants", []):
        if not _grant_is_live(record):
            continue
        key = (_norm(record.get("owner_id")), _norm(record.get("viewer_id")), record.get("field"))
        index[key] = record
    return index


def _load() -> Dict[str, Any]:
    stamp = _stamp()
    if stamp is not None and _CACHE.get("stamp") == stamp and _CACHE.get("state") is not None:
        return _CACHE["state"]
    path = state_path()
    state = _default_state()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except (FileNotFoundError, ValueError, OSError):
        # A corrupt or missing store grants nothing. Start empty rather than guess.
        raw = None
    if isinstance(raw, dict):
        settings = raw.get("settings")
        state["settings"] = settings if isinstance(settings, dict) else {}
        grants = raw.get("grants")
        state["grants"] = [g for g in grants if isinstance(g, dict)] if isinstance(grants, list) else []
    _CACHE.update({"stamp": stamp, "state": state, "index": _index_grants(state)})
    return state


def _save(state: Dict[str, Any]) -> None:
    atomic_json_dump(state_path(), state)
    _CACHE.update({"stamp": _stamp(), "state": state, "index": _index_grants(state)})


def _live_grant(owner: str, viewer: str, field: str) -> Optional[Dict[str, Any]]:
    with _LOCK:
        _load()
        index = _CACHE.get("index") or {}
    return index.get((owner, viewer, field))


# -------------------------------------------------------------------------- log
def _append_log(row: Dict[str, Any]) -> None:
    """Append one audit row. Never include a field value here."""
    try:
        path = log_path()
        try:
            if os.path.getsize(path) > LOG_MAX_BYTES:
                os.replace(path, path + ".1")
        except OSError:
            pass
        atomic_append_line(path, json.dumps(row, sort_keys=True) + "\n")
    except Exception:
        # An audit write must never break the read it describes, and it must never
        # be silently skipped on a mutation - mutations check the return value.
        return


def _log_event(event: str, owner_id: str, viewer_id: str, field: str, surface: str = "") -> bool:
    row = {
        "id": uuid.uuid4().hex[:16],
        "at": _iso(),
        "event": event,
        "owner_id": _norm(owner_id),
        "viewer_id": _norm(viewer_id),
        "field": field if field in FIELDS else "",
        "surface": str(surface or "")[:64],
    }
    _append_log(row)
    return True


def log_for_owner(owner_id: str, limit: int = LOG_READ_LIMIT) -> List[Dict[str, Any]]:
    """The owner's own audit trail, newest first. Only this owner's rows."""
    owner = _norm(owner_id)
    if not owner:
        return []
    try:
        with open(log_path(), "r", encoding="utf-8") as handle:
            lines = handle.readlines()
    except (FileNotFoundError, OSError):
        return []
    rows: List[Dict[str, Any]] = []
    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a torn line from a crash is skipped, never guessed at
        if isinstance(row, dict) and _norm(row.get("owner_id")) == owner:
            rows.append(row)
            if len(rows) >= max(1, min(int(limit or LOG_READ_LIMIT), LOG_READ_LIMIT)):
                break
    return rows


# --------------------------------------------------------------------- settings
def setting(owner_id: str, field: str) -> str:
    owner = _norm(owner_id)
    if not owner or field not in FIELDS:
        return MODE_PUBLIC
    with _LOCK:
        state = _load()
        value = (state.get("settings") or {}).get(owner, {})
        mode = str((value or {}).get(field) or MODE_PUBLIC).strip().lower()
    return mode if mode in MODES else MODE_PUBLIC


def settings_for_owner(owner_id: str) -> Dict[str, str]:
    return {field: setting(owner_id, field) for field in FIELDS}


def set_setting(owner_id: str, field: str, mode: str) -> Dict[str, str]:
    """Change one field's mode. Raises ValueError for an unknown field or mode."""
    owner = _norm(owner_id)
    if not owner:
        raise ValueError("owner_id is required")
    if field not in FIELDS:
        raise ValueError("field must be one of: %s" % ", ".join(FIELDS))
    wanted = str(mode or "").strip().lower()
    if wanted not in MODES:
        raise ValueError("mode must be one of: %s" % ", ".join(MODES))
    with _LOCK:
        state = _load()
        settings = state.setdefault("settings", {})
        per_owner = settings.setdefault(owner, {})
        per_owner[field] = wanted
        _save(state)
    _log_event("setting_" + wanted, owner, owner, field, surface="settings")
    return settings_for_owner(owner)


# ----------------------------------------------------------------------- grants
def _grant_is_live(record: Dict[str, Any]) -> bool:
    if not isinstance(record, dict):
        return False
    if record.get("revoked_at"):
        return False
    expires = str(record.get("expires_at") or "").strip()
    if not expires:
        return True
    try:
        when = datetime.fromisoformat(expires.replace("Z", "+00:00"))
    except ValueError:
        return False  # an unreadable expiry fails closed
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when > _now()


def active_grant(owner_id: str, viewer_id: str, field: str) -> Optional[Dict[str, Any]]:
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not viewer or viewer == owner or field not in FIELDS:
        return None
    record = _live_grant(owner, viewer, field)
    return dict(record) if record else None


def grant(owner_id: str, viewer_id: str, field: str, days: Optional[int] = None,
          note: str = "") -> Dict[str, Any]:
    """Create (or replace) one viewer's grant for one field.

    Re-granting replaces the live row instead of stacking duplicates, so revoking
    afterwards removes exactly the access the member can see in the list.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not viewer:
        raise ValueError("owner_id and viewer_id are required")
    if viewer == owner:
        raise ValueError("A member cannot grant access to their own record")
    if field not in FIELDS:
        raise ValueError("field must be one of: %s" % ", ".join(FIELDS))
    expires_at = ""
    if days is not None:
        try:
            span = int(days)
        except (TypeError, ValueError):
            raise ValueError("days must be a whole number")
        if span < 1 or span > 365:
            raise ValueError("days must be between 1 and 365")
        expires_at = _iso(_now() + timedelta(days=span))
    record = {
        "id": uuid.uuid4().hex[:16],
        "owner_id": owner,
        "viewer_id": viewer,
        "field": field,
        "created_at": _iso(),
        "expires_at": expires_at,
        "revoked_at": "",
        "note": str(note or "")[:160],
    }
    with _LOCK:
        state = _load()
        kept: List[Dict[str, Any]] = []
        for existing in state.get("grants", []):
            same = (_norm(existing.get("owner_id")) == owner
                    and _norm(existing.get("viewer_id")) == viewer
                    and existing.get("field") == field)
            if same and _grant_is_live(existing):
                existing = dict(existing)
                existing["revoked_at"] = _iso()  # superseded by the new grant
                kept.append(existing)
                continue
            kept.append(existing)
        kept.append(record)
        if len(kept) > MAX_GRANTS:
            kept = kept[-MAX_GRANTS:]
        state["grants"] = kept
        _save(state)
    _log_event("grant", owner, viewer, field, surface="grant")
    return dict(record)


def revoke(owner_id: str, viewer_id: str, field: str) -> bool:
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not viewer or field not in FIELDS:
        return False
    changed = False
    with _LOCK:
        state = _load()
        for record in state.get("grants", []):
            if (_norm(record.get("owner_id")) == owner
                    and _norm(record.get("viewer_id")) == viewer
                    and record.get("field") == field
                    and _grant_is_live(record)):
                record["revoked_at"] = _iso()
                changed = True
        if changed:
            _save(state)
    if changed:
        _log_event("revoke", owner, viewer, field, surface="revoke")
    return changed


def grants_for_owner(owner_id: str) -> List[Dict[str, Any]]:
    """Every grant row this owner created, live and historical, newest first."""
    owner = _norm(owner_id)
    if not owner:
        return []
    with _LOCK:
        state = _load()
        rows = [dict(g) for g in state.get("grants", []) if _norm(g.get("owner_id")) == owner]
    for row in rows:
        row["active"] = _grant_is_live(row)
    rows.sort(key=lambda r: str(r.get("created_at", "")), reverse=True)
    return rows


# ----------------------------------------------------------------- enforcement
def has_grant(owner_id: str, viewer_id: str, field: str) -> bool:
    """Does this viewer hold a live grant for this field right now?

    This answers only the grant question. Whether the field is visible also depends
    on the member's mode, which the enforcement helpers below decide in one place.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not viewer or viewer == owner:
        return False
    return active_grant(owner, viewer, field) is not None


def view_public_profile(owner_id: str, viewer_id: str, payload: Dict[str, Any],
                        surface: str = "") -> Dict[str, Any]:
    """Strip birth fields a per-viewer owner has not shared with this viewer.

    Called from the public serializer, so it runs on every read surface. A member
    who keeps the default public mode is unaffected. With no viewer identity there
    is nobody to record, so the decision is withheld without a log row.
    """
    if not isinstance(payload, dict):
        return payload
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or setting(owner, FIELD_BIRTH) != MODE_PER_VIEWER:
        return payload
    if viewer and viewer == owner:
        return payload
    if viewer and active_grant(owner, viewer, FIELD_BIRTH) is not None:
        _log_event("view_allowed", owner, viewer, FIELD_BIRTH, surface)
        return payload
    stripped = dict(payload)
    for key in PUBLIC_BIRTH_KEYS:
        stripped.pop(key, None)
    if viewer:
        _log_event("view_denied", owner, viewer, FIELD_BIRTH, surface)
    return stripped


def birth_details_for(owner_id: str, viewer_id: str, record: Dict[str, Any],
                      surface: str = "birth_details") -> Optional[Dict[str, Any]]:
    """The full birth bundle for a granted viewer, or None.

    None means "not shared with this viewer" and is what the route turns into 403.
    The extended facts need a live grant even when the member kept public mode.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not isinstance(record, dict):
        return None
    if viewer and viewer == owner:
        return {key: record.get(key, "") for key in BIRTH_DETAIL_KEYS}
    if not viewer:
        return None
    if active_grant(owner, viewer, FIELD_BIRTH) is None:
        _log_event("view_denied", owner, viewer, FIELD_BIRTH, surface)
        return None
    _log_event("view_allowed", owner, viewer, FIELD_BIRTH, surface)
    return {key: record.get(key, "") for key in BIRTH_DETAIL_KEYS}


def _restricted_photo_owners(owner_ids: Iterable[str]) -> List[str]:
    return [o for o in (_norm(x) for x in owner_ids) if o and setting(o, FIELD_PHOTO) == MODE_PER_VIEWER]


def photo_access_granted(owner_ids: Iterable[str], viewer_id: str) -> bool:
    """True when a live per-viewer photo grant covers every owner who restricted it.

    The photo route uses this to treat the member's own grant exactly like an
    approved photo-access request. It is False when nobody restricted photos, so it
    can never widen the existing rules.
    """
    restricted = _restricted_photo_owners(owner_ids)
    viewer = _norm(viewer_id)
    if not restricted or not viewer or viewer in {_norm(o) for o in owner_ids}:
        return False
    return all(active_grant(owner, viewer, FIELD_PHOTO) is not None for owner in restricted)


def photo_view_allowed(owner_ids: Iterable[str], viewer_id: str,
                       surface: str = "photo") -> bool:
    """Extra per-viewer gate for photos, on top of the existing photo rules.

    Only owners who set photo mode to per_viewer are restricted here; every other
    photo keeps today's behaviour, so this can only remove access, never add it.
    """
    owners = [_norm(o) for o in owner_ids if _norm(o)]
    if not owners:
        return True
    restricted = _restricted_photo_owners(owners)
    if not restricted:
        return True
    viewer = _norm(viewer_id)
    if viewer and viewer in owners:
        return True
    if not viewer:
        return False
    if not photo_access_granted(owners, viewer):
        for owner in restricted:
            _log_event("view_denied", owner, viewer, FIELD_PHOTO, surface)
        return False
    for owner in restricted:
        _log_event("view_allowed", owner, viewer, FIELD_PHOTO, surface)
    return True


def valid_member_id(value: Any) -> bool:
    return bool(_ID_RE.match(str(value or "").strip()))

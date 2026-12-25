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
     a birth field leaves the process, and the photo, card, preview-image and
     broadcast paths ask before they render one. Nothing here trusts a client to
     hide a field it was sent.
  2. Fail closed. No viewer identity means no birth field and no photo. A member who
     set a field to per-viewer has that field withheld from everyone without an
     active grant, including callers that never pass a viewer at all.
  3. An unreadable store fails closed too. A missing store means "nobody has set
     anything yet"; a corrupt one means "we cannot know who set what", and that
     second state restricts every member's birth details rather than publishing
     them. Mutations refuse to run against a corrupt store instead of overwriting
     other members' settings with an empty file.
  4. The extra birth facts (exact date of birth, birth time, birth place, dosham)
     are never public. They need an active grant whatever the member's mode is;
     ``public`` only covers the star/rasi/gothram that approved members already see.
  5. A grant is bounded: it always expires, it can be revoked, and it dies with the
     member's visibility — a blocked, hidden or deleted owner serves nothing. The
     expiry is re-checked on every call, not only when the cache is built, because a
     time-bounded grant that outlives its window is the failure a member will assume
     cannot happen.
  6. The log is append-only JSONL, one line per event, rotated with generations and
     read across them. It holds ids, a field name, an event name and a timestamp. A
     value copied into an audit trail outlives every revocation, so values are never
     written. A mutation whose audit row cannot be written is rolled back rather than
     succeeding silently; a failed row on a *read* is counted and reported through
     ``audit_health`` instead of breaking the page.
  7. Durability has a limit, and anyone reading this file as a complete audit trail has
     to know it. Grant and setting rows are written straight through. A read row is
     queued in memory and written when the queue fills (25 rows), when the owner opens
     their log, or when the process shuts down. The queue is one list for the whole
     process, not one per member, so at most 24 rows can be held. A hard kill loses
     those rows, and on a quiet site a row can wait in memory for an unbounded time
     because nothing else writes it. When a row is written is therefore not under any
     member's or operator's control: one owner opening their page writes another
     owner's queued rows. Write-through on reads would remove both limits, and the
     condition for doing it is traffic rather than preference: once flushes happen
     often enough that a per-view append is not the dominant cost of a profile view,
     it is free. Twenty members and low traffic is why it has not been done.
     And the loss is not merely possible, it is invisible: ``audit_health`` counts rows a
     *mutation* failed to write while the process runs, and it does not cover the shutdown
     path at all, so a flush that raises on the way down leaves no counter, no health
     signal and no row. The only trace is the stderr line the shutdown hook prints, and a
     deploy that never reads stderr loses the fact along with the rows.

Staff surfaces are an explicit exception to rule 1: moderation and owner tooling read
raw records (``/api/admin``, ``/control``) so a reviewer can see what a member
submitted. That is intended, it is not a member-facing read, and it is why the checks
here are wired into member-facing routes rather than into the stores themselves.

State lives in ``MANA_VIVAHA_STATE_DIR/profile_grants.json`` (settings + grants) and
``profile_grants_log.jsonl`` (the audit trail), the same directory the other
satellite stores use, so the test harness isolates both automatically.

RECOVERY AFTER A QUARANTINE — the steps to follow if the store is ever unreadable
  1. The backend log carries one line: "[PROFILE-GRANTS] grant store was unreadable;
     quarantined and every member restricted until a setting is written again".
  2. Check /api/admin/health with the admin key and read profile_grants.store_status.
     It says "quarantined" while the marker is in place, and audit_gaps shows any
     mutation whose log row was late.
  3. The broken bytes were moved aside, not deleted, to
     profile_grants.json.corrupt-<UTC timestamp> next to the live store. Keep that
     file: it is the only copy of the settings and grants that were in the store
     before the corruption.
  4. Until it is resolved, every member's birth details and per-viewer photos are
     withheld from everyone. A member who opens their privacy settings and saves a
     choice restores that member only, so nobody has to wait for the operator to act.
  5. To restore everyone at once: repair the quarantined file by hand and confirm it
     parses, then MERGE it, do not replace it. Replacing the live file with the
     repaired copy throws away every choice a member saved during the quarantine and
     publishes the very fields they had just restricted. Run, from the backend
     directory:
         python -c "import profile_grants as g; print(g.merge_recovered_store('/path/to/profile_grants.json.corrupt-<timestamp>'))"
     It keeps the live settings for every member who has one, fills in the members who
     have none from the repaired copy, unions the grants, and clears the fail-closed
     marker. The next request picks it up without a restart; the summary it prints says
     what was kept, what was restored and how many grants the store now holds.
  6. Do NOT delete the live file to "clear" the state. A missing store reads as
     "nobody has chosen anything yet", which is the public default for every member;
     deleting it would turn the restriction off instead of off-and-on-again. Deleting
     is only correct when you mean "start from no settings at all", with the members
     told first.
"""
from __future__ import annotations

import contextvars
import glob
import json
import os
import re
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

from atomic_store import atomic_append_line, atomic_json_dump, atomic_write_bytes

FIELD_BIRTH = "birth_details"
FIELD_PHOTO = "photo"
# The star, rasi and gothram that approved members see under the default public mode.
# It is not a grantable field: there is nothing to grant, because the member's mode
# already decides it. It is a field in the *log* because it is a disclosure in its own
# right, and recording it as "birth_details" told a member their date of birth had been
# opened when the payload carried only the star and the rasi.
FIELD_ASTRO = "astro"
# The voice note is not a grantable field either, and for the same reason as the star:
# there is no separate decision to make. A member makes ONE decision about her media,
# and her voice follows it. It is a field in the *log* because it is a disclosure in its
# own right - "who heard my voice note" is a question the member can now ask, and it is
# not answered by a row that says "photo".
FIELD_VOICE = "voice"
FIELDS = (FIELD_BIRTH, FIELD_PHOTO)
LOG_FIELDS = (FIELD_BIRTH, FIELD_PHOTO, FIELD_ASTRO, FIELD_VOICE)

MODE_PUBLIC = "public"
MODE_PER_VIEWER = "per_viewer"
MODES = (MODE_PUBLIC, MODE_PER_VIEWER)

# The birth facts approved members can see today when the member keeps the default
# public mode. These are the only birth keys any public serializer emits.
PUBLIC_BIRTH_KEYS = ("star", "rasi", "gothram")

# The full birth bundle. The first three are never public under any mode.
BIRTH_DETAIL_KEYS = ("dob", "birth_time", "birth_place", "star", "rasi", "gothram", "dosham")

# Every surface name the code passes to a visibility check or to the read log.
# A surface is what the audit row says the disclosure happened on, and until this
# set existed there was nothing for a new name to be wrong against: "score_match"
# was invented by a scorer that logged two phantom rows per comparison, and no
# test could object because no list existed to object to. Adding a name is a
# deliberate act now - edit this set, and the test that scans the source will
# hold every caller to it.
KNOWN_SURFACES = frozenset({
    "astro_guna",       # guna/porutham view
    "birth_details",    # the birth-details route
    "card",             # the rendered member card
    "gothram_check",    # the two-profile gothram check
    "grant",            # a grant being written
    "interest_card",    # the owner's interest notification card
    "match_score_pair", # the matches row comparison
    "og_profile",       # the link-preview card
    "photo",            # photo payload or media
    "profile",          # the profile payload itself
    "publisher",        # the publisher-side record
    "recovery",         # a corrupt-store recovery
    "revoke",           # a grant being revoked
    "safe_user",        # the serialized public record
    "settings",         # a member changing her own setting
    "signed_link",      # a signed media link handed out
    "voice",            # voice note media
})

# How long a named grant lasts. A blank field means the default, not forever: a
# member who never typed a number has not asked for an endless grant, and the log
# and the grant list both show her the end date so the window is never implicit.
GRANT_DEFAULT_DAYS = 30
GRANT_MAX_DAYS = 365
MAX_GRANTS = 5000
LOG_MAX_BYTES = 8 * 1024 * 1024
LOG_GENERATIONS = 3          # profile_grants_log.jsonl.1 .. .3 kept behind the live file
LOG_READ_LIMIT = 500
LOG_READ_MAX_LINES = 200000  # bounded read across generations

# Member-facing copy. The log keeps recent activity across a few generations, not a
# lifetime history, and the page must not imply otherwise.
# The screen renders these under its own "Recent activity" heading, so the note
# never repeats the heading label.
LOG_KEPT_NOTE_EN = ("Who you shared this with, and who opened it. We keep the most recent "
                    "entries; older ones roll off.")
LOG_KEPT_NOTE_TE = ("మీరు ఎవరికి ఇచ్చారు, ఎవరు తెరిచారు. ఇటీవలి ఎంట్రీలు మాత్రమే ఉంచుతాము; "
                    "పాతవి తొలగిపోతాయి.")

_LOCK = threading.RLock()
_LOG_LOCK = threading.RLock()
_VIEWER: contextvars.ContextVar[str] = contextvars.ContextVar("profile_grants_viewer", default="")

_ID_RE = re.compile(r"^[A-Za-z0-9-]{3,32}$")
_AUDIT_FAILURES = {"count": 0, "warned": False, "gaps": 0, "last_gap_at": ""}
# A media request whose file resolves to no member owner has nobody whose setting could
# allow it. That is a data problem rather than a permission, so the gate denies it and
# counts it here; audit_health() publishes the count as profile_grants.no_owner_denials
# so an operator sees a media file that has lost its owner instead of it reading as public.
_NO_OWNER_DENIALS = {"count": 0}


class StoreUnreadable(RuntimeError):
    """The grant store exists but cannot be parsed, so nothing may be written to it."""


class AuditWriteFailed(RuntimeError):
    """A grant change could not be recorded, so it was rolled back."""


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
    return {"version": 1, "settings": {}, "grants": [], "fail_closed": False}


def _gap_log_path() -> str:
    """Where a row goes when the primary log path itself is broken.

    A revoke must never be refused because the audit trail is unavailable, so the
    row is written beside the broken path instead and counted as a gap.
    """
    return log_path() + ".gap.jsonl"


# The serializer asks this module once per profile on every list response, so the
# snapshot is cached and re-read only when the file changes on disk. All writes go
# through _save, which refreshes the cache, so a single-process deployment always
# sees its own writes. The grant index is a lookup accelerator only: expiry is
# re-checked per call in _live_grant, so a cached row cannot outlive its window.
_CACHE: Dict[str, Any] = {"stamp": None, "state": None, "index": None, "status": "absent"}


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


def _quarantine_corrupt_store(raw_bytes: bytes) -> bool:
    """Keep a copy of a corrupt store, then leave a fail-closed marker in its place.

    Re-parsing a broken file on every request would cost a parse per profile read and
    give an operator no signal; leaving it alone would also mean the restrictions it
    used to hold silently vanish the moment somebody deletes it. So the broken bytes
    are copied aside for inspection, and the replacement store carries ``fail_closed``.

    Order matters and is the whole point of this function: copy first, then write the
    replacement over the live path, and only report success once the live path holds a
    readable fail-closed store. Renaming first and failing the replacement write would
    leave no live store at all, and "no store" reads as "nobody has chosen anything",
    which is the public default: a disk-full error would publish every per-viewer
    member's birth details instead of restricting them.
    """
    path = state_path()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    copy_path = "%s.corrupt-%s" % (path, stamp)
    try:
        atomic_write_bytes(copy_path, raw_bytes, mode=0o600)
    except OSError:
        # Could not preserve the bytes, so do not touch the live file at all: the next
        # request re-detects the corruption and fails closed in memory.
        return False
    replacement = _default_state()
    replacement["fail_closed"] = True
    replacement["quarantined_at"] = _iso()
    replacement["quarantined_from"] = os.path.basename(copy_path)
    try:
        atomic_json_dump(path, replacement)
    except OSError:
        return False
    try:
        os.chmod(copy_path, 0o600)
    except OSError:
        pass
    try:
        print("[PROFILE-GRANTS] grant store was unreadable; quarantined and every member "
              "restricted until a setting is written again", file=sys.stderr)
    except Exception:
        pass
    return True


def _load() -> Dict[str, Any]:
    stamp = _stamp()
    if stamp is not None and _CACHE.get("stamp") == stamp and _CACHE.get("state") is not None:
        return _CACHE["state"]
    state = _default_state()
    status = "absent"
    path = state_path()
    raw_bytes = b""
    try:
        with open(path, "rb") as handle:
            raw_bytes = handle.read()
        raw = json.loads(raw_bytes.decode("utf-8"))
    except FileNotFoundError:
        raw, status = None, "absent"
    except (ValueError, UnicodeDecodeError):
        # The bytes exist and do not parse: we cannot know who restricted what, so this
        # is the one case that quarantines.
        raw, status = None, "unreadable"
    except OSError:
        # A read error (EACCES, EMFILE, EIO, ESTALE) says nothing about the contents.
        # Fail closed in memory, leave the file alone, and try again on the next call;
        # quarantining here would take the whole feature down for a transient condition.
        blocked = _default_state()
        blocked["fail_closed"] = True
        _CACHE["status"] = "unavailable"   # reported, not cached: the next call retries
        return blocked
    else:
        if isinstance(raw, dict):
            status = "ok"
        else:
            raw, status = None, "unreadable"
    if status == "unreadable":
        if not _quarantine_corrupt_store(raw_bytes):
            # The copy or the replacement write failed, so the live file was left alone.
            # Report it as a transient unavailability: fail closed in memory, retry later.
            blocked = _default_state()
            blocked["fail_closed"] = True
            _CACHE["status"] = "unavailable"
            return blocked
        raw = {"version": 1, "settings": {}, "grants": [], "fail_closed": True}
        status = "quarantined"
        stamp = _stamp()
    if status == "absent":
        # A quarantined copy with no live store means the live path went missing after a
        # corruption. That must read as restricted, never as "nobody has chosen anything".
        try:
            leftovers = glob.glob(path + ".corrupt-*")
        except Exception:
            leftovers = []
        if leftovers:
            replacement = _default_state()
            replacement["fail_closed"] = True
            replacement["quarantined_at"] = _iso()
            replacement["quarantined_from"] = os.path.basename(leftovers[-1])
            try:
                atomic_json_dump(path, replacement)
                raw, status, stamp = replacement, "quarantined", _stamp()
            except OSError:
                blocked = _default_state()
                blocked["fail_closed"] = True
                _CACHE["status"] = "unavailable"
                return blocked
    if status in ("ok", "quarantined"):
        settings = raw.get("settings")
        state["settings"] = settings if isinstance(settings, dict) else {}
        grants = raw.get("grants")
        state["grants"] = [g for g in grants if isinstance(g, dict)] if isinstance(grants, list) else []
        state["fail_closed"] = bool(raw.get("fail_closed"))
        if state["fail_closed"] and status == "ok":
            # A store that carries the marker is quarantined however it was reached,
            # including a fresh process reading the file the quarantine wrote.
            status = "quarantined"
    _CACHE.update({"stamp": stamp, "state": state, "status": status,
                   "index": _index_grants(state)})
    return state


def store_status() -> str:
    """'ok', 'absent' (nobody has set anything yet), 'quarantined' or 'unreadable'.

    'quarantined' and 'unreadable' both fail closed; a quarantined store is a readable
    file that carries the fail-closed marker after the broken bytes were moved aside.
    """
    with _LOCK:
        _load()
        return str(_CACHE.get("status") or "absent")


def _save(state: Dict[str, Any]) -> None:
    """Persist the store. ``fail_closed`` survives every write: a member writing a
    setting after a quarantine restores that member's own choice, never everyone's."""
    atomic_json_dump(state_path(), state)
    status = "quarantined" if state.get("fail_closed") else "ok"
    _CACHE.update({"stamp": _stamp(), "state": state, "status": status,
                   "index": _index_grants(state)})


def _require_writable() -> None:
    if store_status() == "unreadable":
        raise StoreUnreadable("The grant store is unreadable; refusing to overwrite it")


def _live_grant(owner: str, viewer: str, field: str) -> Optional[Dict[str, Any]]:
    with _LOCK:
        _load()
        index = _CACHE.get("index") or {}
        record = index.get((owner, viewer, field))
    # Re-checked on every call: the index may have been built before the grant expired.
    if record is not None and _grant_is_live(record):
        return record
    return None


# -------------------------------------------------------------------------- log
def _log_generation(index: int) -> str:
    base = log_path()
    return base if index == 0 else "%s.%d" % (base, index)


def _rotate_log() -> None:
    """Shift generations under the log lock. Called with _LOG_LOCK held."""
    for generation in range(LOG_GENERATIONS, 0, -1):
        older, newer = _log_generation(generation), _log_generation(generation - 1)
        try:
            os.replace(newer, older)
        except OSError:
            continue


def _fold_gap_file() -> None:
    """Move rows recorded during a log outage into the main trail once it works again.

    One rule for the audit trail instead of two: the gap file exists only while the
    primary path is failing, and its rows are appended to the log and the file removed
    the next time an append succeeds. Called with _LOG_LOCK held.
    """
    gap = _gap_log_path()
    try:
        if os.path.getsize(gap) == 0:
            os.remove(gap)
            return
        with open(gap, "r", encoding="utf-8") as handle:
            pending = [line for line in handle if line.strip()]
    except OSError:
        return
    try:
        for line in pending:
            atomic_append_line(log_path(), line if line.endswith("\n") else line + "\n")
        os.remove(gap)
    except OSError:
        return


def _append_gap_row(row: Dict[str, Any]) -> None:
    """Record a mutation whose row did not reach the primary log. Bounded like the log."""
    gap = _gap_log_path()
    try:
        if os.path.getsize(gap) > LOG_MAX_BYTES:
            os.replace(gap, gap + ".1")
    except OSError:
        pass
    try:
        atomic_append_line(gap, json.dumps(dict(row, gap=True), sort_keys=True) + "\n")
    except Exception:
        pass


def _append_log(row: Dict[str, Any]) -> bool:
    """Append one audit row. Returns False when the row could not be written.

    Never include a field value here. Rotation and the append are serialised so two
    concurrent appenders cannot both rotate (which would drop a generation), and the
    cross-process lock file keeps that true once more than one worker runs.
    """
    line = json.dumps(row, sort_keys=True) + "\n"
    with _LOG_LOCK:
        handle = None
        try:
            path = log_path()
            lock_path = path + ".lock"
            try:
                import fcntl
                handle = open(lock_path, "a+")
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            except Exception:
                handle = None  # best effort: the in-process lock still serialises
            try:
                if os.path.getsize(path) > LOG_MAX_BYTES:
                    _rotate_log()
            except OSError:
                pass
            atomic_append_line(path, line)
            _fold_gap_file()
            return True
        except Exception:
            return False
        finally:
            if handle is not None:
                try:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                except Exception:
                    pass
                try:
                    handle.close()
                except Exception:
                    pass


# View rows are the only rows a read can produce, and a restricted owner's profile can
# be read many times a minute. They are queued and written in one batch instead of
# taking the store lock on the request path: the record is the same, it is just not
# paid for per render. Mutation rows (grant, revoke, setting, recovered) stay
# synchronous and critical, because those are the ones a member would notice missing.
_VIEW_BUFFER: List[Dict[str, Any]] = []
VIEW_BUFFER_LIMIT = 25


def _row(event: str, owner_id: str, viewer_id: str, field: str, surface: str = "",
         reason: str = "") -> Dict[str, Any]:
    row = {
        "id": uuid.uuid4().hex[:16],
        "at": _iso(),
        "event": event,
        "owner_id": _norm(owner_id),
        "viewer_id": _norm(viewer_id),
        "field": field if field in LOG_FIELDS else "",
        "surface": str(surface or "")[:64],
    }
    # Why this row exists, when the answer is not the obvious one. A denial has two
    # causes that look identical from outside - no grant, and a block - and a log that
    # cannot tell them apart cannot prove either. The key is absent on rows that carry
    # no reason, so older rows keep exactly the shape they were written with.
    if reason:
        row["reason"] = str(reason)[:32]
    return row


def _log_view(event: str, owner_id: str, viewer_id: str, field: str, surface: str = "",
              reason: str = "") -> None:
    """Queue a view row; it is written by flush_views(), or when the buffer fills."""
    row = _row(event, owner_id, viewer_id, field, surface, reason)
    with _LOG_LOCK:
        _VIEW_BUFFER.append(row)
        if len(_VIEW_BUFFER) >= VIEW_BUFFER_LIMIT:
            flush_views()


def flush_views() -> int:
    """Write every queued view row. Returns how many rows were written.

    Called before the owner reads their log, so the member always sees their own
    activity, and when the buffer fills so a busy server does not hold rows for long.
    """
    with _LOG_LOCK:
        pending = list(_VIEW_BUFFER)
        _VIEW_BUFFER.clear()
        written = 0
        for row in pending:
            if _append_log(row):
                written += 1
            else:
                _AUDIT_FAILURES["count"] += 1
        return written


def fold_leftovers() -> int:
    """Fold gap rows left by a previous process into the log; returns how many moved.

    A hard kill takes the read queue with it, because the queue lives in the dead
    process's memory: a fresh process has nothing to flush. What does survive is the
    gap file, where a mutation recorded the row its primary append could not write.
    Startup is the one moment those rows can be folded without waiting for a member to
    open their log, so the boot path calls this before the port opens.
    """
    gap = _gap_log_path()
    try:
        with open(gap, "r", encoding="utf-8") as handle:
            pending = sum(1 for line in handle if line.strip())
    except OSError:
        return 0
    if not pending:
        try:
            os.remove(gap)
        except OSError:
            pass
        return 0
    with _LOG_LOCK:
        _fold_gap_file()
        return 0 if os.path.exists(gap) else pending


def _log_event(event: str, owner_id: str, viewer_id: str, field: str, surface: str = "",
               critical: bool = False) -> bool:
    row = _row(event, owner_id, viewer_id, field, surface)
    if _append_log(row):
        return True
    _AUDIT_FAILURES["count"] += 1
    if critical:
        # A mutation happened and its row did not reach the primary log. Keep the row
        # beside the broken path so the member's record is late, not missing.
        _AUDIT_FAILURES["gaps"] += 1
        _AUDIT_FAILURES["last_gap_at"] = row["at"]
        _append_gap_row(row)
    if not _AUDIT_FAILURES["warned"]:
        _AUDIT_FAILURES["warned"] = True
        try:
            print("[PROFILE-GRANTS] audit write failed; reads continue and mutations record a gap",
                  file=sys.stderr)
        except Exception:
            pass
    return False


def grants_without_expiry() -> Optional[int]:
    """How many live grants still have no end date, or None if the store is unreadable.

    A grant created before a blank days field meant GRANT_DEFAULT_DAYS was stored with
    no expiry, and it keeps it: nothing rewrites an old row, so those members' access
    is neither shortened nor extended by the change. The number is published because
    closing them is a migration somebody has to decide to run, and that decision needs
    a count rather than an estimate. Revoked and expired rows are not counted - they
    grant nothing - and a store we cannot read reports None rather than zero, because
    an unreadable store is not an empty one.
    """
    try:
        with _LOCK:
            state = _load()
        return sum(1 for row in (state.get("grants") or [])
                   if isinstance(row, dict) and not row.get("revoked_at")
                   and not str(row.get("expires_at") or "").strip())
    except Exception:
        return None


def audit_health() -> Dict[str, Any]:
    """How the audit trail itself is doing, so a member can see a degraded log."""
    flush_views()
    return {"audit_failures": int(_AUDIT_FAILURES["count"]),
            "audit_gaps": int(_AUDIT_FAILURES["gaps"]),
            "no_owner_denials": int(_NO_OWNER_DENIALS["count"]),
            "grants_without_expiry": grants_without_expiry(),
            "last_gap_at": _AUDIT_FAILURES["last_gap_at"],
            "store_status": store_status(),
            "log_generations": LOG_GENERATIONS,
            "log_kept_note_en": LOG_KEPT_NOTE_EN,
            "log_kept_note_telugu": LOG_KEPT_NOTE_TE}


def _read_log_lines() -> List[str]:
    """All log lines: rotated generations plus any rows recorded during a log outage."""
    lines: List[str] = []
    for generation in range(LOG_GENERATIONS, -1, -1):
        try:
            with open(_log_generation(generation), "r", encoding="utf-8") as handle:
                lines.extend(handle.readlines())
        except (FileNotFoundError, OSError):
            continue
        if len(lines) >= LOG_READ_MAX_LINES:
            break
    for gap_path in (_gap_log_path() + ".1", _gap_log_path()):
        try:
            with open(gap_path, "r", encoding="utf-8") as handle:
                lines.extend(handle.readlines())
        except (FileNotFoundError, OSError):
            continue
    return lines


def log_for_owner(owner_id: str, limit: int = LOG_READ_LIMIT) -> List[Dict[str, Any]]:
    """The owner's own audit trail, newest first, across rotated generations."""
    owner = _norm(owner_id)
    if not owner:
        return []
    flush_views()
    rows: List[Dict[str, Any]] = []
    for line in _read_log_lines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a torn line from a crash is skipped, never guessed at
        if isinstance(row, dict) and _norm(row.get("owner_id")) == owner:
            rows.append(row)
    rows.sort(key=lambda r: str(r.get("at", "")), reverse=True)
    return rows[:max(1, min(int(limit or LOG_READ_LIMIT), LOG_READ_LIMIT))]


# --------------------------------------------------------------------- settings
def setting(owner_id: str, field: str) -> str:
    owner = _norm(owner_id)
    if not owner or field not in FIELDS:
        return MODE_PUBLIC
    with _LOCK:
        state = _load()
        value = (state.get("settings") or {}).get(owner, {})
        chosen = (value or {}).get(field)
        fail_closed = bool(state.get("fail_closed"))
    if chosen:
        mode = str(chosen).strip().lower()
        return mode if mode in MODES else MODE_PUBLIC
    if fail_closed:
        # The store was quarantined, so we cannot know what this member chose. The
        # restricting answer is the only safe one until they choose again. An absent
        # store is different: nobody has chosen anything yet.
        return MODE_PER_VIEWER
    return MODE_PUBLIC


def settings_for_owner(owner_id: str) -> Dict[str, str]:
    return {field: setting(owner_id, field) for field in FIELDS}


def set_setting(owner_id: str, field: str, mode: str) -> Dict[str, str]:
    """Change one field's mode. Raises ValueError for an unknown field or mode.

    The load-mutate-save below is serialised by an in-process lock only. That is
    correct for the single-worker deployment this app runs (PM2, one backend
    process); a second worker would need a file lock here before two members'
    settings could race. Whoever scales the worker count owns that change.
    """
    owner = _norm(owner_id)
    if not owner:
        raise ValueError("owner_id is required")
    if field not in FIELDS:
        raise ValueError("field must be one of: %s" % ", ".join(FIELDS))
    wanted = str(mode or "").strip().lower()
    if wanted not in MODES:
        raise ValueError("mode must be one of: %s" % ", ".join(MODES))
    with _LOCK:
        _require_writable()
        state = json.loads(json.dumps(_load()))
        per_owner = state.setdefault("settings", {}).setdefault(owner, {})
        previous_mode = per_owner.get(field)
        per_owner[field] = wanted
        _save(state)
    if not _log_event("setting_" + wanted, owner, owner, field, surface="settings"):
        # Undo only this one field, re-loaded under the lock. Writing a whole earlier
        # snapshot back would also undo another member's write made in the meantime.
        with _LOCK:
            fresh = json.loads(json.dumps(_load()))
            owner_settings = fresh.setdefault("settings", {}).setdefault(owner, {})
            if previous_mode is None:
                owner_settings.pop(field, None)
            else:
                owner_settings[field] = previous_mode
            _save(fresh)
        raise AuditWriteFailed("The change could not be recorded; nothing was changed")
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

    Every grant this writes ends. A member who leaves the days field blank is not
    choosing "forever"; she is choosing nothing, and a default she never saw must
    not be the widest one available. Blank means GRANT_DEFAULT_DAYS, an explicit
    number is honoured up to GRANT_MAX_DAYS, and a grant that never ends is not
    something this function can produce. Rows already stored with no expiry keep
    theirs: this changes what a new grant is, not what an old one was.

    The load-mutate-save below is serialised by an in-process lock only; see the
    note in ``set_setting`` before running more than one worker.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not viewer:
        raise ValueError("owner_id and viewer_id are required")
    if viewer == owner:
        raise ValueError("A member cannot grant access to their own record")
    if field not in FIELDS:
        raise ValueError("field must be one of: %s" % ", ".join(FIELDS))
    if days is None or (isinstance(days, str) and not days.strip()):
        span = GRANT_DEFAULT_DAYS
    else:
        try:
            span = int(days)
        except (TypeError, ValueError):
            raise ValueError("days must be a whole number")
        if span < 1 or span > GRANT_MAX_DAYS:
            raise ValueError("days must be between 1 and %d" % GRANT_MAX_DAYS)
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
    superseded: List[str] = []
    with _LOCK:
        _require_writable()
        state = json.loads(json.dumps(_load()))
        kept: List[Dict[str, Any]] = []
        for existing in state.get("grants", []):
            same = (_norm(existing.get("owner_id")) == owner
                    and _norm(existing.get("viewer_id")) == viewer
                    and existing.get("field") == field)
            if same and _grant_is_live(existing):
                existing = dict(existing)
                existing["revoked_at"] = _iso()  # superseded by the new grant
                superseded.append(str(existing.get("id") or ""))
                kept.append(existing)
                continue
            kept.append(existing)
        kept.append(record)
        if len(kept) > MAX_GRANTS:
            kept = kept[-MAX_GRANTS:]
        state["grants"] = kept
        _save(state)
    if not _log_event("grant", owner, viewer, field, surface="grant"):
        # Undo only the rows this call touched, re-loaded under the lock, so a grant
        # another member committed in the gap keeps its place.
        with _LOCK:
            fresh = json.loads(json.dumps(_load()))
            fresh["grants"] = [g for g in fresh.get("grants", []) if str(g.get("id") or "") != record["id"]]
            for row in fresh["grants"]:
                if str(row.get("id") or "") in superseded and row.get("revoked_at"):
                    row["revoked_at"] = ""
            _save(fresh)
        raise AuditWriteFailed("The grant could not be recorded; nothing was granted")
    return dict(record)


def revoke(owner_id: str, viewer_id: str, field: str) -> Dict[str, Any]:
    """Take one viewer's access back.

    Cutting access off is the one mutation that must prefer "applied, with a recorded
    audit gap" over "refused". A member who cannot revoke has no remedy, while a
    missing row is a gap an operator can see in ``audit_health`` and in the gap file.
    Grants and setting changes keep the opposite rule: no row, no change.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not viewer or field not in FIELDS:
        return {"revoked": False, "audited": True}
    with _LOCK:
        _require_writable()
        state = json.loads(json.dumps(_load()))
        changed = False
        for record in state.get("grants", []):
            if (_norm(record.get("owner_id")) == owner
                    and _norm(record.get("viewer_id")) == viewer
                    and record.get("field") == field
                    and _grant_is_live(record)):
                record["revoked_at"] = _iso()
                changed = True
        if not changed:
            return {"revoked": False, "audited": True}
        _save(state)
    audited = _log_event("revoke", owner, viewer, field, surface="revoke", critical=True)
    return {"revoked": True, "audited": bool(audited)}


def merge_recovered_store(repaired_path: str) -> Dict[str, Any]:
    """Fold a repaired store back in during recovery, keeping every choice made since.

    Step 5 of the recovery procedure used to say "replace the live file with the
    repaired copy", which throws away any setting a member saved during the quarantine
    and publishes exactly the fields they had just restricted. This function is the
    mechanical version: live settings win for any member who has an entry there, the
    repaired copy fills in the members who have none, the two grant lists are unioned
    by (owner, viewer, field), and the fail-closed marker is cleared only because this
    is the function that ends the quarantine.

    Returns a summary for the operator: what was kept, what was brought in, what the
    store now holds.
    """
    source = os.path.abspath(str(repaired_path or ""))
    try:
        with open(source, "r", encoding="utf-8") as handle:
            repaired = json.load(handle)
    except (FileNotFoundError, ValueError, OSError) as error:
        raise ValueError("repaired store cannot be read: %s" % error)
    if not isinstance(repaired, dict):
        raise ValueError("repaired store is not a JSON object")
    with _LOCK:
        live = json.loads(json.dumps(_load()))
        live_settings = live.get("settings") if isinstance(live.get("settings"), dict) else {}
        repaired_settings = repaired.get("settings") if isinstance(repaired.get("settings"), dict) else {}
        kept, added = [], []
        merged_settings: Dict[str, Any] = {}
        for owner, fields in repaired_settings.items():
            if not isinstance(fields, dict):
                continue
            if owner in live_settings:
                kept.append(_norm(owner))
                continue
            merged_settings[owner] = fields
            added.append(_norm(owner))
        merged_settings.update(live_settings)   # a live choice always wins

        rows: List[Dict[str, Any]] = []
        seen: Dict[Any, Dict[str, Any]] = {}
        for record in list(live.get("grants") or []) + list(repaired.get("grants") or []):
            if not isinstance(record, dict):
                continue
            key = (_norm(record.get("owner_id")), _norm(record.get("viewer_id")), record.get("field"))
            if key in seen:
                continue            # live rows are read first, so they win
            seen[key] = record
            rows.append(record)

        state = _default_state()
        state["settings"] = merged_settings
        state["grants"] = rows[-MAX_GRANTS:]
        state["fail_closed"] = False
        state["recovered_at"] = _iso()
        state["recovered_from"] = os.path.basename(source)
        _save(state)
    _log_event("recovered", "", "", "", surface="recovery")
    return {"settings_kept_from_live": kept, "settings_restored_from_copy": added,
            "grants": len(state["grants"]), "fail_closed": False,
            "recovered_from": os.path.basename(source)}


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


def birth_public_visible(owner_id: str, viewer_id: str, surface: str = "") -> bool:
    """May this viewer see the star/rasi/gothram that a card, preview or caption renders?

    Under the default public mode: yes, as today. Under per-viewer: only with a live
    grant, and never for a caller with no identity (a broadcast, a crawler, a worker).
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner:
        return False
    if viewer and viewer == owner:
        return True
    if setting(owner, FIELD_BIRTH) != MODE_PER_VIEWER:
        return True
    if not viewer:
        return False
    if active_grant(owner, viewer, FIELD_BIRTH) is not None:
        if surface:
            _log_view("view_allowed", owner, viewer, FIELD_ASTRO, surface)
        return True
    if surface:
        _log_view("view_denied", owner, viewer, FIELD_ASTRO, surface)
    return False


def card_visible_to(owner_id: str, viewer_id: str, surface: str = "og_profile") -> bool:
    """May this viewer fetch the rendered member card?

    Stricter than the profile payload on purpose, and the difference is the whole
    reason this function sits beside birth_public_visible. A payload is read inside a
    session and logged; a card is a PNG, and it leaves the app the moment it is served -
    saved, forwarded, screenshotted. A member's public mode is a decision about their
    profile page, not about a picture of their name, community, education and star. So
    the card goes to the owner and to a viewer the member named in a live grant, and to
    nobody else: an anonymous caller, another member without a grant and a viewer of a
    public-mode member all get the same 404 an unknown id gets.

    The grant decision and its log row are birth_public_visible's, deliberately: one
    decision, one label, so a later change to what a read is called cannot rename the
    payload's row and miss the card's. Public mode returns False here before that call,
    because nothing is disclosed and the log records disclosures, not refusals.

    Widening this to public-mode viewers is a product decision, not a code tweak: it
    would put a forwardable image of the member's record in every signed-in member's
    hands. Nothing calls the card path today (checked: no app or web caller), so the
    narrower rule costs nothing yet.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not viewer:
        return False
    if viewer == owner:
        return True
    if setting(owner, FIELD_BIRTH) != MODE_PER_VIEWER:
        return False
    return birth_public_visible(owner, viewer, surface=surface)


def _blocked_pair(owner: str, viewer: str) -> bool:
    """Whether either side has blocked the other. Read-only, and fails closed.

    Imported lazily: the block list is the app's state, and this module must not depend
    on the app at import time. An unreadable block list denies rather than allows - the
    same choice the photo route makes, because a block list we cannot read is not a
    block list that says nobody is blocked.
    """
    if not owner or not viewer:
        return False
    try:
        import main as MAIN
        import safety
        return bool(safety.is_blocked(viewer, owner, MAIN.DB_BLOCKS))
    except Exception:
        return True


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
    if not owner:
        return payload
    if viewer and viewer == owner:
        return payload
    # A block is a denial everywhere, and it is decided before the grant: a member who
    # blocked someone has withdrawn more than the access she once granted, so a live
    # grant must not outvote the block. This runs whatever her mode is, because a block
    # is not a privacy preference - it is a refusal to be seen or contacted by one person.
    # The row says which of the two it was, so her log can tell "I did not grant them"
    # from "I blocked them", which are different facts about the same refusal.
    if viewer and _blocked_pair(owner, viewer):
        stripped = dict(payload)
        for key in PUBLIC_BIRTH_KEYS:
            stripped.pop(key, None)
        _log_view("view_denied", owner, viewer, FIELD_ASTRO, surface, reason="blocked")
        return stripped
    if setting(owner, FIELD_BIRTH) != MODE_PER_VIEWER:
        return payload
    if viewer and active_grant(owner, viewer, FIELD_BIRTH) is not None:
        _log_view("view_allowed", owner, viewer, FIELD_ASTRO, surface, reason="grant")
        return payload
    stripped = dict(payload)
    for key in PUBLIC_BIRTH_KEYS:
        stripped.pop(key, None)
    if viewer:
        _log_view("view_denied", owner, viewer, FIELD_ASTRO, surface, reason="no_grant")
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
        _log_view("view_denied", owner, viewer, FIELD_BIRTH, surface)
        return None
    _log_view("view_allowed", owner, viewer, FIELD_BIRTH, surface)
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


def photo_urls_for_viewer(owner_id: str, viewer_id: str, urls: Iterable[str]) -> List[str]:
    """The photo URLs this viewer may be shown, without recording a read.

    The photo route decides whether the bytes are served; this decides whether a
    payload may advertise them, and the two have to agree. A member who set photo
    sharing to per-viewer used to have their file name handed to every member who
    opened their profile while the route refused those same viewers: a broken image in
    front of someone the member did not grant, and the path sitting in that person's
    network tab. A URL in a payload is not a read, so nothing is logged here; the row
    belongs to the request that actually asks for the bytes.

    A member who keeps the default public mode is unaffected, and so is the owner.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    values = [str(value) for value in (urls or []) if value]
    if not values:
        return []
    if viewer and viewer != owner and _blocked_pair(owner, viewer):
        # The route refuses a blocked viewer, so the payload must not advertise the path
        # either: a URL in the payload that the route answers 404 for is a broken image in
        # front of someone the member has blocked.
        return []
    if setting(owner, FIELD_PHOTO) != MODE_PER_VIEWER:
        return values
    if viewer and (viewer == owner or active_grant(owner, viewer, FIELD_PHOTO) is not None):
        return values
    return []


def _media_view_allowed(owner_ids: Iterable[str], viewer_id: str, field: str,
                        surface: str) -> bool:
    """The one media decision, applied to whichever field is being served.

    Only owners who set their photo mode to per_viewer are restricted here; every other
    member keeps today's behaviour, so this can only remove access, never add it. The
    setting consulted is always FIELD_PHOTO, for the photo and for the voice note alike:
    a member makes one decision about her media, and a second knob is a knob some members
    never touch, whose default is the widest one on the site.

    An empty owner list is denied. With no owner there is no setting that could allow the
    file, so "nobody owns this" has to read as "nobody may be shown it"; the denial is
    counted because it means a media file has lost its owner.
    """
    owners = [_norm(o) for o in owner_ids if _norm(o)]
    if not owners:
        _NO_OWNER_DENIALS["count"] += 1
        return False
    viewer = _norm(viewer_id)
    if viewer and viewer in owners:
        return True
    # A block is a denial here too, and before the setting is consulted: a member who
    # blocked this viewer has withdrawn more than the access she may once have granted,
    # and a block is not a privacy preference that a public mode can override.
    if viewer:
        blocked_owners = [owner for owner in owners if _blocked_pair(owner, viewer)]
        if blocked_owners:
            for owner in blocked_owners:
                _log_view("view_denied", owner, viewer, field, surface, reason="blocked")
            return False
    restricted = _restricted_photo_owners(owners)
    if not restricted:
        return True
    if not viewer:
        return False
    if not photo_access_granted(owners, viewer):
        for owner in restricted:
            _log_view("view_denied", owner, viewer, field, surface)
        return False
    for owner in restricted:
        _log_view("view_allowed", owner, viewer, field, surface)
    return True


def photo_view_allowed(owner_ids: Iterable[str], viewer_id: str,
                       surface: str = "photo") -> bool:
    """Extra per-viewer gate for photos, on top of the existing photo rules."""
    return _media_view_allowed(owner_ids, viewer_id, FIELD_PHOTO, surface)


def voice_view_allowed(owner_ids: Iterable[str], viewer_id: str,
                       surface: str = "voice") -> bool:
    """Whether this viewer may hear a member's voice note.

    One decision per member, not one per file type: a member who keeps her photo to
    chosen viewers keeps her voice note to the same viewers, and the row this writes
    names the voice field so "who heard my voice note" has an answer.

    The voice opt-in (voice_private) still decides whether the note is offered at all.
    This decides who may hear it once it is.
    """
    return _media_view_allowed(owner_ids, viewer_id, FIELD_VOICE, surface)


def card_view_allowed(owner_id: str, viewer_id: str, surface: str = "card") -> bool:
    """The biodata card and the profile preview image render birth facts and a photo.

    They are refused unless both would be shown to this viewer on the profile itself.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner:
        return False
    if viewer and viewer == owner:
        return True
    if not birth_public_visible(owner, viewer, surface=surface):
        return False
    return photo_view_allowed([owner], viewer, surface=surface)


def record_read(owner_id: str, viewer_id: str, fields: Iterable[str],
                surface: str = "profile") -> List[str]:
    """Write one row per field this read actually disclosed, on the server.

    The read path calls this after it has built the payload, so the record exists whether
    or not the client posts anything: a record that depends on the client is a courtesy,
    not a record. One row per read, not a debounce carrying a count and a last-seen time,
    because the question a member asks is "when did they look" and a count cannot answer
    it; the log is append-only by design and rotates rather than deduplicating.

    Only fields that were actually disclosed are passed in, so a refused read, an empty
    payload and a member reading their own record write nothing. Returns the field names
    recorded, so a caller can prove what it wrote without reading the file back.
    """
    owner, viewer = _norm(owner_id), _norm(viewer_id)
    if not owner or not viewer or viewer == owner:
        return []
    recorded: List[str] = []
    for field in fields:
        name = str(field or "").strip().lower()
        if name not in LOG_FIELDS:
            continue
        _log_view("view_allowed", owner, viewer, name, surface)
        recorded.append(name)
    return recorded


def valid_member_id(value: Any) -> bool:
    return bool(_ID_RE.match(str(value or "").strip()))

"""Self-service account erasure (India DPDP Act) — the destructive action.

Two member-facing actions, never confused:

* HIDE PROFILE closes the listing and keeps the record. It says so in served
  words, which is why it can stay.
* DELETE MY ACCOUNT erases the person: name, phone, email, password hash, the
  profile row's personal fields, every photograph and its pointers, the
  registration draft, verification documents, and the note text on interest rows
  in both directions.

What DELETE keeps, and the member is told before they confirm:

* an opaque account id that carries no personal data,
* the interest rows themselves, so the counterparty's record and the credit
  audit stay true — note blanked, the member shown as "Removed member",
* payment rows with the name and phone that statutory retention requires, held
  in the financial store rather than the profile store,
* one audit row recording that an account existed and was erased, and when.

The pseudonymisation is the rule, not an option: the profile row loses the
person, the financial row keeps what tax requires, and the two are joined only
by an id that identifies nobody.

A delete starts a stated grace window (14 days, stated to the member with the
exact date after which the erasure runs on its own). The account is
closed and hidden, the data is still there, one action restores it, and the
member is told the exact date after which the erasure runs on its own. Nothing
here is reversible after `erase_member` has run.
"""
from __future__ import annotations

import glob
import json
import os
import secrets
import threading
from datetime import datetime, timedelta

# The profile row keeps only what carries no person. Everything not listed here
# is removed by `blank_profile`, so a field added later is erased by default
# instead of silently surviving.
KEEP_FIELDS = {
    # Identity of the record, not of the person.
    "tsap_id",
    # Account lifecycle facts the audit needs.
    "created_at", "deleted_at", "deletion_reason",
    # Which action closed the account: "hide" or "delete". A lifecycle fact, not a person,
    # and the erasure must not be the step that loses the distinction between the two.
    "closed_action",
    "status", "account_status", "is_active", "is_approved", "approved",
    "erasure_state", "erasure_requested_at", "erasure_due_at", "erased_at",
    "erasure_version",
    # Basenames of media files that need unlinking or a retry after personal fields were erased.
    # The hourly cleanup pass retries these without retaining the member's photo pointers.
    "erasure_media_cleanup",
    # Money that must survive the person: the credit balance is not paid out and
    # not zeroed, and a wallet balance or pending payout is an obligation to a
    # person who can no longer be named. The financial rows carry the rest.
    "credits", "wallet", "pending_payout", "has_paid", "credit_history",
    "plan", "plan_expiry", "referral_stats", "referred_by",
    # referral_code is deliberately absent: it is the first three letters of the
    # member's name plus a sequence ("CHA0001"), so keeping it would keep three
    # letters of the person on a row that is supposed to identify nobody.
}

# Rendering name for an erased member. It is a label, not data.
REMOVED_MEMBER = "Removed member"

STATE_PENDING = "pending"
STATE_ERASED = "erased"


def grace_days() -> int:
    try:
        days = int(os.getenv("MANA_VIVAHA_ERASURE_GRACE_DAYS", "14"))
    except (TypeError, ValueError):
        days = 30
    return max(0, days)


def deadline_from(now: datetime | None = None) -> str:
    """The exact moment the erasure runs on its own, in UTC ISO form."""
    base = now or datetime.utcnow()
    return (base + timedelta(days=grace_days())).replace(microsecond=0).isoformat()


def audit_log_path() -> str:
    """Where the erasure audit line is appended.

    The fallback used to be next to this module, which is inside the release tree: the
    first member who completed an erasure wrote their line into the directory the next
    flip replaces, so the record of the erasure was deleted by the deploy that followed
    it. The audit line now lives beside the ledger, and main.py names it in the
    production storage list so a boot that resolves it inside the code directory is
    refused rather than silently writing there.

    That directory is carried by the hourly archive, which stages every file under
    ``<state root>/erasure`` except a ``*.tmp``, so this log travels with the backup
    (see erasure_ledger on why it is carried and never written back). It is also
    appended to with one write per line, so an archive taken mid-append can hold a
    final line that does not parse; a reader must drop that line rather than treat
    it as a record.
    """
    explicit = os.getenv("MANA_VIVAHA_ERASURE_LOG_FILE", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    # Imported here, not at module scope: erasure_ledger is the module that owns the
    # state-root resolution, and a top-level import would make the two modules' load
    # order matter for no gain.
    import erasure_ledger
    return os.path.join(erasure_ledger.ledger_dir(), "audit.jsonl")


def escalations_path() -> str:
    """Where an erasure that has been outstanding too long is recorded.

    Beside the audit log, which is beside the ledger, so it is carried by the backup with
    them and never written back by a restore. The escalation is a fact about an erasure
    that did not finish, and that is the state a rebuild most needs to know about: a
    restore must not be able to erase the record of it, and a dead box must not take it
    away. Both requirements, for the reason set out in erasure_ledger.

    It holds no name, phone or email - an opaque ticket id, when the sweep ran, and how
    many erasures were outstanding - so it travels as written and needs no stripping.
    """
    return os.path.join(os.path.dirname(audit_log_path()) or ".", "escalations.jsonl")


def write_escalation(record: dict) -> None:
    """Append one escalation line. Never raises into the sweep that found it."""
    try:
        path = escalations_path()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        line = json.dumps(record, ensure_ascii=True, default=str)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    except Exception as exc:  # pragma: no cover - an alert must not break the retry
        print("[ERASURE] escalation write failed:", str(exc)[:120])


def write_audit(record: dict) -> None:
    """Append one line to the erasure audit log. Never raises into a request."""
    try:
        path = audit_log_path()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        line = json.dumps(record, ensure_ascii=True, default=str)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    except Exception as exc:  # pragma: no cover - audit must not break erasure
        print("[ERASURE] audit write failed:", str(exc)[:120])


def last_audit(tsap_id: str) -> Optional[dict]:
    """The newest erasure audit line for one account, or None.

    The audit log is the only place the per-store outcome of an erase survives: the row keeps
    the NAMES of the steps that are outstanding, and this keeps what each step RETURNED at the
    moment it ran - counts for the steps that worked, {"error": ...} for the ones that did not.
    A staff surface reading this is reading a log, not the stores: it says what the erase saw,
    not what is there now. Nothing re-reads a store after an erasure, which is why the surface
    cannot answer "is this person still readable from that store".

    A forward scan, last match wins: the log is small and append-only, and the newest line for
    an id is the erase that counts. A line that cannot be parsed is skipped rather than raising.
    """
    tid = str(tsap_id or "").strip().upper()
    if not tid:
        return None
    path = audit_log_path()
    if not os.path.exists(path):
        return None
    found = None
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
                if isinstance(row, dict) and str(row.get("tsap_id") or "").strip().upper() == tid:
                    found = row
    except OSError:
        return None
    return found


def begin(user: dict, now: datetime | None = None) -> dict:
    """Mark a closed account for erasure. The data is retained until the deadline.

    The grace window is a member's way back, and it works by signing in: the sweep
    below runs on the clock, not on the member's intent, so a member who cannot sign
    in cannot stop it. That is why the privacy copy names the support route in the
    same sentence as the window - a member with no session has no other way to
    cancel, and the copy must not imply they do. Support cancelling a pending
    erasure is a staff action on a member's word; it is not a second door in the
    product, and nothing here should be read as offering one.
    """
    at = (now or datetime.utcnow()).replace(microsecond=0).isoformat()
    due = deadline_from(now)
    user["status"] = "deleted"
    user["account_status"] = "erasure_pending"
    user["is_active"] = False
    user["is_approved"] = False
    user["approved"] = False
    user["account_closed"] = True
    user["erasure_state"] = STATE_PENDING
    user["erasure_requested_at"] = at
    user["erasure_due_at"] = due
    user.pop("erased_at", None)
    return {"requested_at": at, "due_at": due, "grace_days": grace_days()}


def cancel(user: dict) -> bool:
    """Undo a pending erasure inside the grace window. True when something changed."""
    if str(user.get("erasure_state") or "") != STATE_PENDING:
        return False
    for key in ("erasure_state", "erasure_requested_at", "erasure_due_at",
                "account_status", "account_closed"):
        user.pop(key, None)
    return True


def is_erased(user: dict | None) -> bool:
    return str((user or {}).get("erasure_state") or "") == STATE_ERASED


def is_pending(user: dict | None) -> bool:
    return str((user or {}).get("erasure_state") or "") == STATE_PENDING


def due_ids(users: list, now: datetime | None = None) -> list:
    """Accounts whose stated erasure date has arrived."""
    moment = (now or datetime.utcnow()).replace(microsecond=0).isoformat()
    out = []
    for u in users or []:
        if not isinstance(u, dict) or not is_pending(u):
            continue
        due = str(u.get("erasure_due_at") or "").strip()
        if due and due <= moment:
            out.append(str(u.get("tsap_id") or "").strip().upper())
    return [tid for tid in out if tid]


def blank_profile(user: dict, now: datetime | None = None) -> dict:
    """Replace the profile row with a record that carries no person.

    Returns the list of removed field names and the personal values captured
    before they were removed, so the caller can hunt the same values in the
    other stores (photos on disk, OTP keys, the identity mirror).
    """
    at = (now or datetime.utcnow()).replace(microsecond=0).isoformat()
    captured = {
        "tsap_id": str(user.get("tsap_id") or "").strip().upper(),
        "phone": str(user.get("phone") or ""),
        "email": str(user.get("email") or ""),
        "full_name": str(user.get("full_name") or ""),
        "password_hash": str(user.get("password_hash") or ""),
        "photo_names": photo_names(user),
    }
    removed = sorted(k for k in list(user.keys()) if k not in KEEP_FIELDS)
    for key in removed:
        user.pop(key, None)
    user["status"] = "deleted"
    user["account_status"] = "erased"
    user["is_active"] = False
    user["is_approved"] = False
    user["approved"] = False
    user["erasure_state"] = STATE_ERASED
    user["erased_at"] = at
    user.pop("erasure_due_at", None)
    return {"removed_fields": removed, "captured": captured}


def photo_names(user: dict) -> list:
    """Every media file name this row points at, before the pointers are removed."""
    names = []
    single = [user.get("photo_url"), user.get("photo_path"), user.get("card_url"),
              user.get("voice_url"), user.get("selfie_url"), user.get("jathakam_url")]
    many = user.get("photo_urls") if isinstance(user.get("photo_urls"), list) else []
    for value in single + list(many):
        text = str(value or "").strip()
        if not text:
            continue
        name = os.path.basename(text.split("?")[0])
        if name and name not in names:
            names.append(name)
    return names


def media_files_for(tsap_id: str, media_dirs: dict) -> list:
    """Every media file on disk that belongs to this account.

    Upload names are prefixed with the profile id in every writer (registration
    photo, replacement photo, selfie, voice intro, jathakam document, profile
    card), so the prefix is the owner of the bytes. Both the prefix and the
    recorded pointers are used: a rename that dropped the prefix would still be
    caught by the pointer, and a pointer already cleared by an earlier patch is
    still caught by the prefix.
    """
    tid = str(tsap_id or "").strip().upper()
    if not tid:
        return []
    safe = "".join(ch for ch in tid if ch.isalnum() or ch in "-_")
    found = []
    for _label, directory in (media_dirs or {}).items():
        if not directory:
            continue
        try:
            for path in glob.glob(os.path.join(directory, safe + "*")):
                if os.path.isfile(path) and path not in found:
                    found.append(path)
        except Exception:
            continue
    return found


def _sanitized_id(tsap_id: str) -> str:
    return "".join(ch for ch in str(tsap_id or "").strip().upper() if ch.isalnum() or ch in "-_")


def erased_media_owner(filename: str, users: list, ledger_ids=()) -> str:
    """Which erased account owns this media basename, or "" when none does.

    An erased row keeps its id and nothing else, so the pointers that used to name the
    bytes are gone by the time a file is asked for. Two facts still name the owner: every
    writer prefixes an upload with the profile id (which is how ``media_files_for`` finds
    the files to unlink), and a failed unlink leaves the basename queued on the row. The
    ledger is the third, for an id whose row is no longer in the store at all.

    The longest matching id wins, so a live MV1234 is never refused because an erased MV123
    sits before it in the name. A name that matches nothing known is nobody's, which keeps
    editorial media public.
    """
    name = os.path.basename(str(filename or "").strip())
    if not name:
        return ""
    best_row, best_len = None, 0
    for user in users or []:
        if not isinstance(user, dict):
            continue
        tid = str(user.get("tsap_id") or "").strip().upper()
        safe = _sanitized_id(tid)
        if not safe:
            continue
        if is_erased(user):
            queued = user.get("erasure_media_cleanup")
            if isinstance(queued, list) and name in {os.path.basename(str(q)) for q in queued if str(q).strip()}:
                return tid
        if name.startswith(safe) and len(safe) > best_len:
            best_row, best_len = user, len(safe)
    if best_row is not None:
        return str(best_row.get("tsap_id") or "").strip().upper() if is_erased(best_row) else ""
    for tid in ledger_ids or ():
        safe = _sanitized_id(tid)
        if safe and name.startswith(safe):
            return str(tid).strip().upper()
    return ""


def blank_interests(interests: list, tsap_id: str) -> dict:
    """Blank the person out of interest rows in both directions; keep the rows.

    The rows themselves survive because the counterparty's record and the credit
    audit are true facts about them. What must not survive is this member's note
    text, the name snapshots, and the derived observations taken from their
    profile.
    """
    tid = str(tsap_id or "").strip().upper()
    touched = 0
    notes_blanked = 0
    for row in interests or []:
        if not isinstance(row, dict):
            continue
        parties = {str(row.get("from_id") or "").upper(), str(row.get("to_id") or "").upper()}
        if tid not in parties:
            continue
        touched += 1
        if str(row.get("note") or "").strip():
            notes_blanked += 1
        row["note"] = ""
        row["observations"] = []
        for key in ("note_at", "message_signals", "note_signals", "message_flags"):
            row.pop(key, None)
        if str(row.get("from_id") or "").upper() == tid:
            row["from_name"] = ""
            row["from_erased"] = True
        if str(row.get("to_id") or "").upper() == tid:
            row["to_name"] = ""
            row["to_erased"] = True
    return {"rows_kept": touched, "notes_blanked": notes_blanked}


def new_erasure_id() -> str:
    return "ERS-" + secrets.token_hex(6).upper()


def start_hourly(run_fn) -> threading.Timer:
    """Run the erasure sweep at startup and then once an hour.

    Hourly rather than daily because the member is told a date: a daily sweep can
    run a day late and make that stated date untrue.
    """
    def _loop():
        timer = threading.Timer(3600, _loop)
        timer.daemon = True
        timer.start()
        try:
            run_fn()
        except Exception as exc:  # pragma: no cover - background sweep
            print("[ERASURE] hourly run failed:", str(exc)[:120])

    first = threading.Timer(2.0, _loop)
    first.daemon = True
    first.start()
    return first


def blank_referrer_names(users: list, tsap_id: str, full_name: str = "") -> dict:
    """Take an erased member's name out of other members' referral records.

    When someone joins through a referral, the referrer's own record snapshots the
    joining member's name: `referral_stats.ledger[].from_name`, the ledger note
    ("<name> joined through your referral"), and the referrer's `credit_history`
    note. Those rows are the referrer's money record and they reconcile by id and
    amount without the name, so the name goes and the record stays correct.

    Only rows that belong to somebody else are touched; the erased member's own
    credit history is theirs and is handled with their row.
    """
    tid = str(tsap_id or "").strip().upper()
    name = str(full_name or "").strip()
    blanked = 0
    notes = 0
    if not tid:
        return {"names_blanked": 0, "notes_rewritten": 0}
    for other in users or []:
        if not isinstance(other, dict) or str(other.get("tsap_id") or "").upper() == tid:
            continue
        stats = other.get("referral_stats")
        if not isinstance(stats, dict):
            continue
        for entry in stats.get("ledger") or []:
            if not isinstance(entry, dict):
                continue
            actor = str(entry.get("from") or entry.get("by") or "").upper()
            if actor != tid:
                continue
            if entry.get("from_name"):
                entry["from_name"] = ""
                blanked += 1
            if name and name in str(entry.get("note") or ""):
                entry["note"] = str(entry["note"]).replace(name, REMOVED_MEMBER)
                notes += 1
        for entry in other.get("credit_history") or []:
            if not isinstance(entry, dict):
                continue
            if str(entry.get("by") or "").upper() != tid:
                continue
            if name and name in str(entry.get("note") or ""):
                entry["note"] = str(entry["note"]).replace(name, REMOVED_MEMBER)
                notes += 1
    return {"names_blanked": blanked, "notes_rewritten": notes}

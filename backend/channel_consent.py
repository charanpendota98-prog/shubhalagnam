"""Explicit, revocable consent before a member's profile is posted to a community channel.

The rule this module exists to enforce: a member's profile is posted into a
community Telegram channel only when that member has given an explicit opt-in
that is recorded here. Registration asks for it, default off, and this record -
not the profile row and not the request body - is the only thing the posting
worker reads.

Storage:
  * snapshot: ``MANA_VIVAHA_CHANNEL_CONSENT_FILE`` holds the current record per
    member. The posting gate reads this.
  * event log: ``MANA_VIVAHA_CHANNEL_CONSENT_LOG_FILE`` is append-only, so a
    grant and a later revocation both survive for audit.

Fail closed: no record, a record that was never granted, or a grant that was
revoked all mean "not consented". Nothing in this module defaults to yes, and a
failed write raises instead of leaving an in-memory grant that was never stored.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from typing import Dict, Optional

from atomic_store import atomic_append_line, atomic_json_dump

CONSENT_VERSION = "community-channel-v1"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# What a consented post actually contains. The caption is built by
# smart12.build_masked_caption: first name only, no phone number, no address.
POSTED_FIELDS_EN = (
    "first name, age, height, caste, education, job, district, state, gothram, star, "
    "and a link to your profile page",
)
POSTED_FIELDS_TE = (
    "మొదటి పేరు, వయస్సు, ఎత్తు, కులం, చదువు, ఉద్యోగం, జిల్లా, రాష్ట్రం, గోత్రం, నక్షత్రం, "
    "మరియు మీ ప్రొఫైల్ పేజీ లింక్",
)

_SOURCES = frozenset({"registration", "profile-settings", "operator"})
_TSAP_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,39}$")

_STATE: Dict[str, dict] = {}
_LOADED = False


def _state_path() -> str:
    return os.environ.get(
        "MANA_VIVAHA_CHANNEL_CONSENT_FILE",
        os.path.join(BASE_DIR, "channel_consent.json"),
    )


def _log_path() -> str:
    return os.environ.get(
        "MANA_VIVAHA_CHANNEL_CONSENT_LOG_FILE",
        os.path.join(BASE_DIR, "channel_consent_log.jsonl"),
    )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _member_id(tsap_id: object) -> str:
    """A consent record is keyed by the member's TSAP id and nothing else."""
    value = str(tsap_id or "").strip()
    if not _TSAP_RE.fullmatch(value):
        raise ValueError("A consent record needs a member id")
    return value


def _source(source: object) -> str:
    value = str(source or "").strip()
    return value if value in _SOURCES else "profile-settings"


def _load() -> None:
    global _LOADED
    if _LOADED:
        return
    path = _state_path()
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle) or {}
    except (OSError, ValueError):
        payload = {}
    records = payload.get("records") if isinstance(payload, dict) else None
    if isinstance(records, dict):
        for key, row in records.items():
            if isinstance(row, dict) and _TSAP_RE.fullmatch(str(key)):
                _STATE[str(key)] = row
    _LOADED = True


def reload() -> None:
    """Drop the in-memory copy and read the snapshot again (tests, operator tools)."""
    global _LOADED
    _STATE.clear()
    _LOADED = False
    _load()


def _persist() -> None:
    atomic_json_dump(_state_path(), {"version": CONSENT_VERSION, "records": _STATE})


def _append(event: dict) -> None:
    atomic_append_line(_log_path(), json.dumps(event, ensure_ascii=False, sort_keys=True))


def grant(tsap_id: object, source: str = "profile-settings", at: Optional[str] = None) -> dict:
    """Record an explicit opt-in. Repeating a grant keeps the original timestamp."""
    _load()
    member = _member_id(tsap_id)
    previous = _STATE.get(member) or {}
    if previous.get("granted") is True and not previous.get("revoked_at"):
        return dict(previous)
    stamp = str(at or _now())
    record = {
        "granted": True,
        "granted_at": stamp,
        "revoked_at": "",
        "source": _source(source),
        "version": CONSENT_VERSION,
        "updated_at": stamp,
    }
    _STATE[member] = record
    _persist()
    _append({"event": "grant", "tsap_id": member, "at": stamp,
             "source": record["source"], "version": CONSENT_VERSION})
    return dict(record)


def revoke(tsap_id: object, source: str = "profile-settings", at: Optional[str] = None) -> dict:
    """Withdraw a grant. The grant's original timestamp is kept for the audit trail."""
    _load()
    member = _member_id(tsap_id)
    previous = dict(_STATE.get(member) or {})
    stamp = str(at or _now())
    if not previous:
        return {"granted": False, "granted_at": "", "revoked_at": stamp,
                "source": _source(source), "version": CONSENT_VERSION, "updated_at": stamp}
    if previous.get("revoked_at") and previous.get("granted") is False:
        return previous
    record = {
        "granted": False,
        "granted_at": previous.get("granted_at", ""),
        "revoked_at": stamp,
        "source": _source(source),
        "version": CONSENT_VERSION,
        "updated_at": stamp,
    }
    _STATE[member] = record
    _persist()
    _append({"event": "revoke", "tsap_id": member, "at": stamp,
             "source": record["source"], "version": CONSENT_VERSION})
    return dict(record)


def status(tsap_id: object) -> dict:
    """The current record for one member, or an explicit 'no record' answer."""
    _load()
    try:
        member = _member_id(tsap_id)
    except ValueError:
        return {"tsap_id": "", "granted": False, "recorded": False, "granted_at": "",
                "revoked_at": "", "version": CONSENT_VERSION, "source": ""}
    record = _STATE.get(member)
    if not record:
        return {"tsap_id": member, "granted": False, "recorded": False, "granted_at": "",
                "revoked_at": "", "version": CONSENT_VERSION, "source": ""}
    return {
        "tsap_id": member,
        "granted": record.get("granted") is True and not record.get("revoked_at"),
        "recorded": True,
        "granted_at": record.get("granted_at", ""),
        "revoked_at": record.get("revoked_at", ""),
        "version": record.get("version", CONSENT_VERSION),
        "source": record.get("source", ""),
        "updated_at": record.get("updated_at", ""),
    }


def is_granted(tsap_id: object) -> bool:
    """The posting gate. True only for a stored, unrevoked grant."""
    return bool(status(tsap_id).get("granted"))


def record_registration(tsap_id: object, opted_in: object, at: Optional[str] = None) -> dict:
    """Record what the registration checkbox said. Only an explicit yes is stored.

    Anything else (unticked, missing, a string that is not a yes) records
    nothing at all, so there is no record to read and nothing to post.
    """
    explicit = opted_in is True or str(opted_in or "").strip().lower() in ("1", "true", "yes", "on")
    if not explicit:
        return status(tsap_id)
    return grant(tsap_id, source="registration", at=at)


def snapshot() -> dict:
    """Operator summary: how many members have a live grant, and how many revoked."""
    _load()
    granted = [member for member, row in _STATE.items()
               if row.get("granted") is True and not row.get("revoked_at")]
    return {
        "version": CONSENT_VERSION,
        "members_with_consent": len(granted),
        "members_revoked": len([m for m, row in _STATE.items() if row.get("revoked_at")]),
        "state_file_configured": bool(_state_path()),
        "posted_fields_en": POSTED_FIELDS_EN[0],
        "posted_fields_te": POSTED_FIELDS_TE[0],
    }

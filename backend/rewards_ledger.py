"""Rewards R2: append-only reward ledger core (shadow mode).

Records what members would earn. It moves no money, is not wired into any
route yet, and has no edit or delete: mistakes are fixed by a new line.
Amounts are whole rupees. Buckets: locked (welcome, not yet verified),
pending (referrer reward inside the hold), available, cancelled (taken back).
"""
from __future__ import annotations

import os
import random
import threading
from datetime import datetime, timezone
from typing import Dict, List, Optional

import json

LEDGER_FILE = os.environ.get(
    "MANA_VIVAHA_REWARDS_LEDGER_FILE",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "rewards_ledger.json"),
)

WELCOME_AMOUNT = 50
FIRST_REFERRAL_AMOUNT = 50
HARD_CAP = 70
HOLD_DAYS = 7
MIN_WITHDRAW = 150
MONTHLY_BUDGET = 50000

# (min qualified referrals, name, low, high); cut-offs 5/15/35/75
LEVELS = (
    (0, "Bronze", 50, 54),
    (5, "Silver", 52, 58),
    (15, "Gold", 55, 62),
    (35, "Platinum", 58, 66),
    (75, "Elite", 60, 70),
)

BUCKETS = ("external", "locked", "pending", "available", "cancelled")
KINDS = {
    "welcome_credit": ("external", "locked"),
    "welcome_unlock": ("locked", "available"),
    "welcome_cancel": ("locked", "cancelled"),
    "referral_pending": ("external", "pending"),
    "referral_release": ("pending", "available"),
    "referral_cancel": ("pending", "cancelled"),
}

_LOCK = threading.RLock()
_ENTRIES: List[Dict] = []
_KEYS: Dict[str, Dict] = {}
_BY_MEMBER: Dict[str, List[Dict]] = {}
_STATE = {"legacy_file": False}


class LedgerError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_at(value) -> str:
    """Timestamp must be a timezone-aware ISO string or datetime; stored as UTC."""
    try:
        d = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        raise LedgerError("bad_timestamp")
    if d.tzinfo is None:
        raise LedgerError("timestamp_needs_timezone")
    return d.astimezone(timezone.utc).isoformat(timespec="seconds")


def level_for(qualified_count: int) -> Dict:
    n = max(0, int(qualified_count))
    pick = LEVELS[0]
    for lv in LEVELS:
        if n >= lv[0]:
            pick = lv
    return {"name": pick[1], "min": pick[0], "low": pick[2], "high": min(pick[3], HARD_CAP)}


def pick_reward(qualified_count: int, rng: Optional[random.Random] = None) -> int:
    """Server-side reward: flat 50 on the first ever success, else a band value."""
    if int(qualified_count) <= 0:
        return FIRST_REFERRAL_AMOUNT
    lv = level_for(qualified_count)
    r = rng or random.SystemRandom()
    return min(HARD_CAP, r.randint(lv["low"], lv["high"]))


def reset_for_tests() -> None:
    with _LOCK:
        _ENTRIES.clear()
        _KEYS.clear()
        _BY_MEMBER.clear()
        _STATE["legacy_file"] = False


def _index(entry: Dict) -> None:
    _ENTRIES.append(entry)
    _KEYS[entry["key"]] = entry
    _BY_MEMBER.setdefault(entry["member"], []).append(entry)


def _unindex(entry: Dict) -> None:
    _ENTRIES.pop()
    _KEYS.pop(entry["key"], None)
    lines = _BY_MEMBER.get(entry["member"])
    if lines:
        lines.pop()
        if not lines:
            _BY_MEMBER.pop(entry["member"], None)


def load() -> int:
    """Read the ledger. Accepts the old single-JSON file and the append-only
    JSON-lines file. A torn last line (crash mid-append) is ignored."""
    with _LOCK:
        _ENTRIES.clear()
        _KEYS.clear()
        _BY_MEMBER.clear()
        _STATE["legacy_file"] = False
        try:
            with open(LEDGER_FILE, "r", encoding="utf-8") as fh:
                text = fh.read()
        except FileNotFoundError:
            return 0
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            _STATE["legacy_file"] = True
            for e in data["entries"]:
                _index(e)
            return len(_ENTRIES)
        lines = text.split("\n")
        for n, line in enumerate(lines):
            if not line.strip():
                continue
            try:
                e = json.loads(line)
            except ValueError:
                if n >= len(lines) - 2:   # torn tail only
                    break
                raise LedgerError("corrupt_ledger_line_%d" % (n + 1))
            if isinstance(e, dict) and "key" in e and "member" in e:
                _index(e)
        return len(_ENTRIES)


def _rewrite_all() -> None:
    """One-time migration of an old single-JSON file to JSON lines (atomic)."""
    tmp = LEDGER_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        for e in _ENTRIES:
            fh.write(json.dumps(e, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, LEDGER_FILE)
    _STATE["legacy_file"] = False


def _save(entry: Dict) -> None:
    """Append one line. Cost does not grow with ledger size. On failure the file
    is cut back to its previous length so no partial line stays behind."""
    if _STATE["legacy_file"]:
        _rewrite_all()          # entry is already in _ENTRIES
        return
    try:
        before = os.path.getsize(LEDGER_FILE)
    except FileNotFoundError:
        before = 0
    try:
        with open(LEDGER_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    except Exception:
        try:
            with open(LEDGER_FILE, "r+b") as fh:
                fh.truncate(before)
        except Exception:
            pass
        raise


def post(member: str, kind: str, amount: int, key: str, reason: str, source: str,
         persist: bool = True, at: Optional[str] = None) -> Dict:
    """Append one line. Same key twice returns the first line, never a second.

    A repeat must carry the same member, kind, amount, reason and source; any
    difference raises key_reused_with_different_values instead of silently
    returning the old line. HOLD_DAYS and MONTHLY_BUDGET are not enforced
    here: the R3 engine (rewards_engine) applies them before posting.
    """
    if kind not in KINDS:
        raise LedgerError("unknown_kind")
    if not member or not key or not reason or not source:
        raise LedgerError("member_key_reason_source_required")
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise LedgerError("amount_must_be_positive_whole_rupees")
    if kind in ("referral_pending",) and amount > HARD_CAP:
        raise LedgerError("above_hard_cap")
    if kind == "welcome_credit" and amount != WELCOME_AMOUNT:
        raise LedgerError("welcome_amount_fixed")
    if at is not None:
        at = normalize_at(at)
    src, dst = KINDS[kind]
    with _LOCK:
        done = _KEYS.get(key)
        if done is not None:
            # "at" is deliberately not compared: replays carry a new clock reading.
            # Legacy lines may lack reason or source; a missing field is not a conflict.
            if (done.get("member") != member or done.get("kind") != kind
                    or done.get("amount") != amount
                    or ("reason" in done and done["reason"] != reason)
                    or ("source" in done and done["source"] != source)):
                raise LedgerError("key_reused_with_different_values")
            return dict(done)
        if src != "external" and balances(member)[src] < amount:
            raise LedgerError("insufficient_in_" + src)
        entry = {"seq": len(_ENTRIES) + 1, "key": key, "member": member, "kind": kind,
                 "amount": amount, "from": src, "to": dst, "reason": reason,
                 "source": source, "at": at or _now()}
        _index(entry)
        if persist:
            try:
                _save(entry)
            except Exception:
                _unindex(entry)
                raise
        return dict(entry)


def balances(member: str) -> Dict[str, int]:
    out = {b: 0 for b in BUCKETS if b != "external"}
    with _LOCK:
        for e in _BY_MEMBER.get(member, ()):
            if e["from"] != "external":
                out[e["from"]] -= e["amount"]
            if e["to"] != "external":
                out[e["to"]] += e["amount"]
    return out


def month_issued(month: str) -> int:
    """Total reward rupees created (external -> bucket) in YYYY-MM."""
    with _LOCK:
        return sum(e["amount"] for e in _ENTRIES
                   if e["from"] == "external" and e["at"].startswith(month))


def statement(member: str) -> List[Dict]:
    with _LOCK:
        return [dict(e) for e in _BY_MEMBER.get(member, ())]


def can_withdraw(member: str) -> bool:
    """Display logic only. Payouts stay closed; see referral.payouts_enabled()."""
    return balances(member)["available"] >= MIN_WITHDRAW

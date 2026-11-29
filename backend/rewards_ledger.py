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


FORMAT = "rewards-ledger-jsonl-v1"
_HEADER = json.dumps({"format": FORMAT}, sort_keys=True)
# file: what we know about the bytes on disk, learned only by load() or by our own writes.
#   None   unknown (nothing loaded yet): a non-empty file is refused until load() ran
#   "ok"   every line is a complete, valid, newline-terminated line
#   "open" the last line is valid but has no newline yet: next append adds one first
#   ("cut", n)  an invalid torn fragment starts at byte n: cut there before appending
#   "empty" file is missing or blank: next append writes the header from scratch
_STATE = {"legacy_file": False, "broken": False, "file": None}


def reset_for_tests() -> None:
    with _LOCK:
        _ENTRIES.clear()
        _KEYS.clear()
        _BY_MEMBER.clear()
        _STATE["legacy_file"] = False
        _STATE["broken"] = False
        _STATE["file"] = None
        try:
            os.remove(LEDGER_FILE)
        except OSError:
            pass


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


def verify_index() -> bool:
    """True when the key and per-member indexes match the entry list exactly."""
    with _LOCK:
        if len(_KEYS) != len(_ENTRIES) or any(_KEYS.get(e["key"]) is not e for e in _ENTRIES):
            return False
        flat = [e for lines in _BY_MEMBER.values() for e in lines]
        if len(flat) != len(_ENTRIES) or {id(e) for e in flat} != {id(e) for e in _ENTRIES}:
            return False
        for m, lines in _BY_MEMBER.items():
            if any(e["member"] != m for e in lines):
                return False
            if [e["seq"] for e in lines] != sorted(e["seq"] for e in lines):
                return False
        return True


def _valid_entry(e) -> bool:
    return (isinstance(e, dict)
            and isinstance(e.get("key"), str) and e["key"]
            and isinstance(e.get("member"), str) and e["member"]
            and e.get("kind") in KINDS
            and isinstance(e.get("amount"), int) and not isinstance(e.get("amount"), bool)
            and e["amount"] > 0
            and e.get("from") in BUCKETS and e.get("to") in BUCKETS
            and (e["from"], e["to"]) == KINDS[e["kind"]]
            and isinstance(e.get("seq"), int) and not isinstance(e.get("seq"), bool)
            and isinstance(e.get("at"), str) and e["at"])


def _parse(text: str):
    """Return (entries, legacy, tail). Raises LedgerError on anything that is not a
    clean ledger. Only an unterminated last line (crash mid-append) is tolerated:
    kept when it is a complete valid entry, dropped when it is a fragment.
    tail is "empty", "ok", "open" (valid, no newline) or ("cut", byte_offset)."""
    if not text.strip():
        return [], False, "empty"
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, dict) and isinstance(data.get("entries"), list):
        rows, legacy = data["entries"], True
        raw_rows = [(n + 1, r) for n, r in enumerate(rows)]
        tail = "ok"
    else:
        tail = "ok"
        legacy = False
        lines = text.split("\n")
        clean_end = text.endswith("\n")
        if clean_end:
            lines = lines[:-1]
        raw_rows = []
        first = True
        for n, line in enumerate(lines):
            torn_tail = (not clean_end) and n == len(lines) - 1
            try:
                row = json.loads(line)
            except ValueError:
                if torn_tail:
                    tail = ("cut", len(("\n".join(lines[:n]) + "\n").encode("utf-8")))
                    break
                raise LedgerError("corrupt_ledger_line_%d" % (n + 1))
            if first:
                first = False
                if not (isinstance(row, dict) and row.get("format") == FORMAT and len(row) == 1):
                    raise LedgerError("unrecognized_ledger_format")
                continue
            if torn_tail and not _valid_entry(row):
                tail = ("cut", len(("\n".join(lines[:n]) + "\n").encode("utf-8")))
                break
            if torn_tail:
                tail = "open"
            raw_rows.append((n + 1, row))
        if first:
            raise LedgerError("unrecognized_ledger_format")
    out, seen = [], set()
    for n, row in raw_rows:
        if not _valid_entry(row):
            raise LedgerError("invalid_ledger_line_%d" % n)
        if row["key"] in seen:
            raise LedgerError("duplicate_key_line_%d" % n)
        if row["seq"] != len(out) + 1:
            raise LedgerError("seq_mismatch_line_%d" % n)
        seen.add(row["key"])
        out.append(row)
    return out, legacy, tail


def load() -> int:
    """Read the ledger all-or-nothing. Accepts the old single-JSON file (migrated to
    JSON lines on the next post) and the JSON-lines file. Any bad line raises and
    leaves the in-memory ledger empty and unsafe to post to; only an unterminated
    last line from a crash mid-append is ignored."""
    with _LOCK:
        _ENTRIES.clear()
        _KEYS.clear()
        _BY_MEMBER.clear()
        _STATE["legacy_file"] = False
        _STATE["file"] = None
        _STATE["broken"] = True          # cleared only by a clean load
        try:
            with open(LEDGER_FILE, "r", encoding="utf-8") as fh:
                text = fh.read()
        except FileNotFoundError:
            _STATE["broken"] = False
            _STATE["file"] = "empty"
            return 0
        entries, legacy, tail = _parse(text)
        for e in entries:
            _index(e)
        if not verify_index():
            _ENTRIES.clear(); _KEYS.clear(); _BY_MEMBER.clear()
            raise LedgerError("index_inconsistent")
        _STATE["legacy_file"] = legacy
        _STATE["file"] = "ok" if legacy else tail
        _STATE["broken"] = False
        return len(_ENTRIES)


def _rewrite_all() -> None:
    """One-time migration of an old single-JSON file to JSON lines. Writes a temp
    file, fsyncs, then os.replace: the old file stays intact if any step fails."""
    tmp = LEDGER_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(_HEADER + "\n")
            for e in _ENTRIES:
                fh.write(json.dumps(e, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, LEDGER_FILE)
        _STATE["file"] = "ok"
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    _STATE["legacy_file"] = False


def _cut_to(size: int) -> None:
    """Cut the file back to size. Failing to do so leaves a partial line in the
    file, so the ledger refuses all further posts until a clean load()."""
    try:
        with open(LEDGER_FILE, "r+b") as fh:
            fh.truncate(size)
    except Exception:
        _STATE["broken"] = True
        raise LedgerError("ledger_file_unrecoverable_reload_required")


def _save(entry: Dict) -> None:
    """Append one line. Cost does not grow with ledger size. Never writes into a file
    that is not a recognised ledger, or one load() has not vetted. On a failed append
    the file is cut back to its previous length, or the ledger fails closed."""
    if _STATE["legacy_file"]:
        _rewrite_all()          # entry is already in _ENTRIES
        return
    try:
        size = os.path.getsize(LEDGER_FILE)
    except FileNotFoundError:
        size = 0
    state = _STATE["file"]
    if state is None:
        if size == 0:
            state = "empty"
        else:
            with open(LEDGER_FILE, "rb") as fh:
                first = fh.readline().decode("utf-8", "replace").strip()
            try:
                recognised = json.loads(first) == {"format": FORMAT}
            except ValueError:
                recognised = False
            raise LedgerError("ledger_file_not_loaded" if recognised else "unrecognized_ledger_format")
    prefix = ""
    if state == "empty":
        if size:
            _cut_to(0)
            size = 0
        prefix = _HEADER + "\n"
    elif isinstance(state, tuple):          # ("cut", offset): drop an invalid torn fragment
        size = state[1]
        _cut_to(size)
    elif state == "open":                    # valid last line is missing its newline
        prefix = "\n"
        size += 1
    try:
        with open(LEDGER_FILE, "a", encoding="utf-8") as fh:
            fh.write(prefix + json.dumps(entry, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    except Exception:
        # back to the last complete line: a valid unterminated line keeps its bytes
        _cut_to(size - 1 if state == "open" else size)
        raise
    _STATE["file"] = "ok"


def post(member: str, kind: str, amount: int, key: str, reason: str, source: str,
         persist: bool = True, at: Optional[str] = None) -> Dict:
    """Append one line. Same key twice returns the first line, never a second.

    A repeat must carry the same member, kind, amount, reason and source; any
    difference raises key_reused_with_different_values instead of silently
    returning the old line. HOLD_DAYS and MONTHLY_BUDGET are not enforced
    here: the R3 engine (rewards_engine) applies them before posting.
    """
    if _STATE["broken"]:
        raise LedgerError("ledger_unsafe_reload_required")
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

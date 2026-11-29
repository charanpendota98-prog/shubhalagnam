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
_DEFAULT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rewards_ledger.json")

# What we know about the file on disk. Learned only by load() or by our own writes.
#   file  None   nothing loaded yet: a non-empty file is refused until load() ran
#         "ok"   every line complete, valid and newline-terminated
#         "open" the last line (entry or header) is complete but has no newline yet
#         ("cut", n)  an incomplete fragment starts at byte n: cut there before appending
#         "empty" file missing or blank: the next write starts from scratch with a header
#   size  exact byte size of the file when we last read or wrote it. A different size at
#         write time means someone else touched the file: refuse, never cut or append.
_STATE = {"legacy_file": False, "broken": False, "file": None, "size": None}


def reset_for_tests() -> None:
    with _LOCK:
        _ENTRIES.clear()
        _KEYS.clear()
        _BY_MEMBER.clear()
        _STATE.update({"legacy_file": False, "broken": False, "file": None, "size": None})
        if LEDGER_FILE != _DEFAULT_FILE:     # only ever remove a file the test pointed us at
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
    if not (isinstance(e, dict)
            and isinstance(e.get("key"), str) and e["key"]
            and isinstance(e.get("member"), str) and e["member"]
            and e.get("kind") in KINDS
            and isinstance(e.get("amount"), int) and not isinstance(e.get("amount"), bool)
            and 0 < e["amount"] <= HARD_CAP
            and e.get("from") in BUCKETS and e.get("to") in BUCKETS
            and (e["from"], e["to"]) == KINDS[e["kind"]]
            and isinstance(e.get("seq"), int) and not isinstance(e.get("seq"), bool)
            and isinstance(e.get("at"), str) and e["at"]):
        return False
    try:
        normalize_at(e["at"])
    except LedgerError:
        return False
    return True


def _is_header(row) -> bool:
    return isinstance(row, dict) and row.get("format") == FORMAT and len(row) == 1


def _json_line(raw: bytes):
    """Parse one line of bytes as JSON, or raise ValueError (bad bytes count too)."""
    return json.loads(raw.decode("utf-8"))


def _parse(data: bytes):
    """Return (entries, legacy, tail). Works on bytes so every offset is a byte offset
    whatever the line endings. Raises LedgerError on anything that is not a clean
    ledger. Only an unterminated last line (crash mid-append) is tolerated: kept when
    it is complete, cut when it is a fragment.
    tail is "empty", "ok", "open" or ("cut", byte_offset)."""
    if not data.strip():
        return [], False, "empty"
    try:
        whole = _json_line(data)
    except ValueError:
        whole = None
    if isinstance(whole, dict) and isinstance(whole.get("entries"), list):
        raw_rows, tail, legacy = [(n + 1, r) for n, r in enumerate(whole["entries"])], "ok", True
    else:
        legacy, tail, raw_rows = False, "ok", []
        clean_end = data.endswith(b"\n")
        lines = data.split(b"\n")
        if clean_end:
            lines = lines[:-1]
        offset = 0
        for n, raw in enumerate(lines):
            torn_tail = (not clean_end) and n == len(lines) - 1
            try:
                row = _json_line(raw)
            except ValueError:
                if torn_tail:
                    tail = ("cut", offset)
                    break
                raise LedgerError("corrupt_ledger_line_%d" % (n + 1))
            if n == 0:
                if not _is_header(row):
                    raise LedgerError("unrecognized_ledger_format")
                if torn_tail:
                    tail = "open"
            else:
                if torn_tail and not _valid_entry(row):
                    tail = ("cut", offset)
                    break
                if torn_tail:
                    tail = "open"
                raw_rows.append((n + 1, row))
            offset += len(raw) + 1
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
    last line from a crash mid-append is tolerated."""
    with _LOCK:
        _ENTRIES.clear()
        _KEYS.clear()
        _BY_MEMBER.clear()
        _STATE.update({"legacy_file": False, "file": None, "size": None, "broken": True})
        try:
            with open(LEDGER_FILE, "rb") as fh:
                data = fh.read()
        except FileNotFoundError:
            _STATE.update({"broken": False, "file": "empty", "size": 0})
            return 0
        entries, legacy, tail = _parse(data)
        for e in entries:
            _index(e)
        if not verify_index():
            _ENTRIES.clear(); _KEYS.clear(); _BY_MEMBER.clear()
            raise LedgerError("index_inconsistent")
        _STATE.update({"legacy_file": legacy, "file": "ok" if legacy else tail,
                       "size": len(data), "broken": False})
        return len(_ENTRIES)


def _file_size() -> int:
    try:
        return os.path.getsize(LEDGER_FILE)
    except FileNotFoundError:
        return 0


def _rewrite_all() -> None:
    """One-time migration of an old single-JSON file to JSON lines. Writes a temp
    file, fsyncs, then os.replace: the old file stays intact if any step fails."""
    if _file_size() != _STATE["size"]:
        raise LedgerError("ledger_changed_reload_required")
    tmp = LEDGER_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(_HEADER + "\n")
            for e in _ENTRIES:
                fh.write(json.dumps(e, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, LEDGER_FILE)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    _STATE.update({"legacy_file": False, "file": "ok", "size": _file_size()})


def _cut_to(size: int) -> None:
    """Cut the file back to size. Failing to do so leaves a partial line in the
    file, so the ledger refuses all further posts until a clean load()."""
    try:
        with open(LEDGER_FILE, "r+b") as fh:
            fh.truncate(size)
    except Exception:
        _STATE["broken"] = True
        raise LedgerError("ledger_file_unrecoverable_reload_required")


_PEEK_BYTES = 1 << 20


def _refuse_unvetted(size: int) -> None:
    """A non-empty file nobody loaded: say why we will not touch it. Reads at most
    _PEEK_BYTES, so a large file costs the same as a small one. Both answers refuse; the
    code only tells the operator whether load() would accept the file. A file over the
    peek size that starts with { is reported as not loaded (it may be a legacy ledger)."""
    with open(LEDGER_FILE, "rb") as fh:
        data = fh.read(_PEEK_BYTES + 1)
    whole_file = len(data) <= _PEEK_BYTES
    try:
        first = _json_line(data.split(b"\n", 1)[0]) if (b"\n" in data or whole_file) else None
    except ValueError:
        first = None
    try:
        whole = _json_line(data) if whole_file else None
    except ValueError:
        whole = None
    recognised = _is_header(first) or (isinstance(whole, dict) and isinstance(whole.get("entries"), list))
    if not whole_file and data.lstrip()[:1] == b"{":
        recognised = True  # too big to parse here: a legacy whole-JSON ledger looks like this
    raise LedgerError("ledger_file_not_loaded" if recognised else "unrecognized_ledger_format")


def _save(entry: Dict) -> None:
    """Append one line. Cost does not grow with ledger size. Works only on a file
    load() vetted and nobody else has touched since (exact byte size): otherwise it
    refuses and leaves the file alone. A failed append is cut back to the previous
    length, or the ledger fails closed.

    Known limit: the guard is the exact byte size. An outside edit that keeps the file
    the same size is not detected until the next load(); the ledger file is written only
    by this process, so that is an operator error, not a code path."""
    if _STATE["legacy_file"]:
        _rewrite_all()          # entry is already in _ENTRIES
        return
    size = _file_size()
    state = _STATE["file"]
    if state is None:
        if size == 0:
            state = "empty"
        else:
            _refuse_unvetted(size)
    elif size != _STATE["size"]:
        raise LedgerError("ledger_changed_reload_required")
    prefix = ""
    if state == "empty":
        if size:
            _cut_to(0)
            size = 0
        prefix = _HEADER + "\n"
    elif isinstance(state, tuple):          # ("cut", offset): drop an incomplete fragment
        size = state[1]
        _cut_to(size)
        if size == 0:                        # the torn fragment was the header itself
            prefix = _HEADER + "\n"
    elif state == "open":                    # complete last line is missing its newline
        prefix = "\n"
    keep = size                              # bytes that must survive a failed append
    try:
        with open(LEDGER_FILE, "ab") as fh:
            fh.write((prefix + json.dumps(entry, sort_keys=True) + "\n").encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())
    except Exception:
        _cut_to(keep)
        raise
    _STATE.update({"file": "ok", "size": _file_size()})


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

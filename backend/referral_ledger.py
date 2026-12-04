"""Referral money ledger (plan v2.3 section 4, build step 3).

Separate SQLite (WAL) money database. Integer paise only. Append-only:
balance and state are folds over rows, never columns mutated in place —
UPDATE and DELETE are blocked by database triggers, and connect() enables
PRAGMA recursive_triggers so an INSERT OR REPLACE cannot bypass the DELETE
trigger. Idempotency is enforced by a UNIQUE constraint on the row key,
with BEGIN IMMEDIATE writer transactions so the unique index is the
backstop, not the check.

Row types: referral_commission, milestone_bonus, reversal, payout_reserve,
payout_success, payout_return, admin_adjust.

Idempotency keys (built by the helpers below, never by callers):
  commission:{provider}:{payment_id}
  achievement:{referrer}:{N}:{generation}
  reversal:{refund_id}
  reversal:{refund_id}:achievement:{N}   (milestone-bonus reversals; extends
                                          the reversal scheme, documented
                                          deviation from plan section 4)
  payout:{payout_id}:{phase}

Availability is time-derived, never stored as state: a commission is
PENDING until its settlement time + 30 days, then 80% is AVAILABLE; the
20% holdback releases 30 days after that. available_at / holdback_at are
IMMUTABLE deadlines derived deterministically from settled_at at insert
time (settled_at + 30d, settled_at + 60d) and stored for fold efficiency;
the row STATE (PENDING / AVAILABLE_WITH_HOLDBACK / AVAILABLE) is derived
from those deadlines at read time and is never stored. Nothing is ever
UPDATEd to "release" a row, so a crash can never leave a row
half-released.

A reversal is a new negative row referencing the original payment_id. A
refund that arrives before its credit is stored as-is (member NULL) and
applies to the credit when the credit lands (the fold matches on
payment_id).

Fold rules (balance_paise), fixed by review:
  * Credits fold before reversals (ORDER BY reversal-last, then row id) so
    the result never depends on the SQLite query plan.
  * Reversals tied to a payment apply at most that payment's commission
    amount in total, so a refund-first row written for more than the
    eventual credit can never take more than the credit minted.
  * Writers cap an explicit reversal amount at the commission minus
    reversals already posted for that payment (amount_exceeds_remaining).

Writer safety: every writer validates its arguments BEFORE BEGIN IMMEDIATE
and runs its body inside the writer() context manager, which rolls back and
re-raises on any exception — a connection is never left inside a failed
transaction. The qualifying-count checks for milestone bonuses run INSIDE
the writer transaction (count_qualifying), so a caller working from a
stale count can neither mint a bonus below threshold nor reverse one that
is still supported.

Two non-money tables share the database (added in schema v2, build step 4):
webhook_inbox (append-only audit of signature-verified gateway events,
UNIQUE on (provider, event_id)) and consumer_state (the webhook consumer's
processing cursor — deliberately NOT append-only: it is processing state,
not money; every money effect of re-processing is idempotent on the
entries keys, so a cursor replay is a harmless duplicate no-op).

This module is storage and folds only. It decides no amounts, reads no user
store and calls no route. Wiring (webhook consumer, state machine sweep,
milestone engine) is later build steps. Nothing here runs unless a caller
calls it; the rewards flag gate in referral.py stays the live guard.
"""
from __future__ import annotations

import contextlib
import logging
import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

DEFAULT_LEDGER_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "referral_ledger.sqlite3")
LEDGER_FILE = os.environ.get("MANA_VIVAHA_REFERRAL_LEDGER_FILE", DEFAULT_LEDGER_FILE)

ROW_TYPES = (
    "referral_commission",
    "milestone_bonus",
    "reversal",
    "payout_reserve",
    "payout_success",
    "payout_return",
    "admin_adjust",
)

ACHIEVEMENT_N_VALUES = (5, 10, 15, 25, 50, 100)   # v2.3 thresholds; storage accepts any int > 0
AVAILABLE_DAYS = 30        # commission AVAILABLE at settlement + 30 days (80%)
HOLDBACK_DAYS = 30         # remaining 20% releases 30 days after that
HOLDBACK_PERCENT = 20

SCHEMA_VERSION = 5

# consumer_skips (Arena #293 round 3): the referral webhook consumer is
# deliberately does-NOT-mint a consumed capture - policy-ineligible
# (attribute_fn reason) or mint refused (frozen / blocked_recovery) - the
# reason is persisted here, append-only. Reconciliation accepts a recorded
# skip as a designed outcome; without it an eligible-but-unminted capture is
# indistinguishable from a lost mint and would freeze mints. It lives in the
# ledger schema so the backup verifier's reference build (Arena #294) knows
# its table and append-only triggers.
SKIP_SCHEMA = """
CREATE TABLE IF NOT EXISTS consumer_skips (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  provider   TEXT NOT NULL,
  event_id   TEXT NOT NULL,
  payment_id TEXT NOT NULL,
  reason     TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (provider, event_id)
);
CREATE TRIGGER IF NOT EXISTS consumer_skips_no_update BEFORE UPDATE ON consumer_skips
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS consumer_skips_no_delete BEFORE DELETE ON consumer_skips
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
"""

# reconciliation_runs (Arena #293 R4): the reconciler's own append-only run
# log. It lives in the ledger schema - like consumer_skips - so the backup
# verifier's reference build knows the table and its append-only triggers;
# otherwise every restore verification refuses the money DB after the first
# reconciliation run.
RECONCILE_RUNS_SCHEMA = """
CREATE TABLE IF NOT EXISTS reconciliation_runs (
  run_id  TEXT NOT NULL,
  check_name TEXT NOT NULL,
  ok      INTEGER NOT NULL,
  detail  TEXT NOT NULL DEFAULT '{}',
  at      TEXT NOT NULL,
  PRIMARY KEY (run_id, check_name)
);
CREATE TRIGGER IF NOT EXISTS reconciliation_runs_no_update BEFORE UPDATE ON reconciliation_runs
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS reconciliation_runs_no_delete BEFORE DELETE ON reconciliation_runs
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
"""

# reconcile_acks (Arena #293 note b): an operator's append-only acknowledgement
# of a PENDING reconciliation item (aged capture, pre-baseline unrecorded
# skip). It only relabels a pending item as acked in the run output; it never
# touches a mismatch, a freeze or a ledger row.
RECONCILE_ACKS_SCHEMA = """
CREATE TABLE IF NOT EXISTS reconcile_acks (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  kind       TEXT NOT NULL,
  payment_id TEXT NOT NULL,
  acked_by   TEXT NOT NULL,
  note       TEXT NOT NULL DEFAULT '',
  at         TEXT NOT NULL,
  UNIQUE (kind, payment_id)
);
CREATE TRIGGER IF NOT EXISTS reconcile_acks_no_update BEFORE UPDATE ON reconcile_acks
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS reconcile_acks_no_delete BEFORE DELETE ON reconcile_acks
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
"""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  key            TEXT NOT NULL UNIQUE,
  type           TEXT NOT NULL CHECK (type IN (
                   'referral_commission','milestone_bonus','reversal',
                   'payout_reserve','payout_success','payout_return','admin_adjust')),
  member         TEXT,                 -- account affected (referrer); NULL only on refund-first reversals
  counterparty   TEXT,                 -- referred member / payout destination / admin note ref
  amount_paise   INTEGER NOT NULL,     -- signed: credits positive, debits negative
  achievement_n  INTEGER,              -- set on milestone_bonus rows
  generation     INTEGER,              -- set on milestone_bonus rows
  provider       TEXT,                 -- payment provider tag, e.g. 'razorpay', 'manual'
  payment_id     TEXT,                 -- provider payment id this row mints from / reverses
  settled_at     TEXT,                 -- commission settlement time (UTC ISO seconds)
  available_at   TEXT,                 -- immutable deadline: settled_at + 30d (80% releases)
  holdback_at    TEXT,                 -- immutable deadline: available_at + 30d (20% releases)
  created_at     TEXT NOT NULL,        -- UTC ISO seconds
  meta           TEXT NOT NULL DEFAULT '{}'
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_entries_key ON entries(key);
-- One row per (member, N, generation). Generation only increments after a full
-- bonus reversal, and the single-writer transaction verifies that before
-- minting the next generation, so at most one LIVE bonus per (member, N).
CREATE UNIQUE INDEX IF NOT EXISTS ux_entries_achievement_gen
  ON entries(member, achievement_n, generation) WHERE type = 'milestone_bonus';
CREATE INDEX IF NOT EXISTS ix_entries_member ON entries(member);
CREATE INDEX IF NOT EXISTS ix_entries_payment ON entries(payment_id);

CREATE TABLE IF NOT EXISTS entitlements (
  referred    TEXT PRIMARY KEY,        -- one entitlement per referred member, ever
  referrer    TEXT NOT NULL,
  provider    TEXT NOT NULL,
  payment_id  TEXT NOT NULL UNIQUE,    -- one commission per provider payment
  settled_at  TEXT NOT NULL,
  created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_entitlements_referrer ON entitlements(referrer);

CREATE TABLE IF NOT EXISTS archived_shadow_entries (
  seq         INTEGER NOT NULL,
  key         TEXT NOT NULL UNIQUE,    -- shadow ledger key; re-import is idempotent
  raw         TEXT NOT NULL,           -- original JSON line, verbatim
  imported_at TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS entries_no_update BEFORE UPDATE ON entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS entries_no_delete BEFORE DELETE ON entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS entitlements_no_update BEFORE UPDATE ON entitlements
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS entitlements_no_delete BEFORE DELETE ON entitlements
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS archived_no_update BEFORE UPDATE ON archived_shadow_entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS archived_no_delete BEFORE DELETE ON archived_shadow_entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;

-- Build step 4: signature-verified gateway events, in receipt order.
-- Audit log: append-only like the money tables.
CREATE TABLE IF NOT EXISTS webhook_inbox (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  provider     TEXT NOT NULL,
  event_id     TEXT NOT NULL,
  event_type   TEXT NOT NULL,
  payment_id   TEXT,
  refund_id    TEXT,
  order_id     TEXT,
  amount_paise INTEGER,              -- event amount, audit only; never a mint amount
  payload      TEXT NOT NULL,        -- raw event JSON, verbatim
  received_at  TEXT NOT NULL,
  UNIQUE (provider, event_id)
);
CREATE TRIGGER IF NOT EXISTS webhook_inbox_no_update BEFORE UPDATE ON webhook_inbox
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS webhook_inbox_no_delete BEFORE DELETE ON webhook_inbox
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;

-- The consumer's processing cursor. Mutable by design: it is processing
-- state, not money. See the module docstring.
CREATE TABLE IF NOT EXISTS consumer_state (
  flow     TEXT PRIMARY KEY,
  last_seq INTEGER NOT NULL
);

-- Build step 8: engine flags per member (refund-rate freeze, early-cohort
-- review). Mutable processing state like consumer_state: flags gate future
-- minting; they are not money and never appear in the balance fold.
CREATE TABLE IF NOT EXISTS member_flags (
  member     TEXT NOT NULL,
  flag       TEXT NOT NULL,
  note       TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  cleared_at TEXT,
  PRIMARY KEY (member, flag)
);

-- Build step 9: cluster bans + admin settings (referral_admin). Bans key
-- on one normalized identifier (phone / device hash / payer instrument /
-- payout destination / member id) and follow that identifier to any
-- account that shares it; lifting keeps the row (audit), never deletes.
-- admin_settings holds mutable processing state (the rewards kill
-- switch); neither table is money and neither enters the balance fold.
CREATE TABLE IF NOT EXISTS cluster_bans (
  ban_id      TEXT PRIMARY KEY,
  kind        TEXT NOT NULL,
  value       TEXT NOT NULL,
  reason      TEXT NOT NULL DEFAULT '',
  banned_by   TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  lifted_at   TEXT,
  lifted_by   TEXT,
  lift_reason TEXT
);
CREATE INDEX IF NOT EXISTS ix_cluster_bans_value ON cluster_bans(kind, value);

CREATE TABLE IF NOT EXISTS admin_settings (
  key     TEXT PRIMARY KEY,
  value   TEXT NOT NULL,
  set_by  TEXT NOT NULL,
  set_at  TEXT NOT NULL
);

-- Build step 9b: admin amount config (referral_admin.set_config). LOWER-ONLY
-- overrides of the code constants, effective from the NEXT UTC day; past
-- ledger rows are never rewritten. Not money itself: the engine resolves
-- effective amounts from these rows at mint time.
CREATE TABLE IF NOT EXISTS admin_config (
  key           TEXT NOT NULL,   -- 'commission_paise' | 'achievement:{N}'
  value_paise   INTEGER NOT NULL,
  effective_day TEXT NOT NULL,   -- UTC YYYY-MM-DD, first day it applies
  set_by        TEXT NOT NULL,
  set_at        TEXT NOT NULL,
  reason        TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (key, effective_day)
);
""" + SKIP_SCHEMA + RECONCILE_RUNS_SCHEMA + RECONCILE_ACKS_SCHEMA

# Serialize schema setup within this process; the SQL itself is IF NOT EXISTS
# so two processes can also race it safely.
_INIT_LOCK = threading.Lock()

_log = logging.getLogger(__name__)


class LedgerError(ValueError):
    pass


def _now_iso(now: Optional[datetime] = None) -> str:
    d = now or datetime.now(timezone.utc)
    if not isinstance(d, datetime):
        raise LedgerError("now_must_be_datetime")
    if d.tzinfo is None:
        raise LedgerError("timestamp_needs_timezone")
    return d.astimezone(timezone.utc).isoformat(timespec="seconds")


def _parse_iso(value: str) -> datetime:
    try:
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        raise LedgerError("bad_timestamp")
    if d.tzinfo is None:
        raise LedgerError("timestamp_needs_timezone")
    return d.astimezone(timezone.utc)


def _check_paise(amount) -> int:
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise LedgerError("amount_must_be_int_paise")
    if amount == 0:
        raise LedgerError("amount_zero")
    return amount


def _check_text(value, name: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise LedgerError(f"{name}_required")
    return value.strip()


def _check_n(n) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
        raise LedgerError("bad_achievement_n")
    return n


# ---- idempotency key helpers (the only way keys are built) ----

def commission_key(provider: str, payment_id: str) -> str:
    return f"commission:{_check_text(provider, 'provider')}:{_check_text(payment_id, 'payment_id')}"


def achievement_key(referrer: str, n: int, generation: int) -> str:
    return f"achievement:{_check_text(referrer, 'referrer')}:{int(n)}:{int(generation)}"


def reversal_key(refund_id: str) -> str:
    return f"reversal:{_check_text(refund_id, 'refund_id')}"


def payout_key(payout_id: str, phase: str) -> str:
    if phase not in ("reserve", "success", "return"):
        raise LedgerError("bad_payout_phase")
    return f"payout:{_check_text(payout_id, 'payout_id')}:{phase}"


def admin_adjust_key(adjust_id: str) -> str:
    return f"admin_adjust:{_check_text(adjust_id, 'adjust_id')}"


# ---- connection / schema ----

def connect(path: Optional[str] = None) -> sqlite3.Connection:
    """Open the ledger database (WAL). Each thread/process must use its own
    connection; sqlite3 connections are not shared across workers."""
    conn = sqlite3.connect(path or LEDGER_FILE, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    _journal = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
    if str(_journal).lower() != "wal":
        # WAL can be unavailable (some network volumes). The ledger still
        # works, but a writer then BLOCKS readers — restore verification
        # treats that as MoneyDbBusy, never as damage (Arena #294 round 3).
        _log.warning("referral ledger journal_mode=%s (WAL unavailable); "
                     "writers will block readers on this volume", _journal)
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA synchronous=NORMAL")
    # Without this, INSERT OR REPLACE deletes the old row WITHOUT firing the
    # append-only DELETE trigger. Turn it on so REPLACE is blocked too.
    conn.execute("PRAGMA recursive_triggers=ON")
    with _INIT_LOCK:
        conn.executescript(_SCHEMA)
        row = conn.execute("PRAGMA user_version").fetchone()
        if row[0] < SCHEMA_VERSION:
            conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
    return conn


def begin_immediate(conn) -> None:
    """Open a write transaction: take the write lock before any read in the
    transaction, so a check-then-insert can never interleave with another
    writer. Public for one-shot tools (the migrator); module writers use
    the writer() context manager instead."""
    conn.execute("BEGIN IMMEDIATE")


def _begin(conn) -> None:
    begin_immediate(conn)


@contextlib.contextmanager
def writer(conn):
    """One BEGIN IMMEDIATE transaction. Any exception rolls back and
    re-raises, so a failed writer never leaves the connection inside a
    transaction (sqlite3 would then refuse the next BEGIN)."""
    _begin(conn)
    try:
        yield
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _row_to_dict(r: sqlite3.Row) -> Dict:
    return {k: r[k] for k in r.keys()}


def get_by_key(conn, key: str) -> Optional[Dict]:
    r = conn.execute("SELECT * FROM entries WHERE key=?", (key,)).fetchone()
    return _row_to_dict(r) if r else None


# ---- writers (each is one BEGIN IMMEDIATE transaction) ----

def _insert_commission_txn(conn, *, key, provider, payment_id, referrer,
                           referred, amount_paise, settled, at, meta) -> Dict:
    """Commission insert, run INSIDE an existing writer transaction.
    Returns the same shape post_commission returns; never commits/rolls back.
    """
    existing = get_by_key(conn, key)
    if existing is not None:
        return {"created": False, "key": key, "reason": "duplicate", "row": existing}
    ent = conn.execute("SELECT * FROM entitlements WHERE referred=?", (referred,)).fetchone()
    if ent is not None:
        return {"created": False, "key": key, "reason": "entitlement_exists"}
    st = _parse_iso(settled)
    available_at = (st + timedelta(days=AVAILABLE_DAYS)).isoformat(timespec="seconds")
    holdback_at = (st + timedelta(days=AVAILABLE_DAYS + HOLDBACK_DAYS)).isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,payment_id,"
        " settled_at,available_at,holdback_at,created_at,meta)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (key, "referral_commission", referrer, referred, amount_paise,
         provider, payment_id, settled, available_at, holdback_at, at, meta))
    conn.execute(
        "INSERT INTO entitlements (referred,referrer,provider,payment_id,settled_at,created_at)"
        " VALUES (?,?,?,?,?,?)",
        (referred, referrer, provider, payment_id, settled, at))
    return {"created": True, "key": key, "reason": None}


def post_commission(conn, *, provider: str, payment_id: str, referrer: str,
                    referred: str, amount_paise: int, settled_at,
                    now: Optional[datetime] = None, meta: str = "{}") -> Dict:
    """Mint a referral commission (PENDING; availability is time-derived).

    Idempotent on commission:{provider}:{payment_id}. One entitlement per
    referred member: a second payment for the same referred member does not
    mint again. A different payment_id replayed under the same key cannot
    exist (the key contains the payment_id).
    Returns {"created": bool, "key": str, "reason": str|None}; a duplicate
    return includes the existing row under "row".
    """
    provider = _check_text(provider, "provider")
    payment_id = _check_text(payment_id, "payment_id")
    referrer = _check_text(referrer, "referrer")
    referred = _check_text(referred, "referred")
    amount_paise = _check_paise(amount_paise)
    if amount_paise < 0:
        raise LedgerError("commission_must_be_positive")
    settled = _now_iso(_parse_iso(settled_at))
    at = _now_iso(now)
    key = commission_key(provider, payment_id)

    with writer(conn):
        try:
            res = _insert_commission_txn(
                conn, key=key, provider=provider, payment_id=payment_id,
                referrer=referrer, referred=referred, amount_paise=amount_paise,
                settled=settled, at=at, meta=meta)
            conn.execute("COMMIT")
            return res
        except sqlite3.IntegrityError:
            # Unique-index backstop fired (concurrent worker won the race).
            conn.execute("ROLLBACK")
            return {"created": False, "key": key, "reason": "duplicate",
                    "row": get_by_key(conn, key)}


def _insert_reversal_txn(conn, *, key, refund_id, payment_id, amount_paise,
                         at, meta) -> Dict:
    """Reversal insert, run INSIDE an existing writer transaction."""
    existing = get_by_key(conn, key)
    if existing is not None:
        return {"created": False, "key": key, "reason": "duplicate", "row": existing}
    comm = conn.execute(
        "SELECT * FROM entries WHERE type='referral_commission' AND payment_id=?",
        (payment_id,)).fetchone()
    prior = 0
    if comm is not None:
        prior = conn.execute(
            "SELECT COALESCE(SUM(-amount_paise),0) AS rev FROM entries"
            " WHERE type='reversal' AND payment_id=?", (payment_id,)).fetchone()["rev"]
    if amount_paise is None:
        if comm is None:
            return {"created": False, "key": key, "reason": "amount_required_refund_first"}
        amount_paise = comm["amount_paise"] - prior
        if amount_paise <= 0:
            return {"created": False, "key": key, "reason": "already_fully_reversed"}
    elif comm is not None and amount_paise > comm["amount_paise"] - prior:
        return {"created": False, "key": key, "reason": "amount_exceeds_remaining"}
    member = comm["member"] if comm is not None else None
    counterparty = comm["counterparty"] if comm is not None else None
    provider = comm["provider"] if comm is not None else None
    conn.execute(
        "INSERT INTO entries (key,type,member,counterparty,amount_paise,provider,payment_id,created_at,meta)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (key, "reversal", member, counterparty, -amount_paise, provider, payment_id, at, meta))
    return {"created": True, "key": key, "reason": None}


def post_reversal(conn, *, refund_id: str, payment_id: str,
                  amount_paise: Optional[int] = None,
                  now: Optional[datetime] = None, meta: str = "{}") -> Dict:
    """Reverse a commission (full remaining amount by default). Works
    refund-first: if the commission has not landed yet the row is stored
    with member NULL and applies to the credit when it lands (the fold
    matches payment_id; the fold caps applied reversals per payment at the
    commission amount).
    Idempotent on reversal:{refund_id}.
    An explicit amount is capped at commission minus reversals already
    posted for the payment: more than that refuses with
    amount_exceeds_remaining.
    """
    refund_id = _check_text(refund_id, "refund_id")
    payment_id = _check_text(payment_id, "payment_id")
    if amount_paise is not None:
        amount_paise = _check_paise(amount_paise)
        if amount_paise < 0:
            raise LedgerError("reversal_amount_must_be_positive")
    at = _now_iso(now)
    key = reversal_key(refund_id)

    with writer(conn):
        try:
            res = _insert_reversal_txn(
                conn, key=key, refund_id=refund_id, payment_id=payment_id,
                amount_paise=amount_paise, at=at, meta=meta)
            conn.execute("COMMIT")
            return res
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK")
            return {"created": False, "key": key, "reason": "duplicate",
                    "row": get_by_key(conn, key)}


def _bonus_fully_reversed(conn, member: str, n: int, generation: int) -> bool:
    bonus = conn.execute(
        "SELECT * FROM entries WHERE type='milestone_bonus' AND member=?"
        " AND achievement_n=? AND generation=?",
        (member, n, generation)).fetchone()
    if bonus is None:
        return False
    rev = conn.execute(
        "SELECT COALESCE(SUM(-amount_paise),0) AS rev FROM entries"
        " WHERE type='reversal' AND counterparty=?",
        (bonus["key"],)).fetchone()["rev"]
    return rev >= bonus["amount_paise"]


def _insert_achievement_txn(conn, *, referrer, n, amount_paise, settled, at, meta) -> Dict:
    """Milestone bonus insert, run INSIDE an existing writer transaction.
    The qualifying count is re-derived inside the transaction."""
    if count_qualifying(conn, referrer) < n:
        return {"created": False, "key": None, "reason": "count_below_threshold"}
    row = conn.execute(
        "SELECT MAX(generation) AS g FROM entries"
        " WHERE type='milestone_bonus' AND member=? AND achievement_n=?",
        (referrer, n)).fetchone()
    latest = row["g"] if row and row["g"] is not None else 0
    if latest == 0:
        generation = 1
    elif _bonus_fully_reversed(conn, referrer, n, latest):
        generation = latest + 1
    else:
        key = achievement_key(referrer, n, latest)
        return {"created": False, "key": key, "reason": "live_bonus_exists",
                "row": get_by_key(conn, key)}
    key = achievement_key(referrer, n, generation)
    st = _parse_iso(settled)
    available_at = (st + timedelta(days=AVAILABLE_DAYS)).isoformat(timespec="seconds")
    holdback_at = (st + timedelta(days=AVAILABLE_DAYS + HOLDBACK_DAYS)).isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO entries (key,type,member,amount_paise,achievement_n,generation,"
        " settled_at,available_at,holdback_at,created_at,meta)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (key, "milestone_bonus", referrer, amount_paise, n, generation,
         settled, available_at, holdback_at, at, meta))
    return {"created": True, "key": key, "reason": None, "generation": generation,
            "amount_paise": amount_paise}


def post_achievement(conn, *, referrer: str, n: int, amount_paise: int,
                     settled_at, now: Optional[datetime] = None,
                     meta: str = "{}") -> Dict:
    """Mint a milestone bonus. One LIVE achievement per (referrer, N):
    generation starts at 1 and increments only after the previous generation
    was fully reversed (re-earn). The qualifying count is re-derived INSIDE
    this writer transaction (count_qualifying) and must be >= n, so a caller
    working from a stale count can never mint below threshold.
    The unique (member, achievement_n, generation) index is the backstop.
    """
    referrer = _check_text(referrer, "referrer")
    n = _check_n(n)
    amount_paise = _check_paise(amount_paise)
    if amount_paise < 0:
        raise LedgerError("bonus_must_be_positive")
    settled = _now_iso(_parse_iso(settled_at))
    at = _now_iso(now)

    with writer(conn):
        try:
            res = _insert_achievement_txn(
                conn, referrer=referrer, n=n, amount_paise=amount_paise,
                settled=settled, at=at, meta=meta)
            res.pop("generation", None)
            res.pop("amount_paise", None)
            conn.execute("COMMIT")
            return res
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK")
            # Only a collision on the very key we tried to insert is a
            # duplicate; any other constraint failure is a real error.
            key = achievement_key(referrer, n, 1)
            row = conn.execute(
                "SELECT MAX(generation) AS g FROM entries"
                " WHERE type='milestone_bonus' AND member=? AND achievement_n=?",
                (referrer, n)).fetchone()
            if row and row["g"] is not None:
                key = achievement_key(referrer, n, row["g"] + 1)
            existing = get_by_key(conn, key)
            if existing is None:
                raise
            return {"created": False, "key": key, "reason": "duplicate", "row": existing}


def _insert_achievement_reversal_txn(conn, *, referrer, n, refund_id, at, meta) -> Dict:
    """Milestone-bonus reversal insert, run INSIDE an existing writer
    transaction. Re-derives the qualifying count inside the transaction."""
    key = f"{reversal_key(refund_id)}:achievement:{n}"
    existing = get_by_key(conn, key)
    if existing is not None:
        return {"created": False, "key": key, "reason": "duplicate", "row": existing}
    row = conn.execute(
        "SELECT MAX(generation) AS g FROM entries"
        " WHERE type='milestone_bonus' AND member=? AND achievement_n=?",
        (referrer, n)).fetchone()
    latest = row["g"] if row and row["g"] is not None else 0
    if latest == 0:
        return {"created": False, "key": None, "reason": "no_bonus"}
    if _bonus_fully_reversed(conn, referrer, n, latest):
        return {"created": False, "key": None, "reason": "already_reversed"}
    if count_qualifying(conn, referrer) >= n:
        return {"created": False, "key": None, "reason": "count_still_supports"}
    bonus = conn.execute(
        "SELECT * FROM entries WHERE type='milestone_bonus' AND member=?"
        " AND achievement_n=? AND generation=?",
        (referrer, n, latest)).fetchone()
    conn.execute(
        "INSERT INTO entries (key,type,member,counterparty,amount_paise,achievement_n,"
        " generation,created_at,meta) VALUES (?,?,?,?,?,?,?,?,?)",
        (key, "reversal", referrer, bonus["key"], -bonus["amount_paise"], n, latest, at, meta))
    return {"created": True, "key": key, "reason": None}


def reverse_achievement(conn, *, referrer: str, n: int,
                        refund_id: str, now: Optional[datetime] = None,
                        meta: str = "{}") -> Dict:
    """Reverse the live milestone bonus for (referrer, N) in full (count
    dropped below N). Written as a reversal row whose counterparty is the
    bonus key. The qualifying count is re-derived INSIDE this writer
    transaction: if it still supports the bonus the reversal refuses with
    count_still_supports.
    Idempotent on reversal:{refund_id}:achievement:{n} (an extension of the
    plan's reversal:{refund_id} scheme, documented in the module docstring).
    """
    referrer = _check_text(referrer, "referrer")
    n = _check_n(n)
    refund_id = _check_text(refund_id, "refund_id")
    at = _now_iso(now)
    key = f"{reversal_key(refund_id)}:achievement:{n}"

    with writer(conn):
        try:
            res = _insert_achievement_reversal_txn(
                conn, referrer=referrer, n=n, refund_id=refund_id, at=at, meta=meta)
            conn.execute("COMMIT")
            return res
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK")
            return {"created": False, "key": key, "reason": "duplicate",
                    "row": get_by_key(conn, key)}


# ---- folds (reads; no writes anywhere below) ----

def count_qualifying(conn, referrer: str) -> int:
    """The one count function (plan section 4): distinct referred members of
    this referrer with a qualifying payment that has not been reversed.
    Levels, badges, bonuses and reconciliation all read this."""
    referrer = _check_text(referrer, "referrer")
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM entitlements e"
        " WHERE e.referrer=? AND NOT EXISTS ("
        "   SELECT 1 FROM entries r WHERE r.type='reversal'"
        "   AND r.payment_id=e.payment_id"
        "   GROUP BY r.payment_id"
        "   HAVING COALESCE(SUM(-r.amount_paise),0) >="
        "     (SELECT c2.amount_paise FROM entries c2"
        "      WHERE c2.type='referral_commission' AND c2.payment_id=e.payment_id))",
        (referrer,)).fetchone()
    return int(row["c"])


def balance_paise(conn, member: str, now: Optional[datetime] = None) -> Dict:
    """Fold one member's rows into pending / available / holdback / lifetime.
    Reversals apply immediately (they are effective when written). A member's
    balance may go negative after a post-release reversal (plan section 4);
    negative totals are reported, not clamped, and block withdrawal upstream.

    Fold order is explicit: credits first (row id order), then reversals
    (row id order), so the result never depends on the query plan. A
    reversal tied to a payment applies at most that payment's commission
    amount (tracked across all reversals for the payment), so a refund-first
    row written for more than the eventual credit takes only the credit.
    """
    member = _check_text(member, "member")
    at = _now_iso(now)
    # Include refund-first reversals (member NULL) once the credit they point
    # at has landed for this member; each row still folds exactly once.
    rows = conn.execute(
        "SELECT * FROM entries WHERE member=? OR (type='reversal' AND payment_id IN"
        " (SELECT payment_id FROM entries WHERE member=? AND type='referral_commission'))"
        " ORDER BY CASE WHEN type='reversal' THEN 1 ELSE 0 END, id",
        (member, member)).fetchall()
    commission_by_payment = {
        r["payment_id"]: r["amount_paise"] for r in rows
        if r["type"] == "referral_commission" and r["payment_id"] is not None}
    applied_by_payment: Dict[str, int] = {}
    pending = available = holdback = reversed_total = lifetime_credited = 0
    for r in rows:
        t, amt = r["type"], r["amount_paise"]
        if t in ("referral_commission", "milestone_bonus"):
            lifetime_credited += amt
            part80 = amt * (100 - HOLDBACK_PERCENT) // 100
            part20 = amt - part80
            if at >= r["holdback_at"]:
                available += amt
            elif at >= r["available_at"]:
                available += part80
                holdback += part20
            else:
                pending += amt
        elif t == "reversal":
            magnitude = -amt
            pid = r["payment_id"]
            if pid is not None and pid in commission_by_payment:
                remaining = commission_by_payment[pid] - applied_by_payment.get(pid, 0)
                magnitude = max(0, min(magnitude, remaining))
                applied_by_payment[pid] = applied_by_payment.get(pid, 0) + magnitude
            reversed_total += magnitude
            # A reversal eats the most-liquid bucket first; balances may go
            # negative and that is intentional (recovery before new payout).
            if available >= magnitude:
                available -= magnitude
            else:
                rest = magnitude - available
                available = 0
                take = min(holdback, rest)
                holdback -= take
                rest -= take
                take = min(pending, rest)
                pending -= take
                rest -= take
                if rest:
                    available -= rest     # goes negative: owed back
        elif t in ("payout_reserve", "payout_success", "admin_adjust"):
            available += amt              # reserve/success are negative; adjust is signed
        elif t == "payout_return":
            available += amt
    return {
        "member": member,
        "pending_paise": pending,
        "available_paise": available,
        "holdback_paise": holdback,
        "reversed_paise": reversed_total,
        "lifetime_credited_paise": lifetime_credited,
        "as_of": at,
    }


def list_entries(conn, member: str, limit: int = 100) -> List[Dict]:
    rows = conn.execute(
        "SELECT * FROM entries WHERE member=? ORDER BY id DESC LIMIT ?",
        (member, int(limit))).fetchall()
    return [_row_to_dict(r) for r in rows]


def row_state(row: Dict, now: Optional[datetime] = None) -> str:
    """Time-derived display state for a credit row (pure; for later UI)."""
    if row["type"] not in ("referral_commission", "milestone_bonus"):
        return row["type"].upper()
    at = _now_iso(now)
    if at >= row["holdback_at"]:
        return "AVAILABLE"
    if at >= row["available_at"]:
        return "AVAILABLE_WITH_HOLDBACK"
    return "PENDING"

"""Signed-webhook inbox + single ordered consumer (plan v2.3, build step 4).

Plan rules implemented here:
  * Section 1.2: a commission is created ONLY by a signature-verified
    gateway webhook for a captured payment. Failed/abandoned/refunded
    payments never credit.
  * Section 4: the webhook handler only ENQUEUES; a single consumer mints.
  * Section 5: no request field may carry referrer, amount or count at
    credit time. The mint amount is the referral_rules constant, never the
    event amount; attribution comes from the injected attribute_fn (the
    user-store seam), never from the event payload.

Flow:
  1. receive_razorpay() verifies the HMAC-SHA256 signature over the raw
     body (fail-closed: missing secret, body or signature rejects), parses
     the event, and enqueues capture/refund events into webhook_inbox
     (append-only, UNIQUE (provider, event_id): a replayed delivery is a
     duplicate no-op). It never touches money.
  2. consume_pending() processes enqueued events in receipt order (the
     inbox row id). Captures mint via referral_ledger.post_commission when
     attribute_fn says the payment is an eligible qualifying referral sale;
     refunds reverse via referral_ledger.post_reversal. A refund that
     arrives before its capture is stored refund-first by the ledger and
     applies when the capture lands.

Refund semantics: a counted sale is binary. ANY provider refund event for a
counted payment reverses that commission for its full remaining amount
(post_reversal with no explicit amount once the commission exists; the
current commission constant when the refund arrives first, capped at fold
time by the ledger if the eventual credit is smaller). Partial gateway
refunds are not modelled in v2.3.

Ordering / concurrency: one consumer processes events strictly in receipt
order and advances the consumer_state cursor after each event's own
idempotent ledger transaction. Correctness never depends on consumer
exclusivity: a crashed or raced consumer replays events whose money effects
are duplicates refused by the ledger's unique keys. If two consumers race,
the worst case is duplicate no-ops, never double money.

This module is wiring machinery only. Nothing in production calls it yet:
the route binding and the consumer loop are later build steps, and the
legacy rewards flag in referral.py stays the live guard until step 7.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional

import referral_ledger as RL
import referral_milestones as RM
import referral_rules as RR

PROVIDER_RAZORPAY = "razorpay"

# Only a CAPTURED payment can mint (plan section 1.2). order.paid and
# payment.authorized are deliberately not mint events: authorized money is
# not the merchant's yet, and order.paid duplicates payment.captured.
CAPTURE_EVENTS = frozenset({"payment.captured"})
REFUND_EVENTS = frozenset({"payment.refunded", "refund.created", "refund.processed"})
KNOWN_EVENTS = CAPTURE_EVENTS | REFUND_EVENTS

CONSUMER_FLOW = "referral_webhook"

# Designed consumer skips, append-only (Arena #293 R3): when the consumer
# consumer_skips DDL lives in referral_ledger (SKIP_SCHEMA, part of _SCHEMA)
# so the backup verifier's reference build knows its table and triggers.
SKIP_SCHEMA = RL.SKIP_SCHEMA

# admin_settings key holding the migration baseline (Arena #293 R4): the
# consume cursor position at the moment consumer_skips first existed on
# this DB. The pre-consumer_skips consumer already advanced past captures
# it skipped silently; those ids are reported as INFO by reconciliation,
# never flagged as lost mints. Stamped once (INSERT OR IGNORE).
SKIP_BASELINE_KEY = "consumer_skips_baseline_seq"


def ensure_skip_schema(conn) -> None:
    """Create consumer_skips (idempotent; rides the ledger file) and stamp
    the migration baseline once from the current consume cursor."""
    conn.executescript(SKIP_SCHEMA)
    conn.execute(
        "INSERT OR IGNORE INTO admin_settings (key,value,set_by,set_at)"
        " VALUES (?,?,?,?)",
        (SKIP_BASELINE_KEY, str(_cursor(conn, CONSUMER_FLOW)), "migration",
         RL._now_iso(None)))


def skip_baseline(conn) -> int:
    """The migration baseline seq (0 when never stamped: fresh install,
    nothing exempt)."""
    r = conn.execute("SELECT value FROM admin_settings WHERE key=?",
                     (SKIP_BASELINE_KEY,)).fetchone()
    try:
        return int(r[0]) if r else 0
    except (TypeError, ValueError):
        return 0


class WebhookError(ValueError):
    pass


# How long a capture may be held for its order to turn paid before the
# consumer records an aged skip and moves on (Arena #293 R5: an order that
# never pays - e.g. fulfilment refused an amount mismatch - must not stall
# every later event forever). Reconciliation still flags an aged skip whose
# order is later paid (order_never_paid below).
ORDER_HOLD_GRACE = timedelta(hours=24)
AGED_SKIP_REASON = "order_never_paid"


class OrderNotPaid(Exception):
    """The capture's order exists but is not paid yet (checkout verify or a
    transient webhook fulfillment failure marks it paid later, Arena #293
    R4). Propagates out of consume_pending like BudgetExhausted: the cursor
    HOLDS and the next drain re-evaluates - a permanent skip here is a lost
    mint the reconciliation can never see."""


# ------------------------------------------------------------------ signature

def verify_signature(provider: str, raw_body: bytes, signature: str) -> bool:
    """HMAC-SHA256(raw_body, webhook secret), constant-time compare.
    Fail-closed: unknown provider, missing secret, empty body or empty
    signature all reject. The secret is read per call so key rotation and
    tests never fight a cached value."""
    if provider != PROVIDER_RAZORPAY:
        return False
    secret = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()
    if not secret or not raw_body or not signature:
        return False
    mac = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, str(signature).strip())


# ------------------------------------------------------------------ enqueue

def enqueue(conn, *, provider: str, event_id: str, event_type: str,
            payment_id: Optional[str] = None, refund_id: Optional[str] = None,
            order_id: Optional[str] = None, amount_paise: Optional[int] = None,
            payload: str, now: Optional[datetime] = None) -> Dict:
    """Store one verified event. Idempotent on (provider, event_id): a
    replayed delivery returns the existing row. NEVER mints — the handler
    only enqueues (plan section 4)."""
    provider = RL._check_text(provider, "provider")
    event_id = RL._check_text(event_id, "event_id")
    event_type = RL._check_text(event_type, "event_type")
    if payment_id is not None:
        payment_id = RL._check_text(payment_id, "payment_id")
    if refund_id is not None:
        refund_id = RL._check_text(refund_id, "refund_id")
    if order_id is not None:
        order_id = RL._check_text(order_id, "order_id")
    if amount_paise is not None:
        amount_paise = RL._check_paise(amount_paise)
        if amount_paise < 0:
            raise WebhookError("amount_must_be_positive")
    payload = RL._check_text(payload, "payload")
    at = RL._now_iso(now)

    with RL.writer(conn):
        try:
            conn.execute(
                "INSERT INTO webhook_inbox (provider,event_id,event_type,payment_id,refund_id,"
                " order_id,amount_paise,payload,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (provider, event_id, event_type, payment_id, refund_id,
                 order_id, amount_paise, payload, at))
            conn.execute("COMMIT")
            row = conn.execute("SELECT * FROM webhook_inbox WHERE provider=? AND event_id=?",
                               (provider, event_id)).fetchone()
            return {"created": True, "id": row["id"], "reason": None}
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK")
            row = conn.execute("SELECT * FROM webhook_inbox WHERE provider=? AND event_id=?",
                               (provider, event_id)).fetchone()
            return {"created": False, "id": row["id"] if row else None,
                    "reason": "duplicate"}


def receive_razorpay(conn, *, raw_body: bytes, signature: str, event_id: str,
                     now: Optional[datetime] = None) -> Dict:
    """The route-facing entry: verify, parse, enqueue. Returns a plain dict;
    the route (a later build step) maps it to HTTP. A bad signature or
    unparseable body is NOT enqueued (nothing unverified enters the inbox).
    Unknown-but-verified event types are acknowledged and ignored.
    event_id is the provider delivery id (X-Razorpay-Event-Id header),
    required so redeliveries dedupe."""
    event_id = RL._check_text(event_id, "event_id")
    if not verify_signature(PROVIDER_RAZORPAY, raw_body, signature):
        return {"accepted": False, "reason": "bad_signature"}
    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {"accepted": False, "reason": "bad_payload"}
    if not isinstance(event, dict):
        return {"accepted": False, "reason": "bad_payload"}
    event_type = str(event.get("event", "") or "")
    if event_type not in KNOWN_EVENTS:
        return {"accepted": True, "ignored": True, "reason": "unknown_event"}

    payload = event.get("payload", {}) or {}
    payment_ent = ((payload.get("payment", {}) or {}).get("entity", {}) or {})
    refund_ent = ((payload.get("refund", {}) or {}).get("entity", {}) or {})
    if event_type in CAPTURE_EVENTS:
        payment_id = str(payment_ent.get("id", "") or "")
        order_id = str(payment_ent.get("order_id", "") or "")
        amount = payment_ent.get("amount")
        if not payment_id:
            return {"accepted": False, "reason": "payment_id_missing"}
        r = enqueue(conn, provider=PROVIDER_RAZORPAY, event_id=event_id,
                    event_type=event_type, payment_id=payment_id,
                    order_id=order_id or None,
                    amount_paise=int(amount) if isinstance(amount, int) else None,
                    payload=raw_body.decode("utf-8"), now=now)
    else:
        refund_id = str(refund_ent.get("id", "") or "")
        payment_id = str(refund_ent.get("payment_id", "") or payment_ent.get("id", "") or "")
        if not payment_id:
            return {"accepted": False, "reason": "payment_id_missing"}
        r = enqueue(conn, provider=PROVIDER_RAZORPAY, event_id=event_id,
                    event_type=event_type, payment_id=payment_id,
                    refund_id=refund_id or f"auto:{event_id}",
                    payload=raw_body.decode("utf-8"), now=now)
    return {"accepted": True, "ignored": False, **r}


# ------------------------------------------------------------------ consumer

def _record_skip(conn, row, reason: str, now: Optional[datetime]) -> None:
    """Persist a designed skip (append-only; INSERT OR IGNORE makes consumer
    replays idempotent, matching the cursor/idempotency doctrine)."""
    conn.execute(
        "INSERT OR IGNORE INTO consumer_skips (provider,event_id,payment_id,reason,created_at)"
        " VALUES (?,?,?,?,?)",
        (row["provider"], row["event_id"], str(row["payment_id"] or ""),
         str(reason), RL._now_iso(now)))


def _cursor(conn, flow: str) -> int:
    r = conn.execute("SELECT last_seq FROM consumer_state WHERE flow=?", (flow,)).fetchone()
    return int(r["last_seq"]) if r else 0


def _advance_cursor(conn, flow: str, seq: int) -> None:
    with RL.writer(conn):
        conn.execute(
            "INSERT INTO consumer_state (flow,last_seq) VALUES (?,?)"
            " ON CONFLICT(flow) DO UPDATE SET last_seq=excluded.last_seq",
            (flow, int(seq)))
        conn.execute("COMMIT")


def consume_pending(conn, *, attribute_fn: Callable[[Dict], Optional[Dict]],
                    limit: int = 200, now: Optional[datetime] = None) -> Dict:
    """Single consumer: process enqueued events in receipt order.

    attribute_fn(event) is the user-store seam. It is called ONLY for
    capture events, with {"provider","event_id","payment_id","order_id",
    "amount_paise","payload"(parsed dict)}. It returns None when the payment
    is not an eligible qualifying referral sale (wrong plan, reward-funded,
    not referred, self-referral, ...), else {"referrer","referred",
    "settled_at"}. The mint amount is the referral_rules constant, never
    the event amount.

    A LedgerError from a mint is deterministic bad data: the event is
    recorded in errors and skipped (the queue is not held hostage). Any
    other exception from attribute_fn propagates so a transient user-store
    failure retries on the next run instead of being skipped.
    """
    flow = CONSUMER_FLOW
    ensure_skip_schema(conn)   # idempotent; rides the ledger file
    after = _cursor(conn, flow)
    rows = conn.execute(
        "SELECT * FROM webhook_inbox WHERE id > ? ORDER BY id LIMIT ?",
        (after, int(limit))).fetchall()
    result = {"processed": 0, "minted": 0, "reversed": 0, "skipped": 0,
              "duplicates": 0, "bonuses": 0, "bonus_reversals": 0,
              "errors": [], "last_seq": after}
    for row in rows:
        seq = row["id"]
        try:
            if row["event_type"] in CAPTURE_EVENTS:
                out = attribute_fn({
                    "provider": row["provider"],
                    "event_id": row["event_id"],
                    "payment_id": row["payment_id"],
                    "order_id": row["order_id"],
                    "amount_paise": row["amount_paise"],
                    "payload": json.loads(row["payload"]),
                })
                # The seam may fold the reason away (attr or None) or keep
                # it ((attr, reason)); the skip record wants the reason.
                attr, skip_reason = (out if isinstance(out, tuple) else (out, None))
                if attr is None:
                    if skip_reason == "order_not_paid":
                        # Transient: the verify path (or a webhook retry)
                        # marks the order paid later. Hold the cursor
                        # exactly like BudgetExhausted; a recorded skip
                        # here becomes a lost mint nothing can see (Arena
                        # #293 R4).
                        received = None
                        try:
                            received = datetime.fromisoformat(str(row["received_at"]))
                        except (TypeError, ValueError):
                            pass
                        at = now or datetime.now(timezone.utc)
                        if received is not None and received.tzinfo is not None \
                                and received + ORDER_HOLD_GRACE <= at:
                            # Aged out: record, advance. Later paid =
                            # reconciliation mismatch (never silent).
                            _record_skip(conn, row, AGED_SKIP_REASON, now)
                            result["skipped"] += 1
                            _advance_cursor(conn, flow, seq)
                            result["processed"] += 1
                            result["last_seq"] = seq
                            continue
                        # Clawbacks never wait behind an unpaid order: post
                        # refund reversals past the held row without moving
                        # the cursor (idempotent), then hold.
                        post_pending_reversals(conn, now=now)
                        raise OrderNotPaid(
                            "capture %s held: order %s not paid yet"
                            % (row["event_id"], row["order_id"]))
                    _record_skip(conn, row, skip_reason or "not_eligible", now)
                    result["skipped"] += 1
                else:
                    # Step 8: the milestone engine mints the commission and
                    # any newly-reached achievement in ONE transaction, with
                    # the monthly budget reserved atomically. BudgetExhausted
                    # propagates: the cursor holds and the next delivery
                    # retries (a deliberate budget raise drains the queue).
                    r = RM.mint_with_milestones(
                        conn, provider=row["provider"], payment_id=row["payment_id"],
                        referrer=attr["referrer"], referred=attr["referred"],
                        settled_at=attr["settled_at"], now=now)
                    if r["created"]:
                        result["minted"] += 1
                        result["bonuses"] += len(r["achievements"])
                    elif r["reason"] == "duplicate":
                        result["duplicates"] += 1
                    else:
                        # entitlement_exists / frozen / blocked_recovery:
                        # designed refusals, persisted for reconciliation.
                        _record_skip(conn, row, str(r["reason"]), now)
                        result["skipped"] += 1
            elif row["event_type"] in REFUND_EVENTS:
                # Any provider refund reverses the commission for its full
                # remaining amount; refund-first uses the current constant
                # (the ledger caps applied reversals at the eventual credit).
                comm = conn.execute(
                    "SELECT 1 FROM entries WHERE type='referral_commission' AND payment_id=?",
                    (row["payment_id"],)).fetchone()
                # Step 8: the same transaction reverses every live
                # achievement the lowered count no longer supports and
                # re-evaluates the quality flags.
                r = RM.reverse_with_milestones(
                    conn, refund_id=row["refund_id"], payment_id=row["payment_id"],
                    # Refund-first: size from the CURRENT effective
                    # commission (step 9b lower-only config), exactly as
                    # a fresh mint would mint today; the ledger caps the
                    # applied reversal at the eventual credit.
                    amount_paise=None if comm is not None else RM.effective_amounts(conn, now)["commission_paise"],
                    now=now)
                if r["created"]:
                    result["reversed"] += 1
                    result["bonus_reversals"] += len(r["achievements_reversed"])
                else:
                    result["duplicates"] += 1
        except RL.LedgerError as exc:
            if isinstance(exc, RM.BudgetExhausted):
                raise
            result["errors"].append({"id": seq, "reason": str(exc)})
        _advance_cursor(conn, flow, seq)
        result["processed"] += 1
        result["last_seq"] = seq
    return result


def post_pending_reversals(conn, *, now: Optional[datetime] = None) -> Dict:
    """Post reversals for refund events already in the inbox, WITHOUT
    moving the consume cursor.

    Backs the rewards kill switch in referral_bind.wire_webhook: minting
    pauses while the flag is off, but clawbacks are never flag-gated - a
    refund must always debit (v2.3 step 7b contract; referral.py's
    "clawbacks stay ungated" rule). post_reversal is idempotent on
    reversal:{refund_id}, so when the flag turns back on the drain sees
    duplicates, never a second reversal. A refund that arrives before its
    capture uses the current constant; the ledger caps applied reversals
    at the eventual credit, exactly as consume_pending does.
    """
    after = _cursor(conn, CONSUMER_FLOW)
    rows = conn.execute(
        "SELECT * FROM webhook_inbox WHERE id > ? ORDER BY id",
        (after,)).fetchall()
    result = {"reversed": 0, "duplicates": 0, "errors": []}
    for row in rows:
        if row["event_type"] not in REFUND_EVENTS:
            continue
        try:
            comm = conn.execute(
                "SELECT 1 FROM entries WHERE type='referral_commission' AND payment_id=?",
                (row["payment_id"],)).fetchone()
            # Milestone-aware even while rewards are off (Arena R1 finding):
            # the same transaction reverses unsupported achievements and
            # re-evaluates quality flags. Clawbacks stay ungated.
            r = RM.reverse_with_milestones(
                conn, refund_id=row["refund_id"], payment_id=row["payment_id"],
                amount_paise=None if comm is not None else RM.effective_amounts(conn, now)["commission_paise"],
                now=now)
            if r["created"]:
                result["reversed"] += 1
            else:
                result["duplicates"] += 1
        except RL.LedgerError as exc:
            result["errors"].append({"id": row["id"], "reason": str(exc)})
    return result

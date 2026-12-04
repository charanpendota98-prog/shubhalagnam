"""Step 10: reconciliation (plan v2.3 section 10).

Independent checks over the money DB, each reporting separately; a mismatch
(or a check that cannot even run) freezes ONLY the affected flow:

  captures_vs_orders            mint-side  - inbox events vs site orders
  eligible_vs_entitlements      mint-side  - consumed captures vs entitlement+commission pairs
  milestones_vs_paid_counts     mint-side  - live bonus rows vs count_qualifying thresholds
  ledger_rows                   mint-side  - per-row invariants (deadlines, links, triggers)
  derived_balances              mint-side  - balance fold vs an independent re-aggregation
  payout_rows_absent_while_off  payout-side - no payout rows may exist while payouts are OFF

A mint-side mismatch pauses reward MINTS via the admin kill switch
(admin='reconciliation'); the payout side is already off, so a payout-side
mismatch is recorded and audited without further action. Reconciliation NEVER
clears a freeze: an admin reviews and resumes via the kill switch (the freeze
doctrine: the engine re-arms, never auto-clears).

Row-level, not balance-only (Arena standing note): the refund-first
provisional reversal row (member NULL, payment not yet minted) is legitimate
state, never a mismatch - while the capture can still be in flight it is
PENDING (REFUND_FIRST_GRACE), and it is a mismatch only after that window.
Eligibility is a mint-side test: an existing entitlement+commission pair is
never re-tested against live policy (the world legitimately changes after a
mint); pair identity is checked from the stored pair fields, and a consumed
capture that policy says should have minted is accepted when the consumer
recorded a designed skip (consumer_skips, append-only).
"""
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional

import referral_ledger as RL
import referral_rules as RR
import referral_admin as RAdmin
import referral_milestones as RM
from referral_webhook import CAPTURE_EVENTS, REFUND_EVENTS, CONSUMER_FLOW, SKIP_SCHEMA
import referral_webhook as RW

# The runs-table DDL lives in referral_ledger (part of _SCHEMA) so the
# backup verifier's reference build knows the table and its append-only
# triggers (Arena #293 R4: a run left the money DB carrying triggers the
# reference did not, and restore verification refused it).
SCHEMA = RL.RECONCILE_RUNS_SCHEMA + RL.RECONCILE_ACKS_SCHEMA

MINT_SIDE = ("captures_vs_orders", "eligible_vs_entitlements",
             "milestones_vs_paid_counts", "ledger_rows", "derived_balances")
PAYOUT_SIDE = ("payout_rows_absent_while_off",)

_REQUIRED_TRIGGERS = {
    "entries_no_update", "entries_no_delete",
    "entitlements_no_update", "entitlements_no_delete",
    "webhook_inbox_no_update", "webhook_inbox_no_delete",
    "archived_no_update", "archived_no_delete",
    "consumer_skips_no_update", "consumer_skips_no_delete",
    "reconciliation_runs_no_update", "reconciliation_runs_no_delete",
    "reconcile_acks_no_update", "reconcile_acks_no_delete",
}


# A refund landing before its capture (refund-first) is legitimate state
# while the capture can still be in flight: the checks below treat it as
# PENDING inside this grace, a mismatch only after it (Arena #293 R3).
REFUND_FIRST_GRACE = timedelta(hours=24)


def ensure_schema(conn) -> None:
    """Create the runs table (idempotent; rides the ledger connection). Also
    ensures the consumer skip ledger (referral_webhook owns its DDL and the
    migration baseline) so the checks can read it even before the first
    consume run."""
    conn.executescript(SCHEMA)
    RW.ensure_skip_schema(conn)


def _iso(s) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ checks

def _check_captures_vs_orders(conn, orders: Optional[List[Dict]],
                              now: Optional[datetime] = None) -> Dict:
    """Inbox integrity + provider events vs the site's own order records.
    Refund-first (refund event before its capture) and a paid order whose
    capture webhook is still in flight (the checkout verify path marks the
    order paid from the success redirect, before the delivery lands) are
    PENDING inside REFUND_FIRST_GRACE, mismatches only after it."""
    at = now or datetime.now(timezone.utc)
    mismatches = []
    pending = []
    captures = conn.execute(
        "SELECT * FROM webhook_inbox WHERE event_type IN (%s)" %
        ",".join("?" * len(CAPTURE_EVENTS)),
        tuple(sorted(CAPTURE_EVENTS))).fetchall()
    refunds = conn.execute(
        "SELECT * FROM webhook_inbox WHERE event_type IN (%s)" %
        ",".join("?" * len(REFUND_EVENTS)),
        tuple(sorted(REFUND_EVENTS))).fetchall()
    capture_pids = set()
    for row in captures:
        pid = str(row["payment_id"] or "").strip()
        if not pid:
            mismatches.append({"kind": "capture_missing_payment_id", "inbox_id": row["id"]})
            continue
        capture_pids.add(pid)
        try:
            json.loads(row["payload"])
        except (TypeError, ValueError):
            mismatches.append({"kind": "capture_payload_unparseable", "inbox_id": row["id"]})
    for row in refunds:
        pid = str(row["payment_id"] or "").strip()
        if pid and pid not in capture_pids:
            received = _iso(row["received_at"])
            if received is not None and received.tzinfo is not None \
                    and received + REFUND_FIRST_GRACE > at:
                # refund-first: the capture may still be in flight
                pending.append({"kind": "refund_without_capture", "payment_id": pid,
                                "inbox_id": row["id"], "received_at": row["received_at"]})
                continue
            mismatches.append({"kind": "refund_without_capture", "payment_id": pid,
                               "inbox_id": row["id"]})
    if orders is not None:
        order_pids = set()
        for o in orders:
            for k in ("payment_id", "utr"):
                v = str(o.get(k) or "").strip()
                if v:
                    order_pids.add(v)
        unpaid = {}
        for o in orders:
            if str(o.get("status") or "") in ("created", "claimed"):
                for k in ("payment_id", "utr"):
                    v = str(o.get(k) or "").strip()
                    if v:
                        unpaid[v] = str(o.get("status"))
        for row in captures:
            pid = str(row["payment_id"] or "").strip()
            if pid in unpaid:
                # Held (or aged-skipped) capture whose order never turned
                # paid: visible, never a freeze (Arena #293 R5).
                pending.append({"kind": "capture_order_unpaid", "payment_id": pid,
                                "order_status": unpaid[pid],
                                "received_at": row["received_at"]})
        for pid in sorted(capture_pids):
            if pid not in order_pids:
                mismatches.append({"kind": "capture_unknown_order", "payment_id": pid})
        for o in orders:
            # Only provider-paid orders must show a capture; manual/UTR
            # fulfilments carry no provider payment id and never will.
            pid = str(o.get("payment_id") or "").strip()
            if pid and str(o.get("status") or "") == "paid" and pid not in capture_pids:
                paid_at = _iso(o.get("paid_at"))
                if paid_at is not None:
                    if paid_at.tzinfo is None:
                        # paypro._now() stamps UTC-naive ISO seconds.
                        paid_at = paid_at.replace(tzinfo=timezone.utc)
                    if paid_at + REFUND_FIRST_GRACE > at:
                        # the capture webhook can still be in flight
                        pending.append({"kind": "paid_order_without_capture",
                                        "payment_id": pid, "paid_at": o.get("paid_at")})
                        continue
                mismatches.append({"kind": "paid_order_without_capture", "payment_id": pid})
    # Pending items are VISIBLE (Arena #293 R4): a grace-window race must
    # not report a plain ok - but it never freezes mints (the runner
    # freezes on mismatches/errors only).
    return {"ok": not mismatches and not pending,
            "mismatches": mismatches[:50], "pending": pending[:50]}


def _check_eligible_vs_entitlements(conn, attribute_fn: Optional[Callable],
                                    now: Optional[datetime]) -> Dict:
    """Every consumed capture: attribution-eligible <=> entitlement+commission
    pair exists (they are written in ONE transaction, so a split pair is
    itself a mismatch). Unconsumed rows are pending, never mismatches."""
    if attribute_fn is None:
        return {"ok": False, "error": "attribute_fn not wired", "mismatches": []}
    mismatches = []
    pending = []
    baseline = RW.skip_baseline(conn)
    row = conn.execute(
        "SELECT last_seq FROM consumer_state WHERE flow=?", (CONSUMER_FLOW,)).fetchone()
    cursor = int(row["last_seq"]) if row else 0
    consumed = conn.execute(
        "SELECT * FROM webhook_inbox WHERE event_type IN (%s) AND id <= ? ORDER BY id" %
        ",".join("?" * len(CAPTURE_EVENTS)),
        tuple(sorted(CAPTURE_EVENTS)) + (cursor,)).fetchall()
    for row in consumed:
        pid = str(row["payment_id"] or "").strip()
        ent = conn.execute("SELECT * FROM entitlements WHERE payment_id=?", (pid,)).fetchone()
        comm = conn.execute(
            "SELECT * FROM entries WHERE type='referral_commission' AND payment_id=?",
            (pid,)).fetchone()
        if bool(ent) != bool(comm):
            mismatches.append({"kind": "split_pair", "payment_id": pid,
                               "entitlement": bool(ent), "commission": bool(comm)})
            continue
        if ent and comm:
            # A pair that EXISTS is not enough: it must be the SAME pair
            # (Arena #293 R1 - a misattributed pair passed). The amount is
            # re-derived at the row's own mint day so a later admin lowering
            # (effective next UTC day) never flags older rows.
            pair_diff = {}
            if ent["referrer"] != comm["member"]:
                pair_diff["referrer"] = [ent["referrer"], comm["member"]]
            if ent["referred"] != comm["counterparty"]:
                pair_diff["referred"] = [ent["referred"], comm["counterparty"]]
            if ent["provider"] != comm["provider"]:
                pair_diff["provider"] = [ent["provider"], comm["provider"]]
            if ent["settled_at"] != comm["settled_at"]:
                pair_diff["settled_at"] = [ent["settled_at"], comm["settled_at"]]
            expected_amt = RM.effective_amounts(
                conn, RL._parse_iso(comm["created_at"]))["commission_paise"]
            if comm["amount_paise"] != expected_amt:
                pair_diff["amount_paise"] = [comm["amount_paise"], expected_amt]
            if pair_diff:
                mismatches.append({"kind": "pair_field_drift", "payment_id": pid,
                                   "fields": pair_diff})
            # An existing pair is NEVER re-tested against live policy
            # (Arena #293 R3): eligibility is a mint-side test. The world
            # legitimately changes after a mint - the order is refunded
            # (reversed separately), a ban lands, the referred account is
            # deactivated - and re-running evaluate() here froze mints on
            # healthy ledgers. pair_field_drift above owns pair identity.
            continue
        # No pair: re-evaluating is the only way to tell a lost mint from a
        # designed skip.
        try:
            out = attribute_fn({
                "provider": row["provider"], "event_id": row["event_id"],
                "payment_id": pid, "order_id": row["order_id"],
                "amount_paise": row["amount_paise"],
                "payload": json.loads(row["payload"]),
            })
        except Exception as exc:   # transient store trouble: the check errored
            return {"ok": False, "error": "attribute_fn raised: %s" % str(exc)[:120],
                    "mismatches": mismatches[:50]}
        attr, _reason = (out if isinstance(out, tuple) else (out, None))
        if attr is not None:
            # Policy says this consumed capture should have minted - unless
            # the consumer RECORDED a designed skip for it (frozen /
            # blocked_recovery / policy reason at consume time, #293 R3).
            skip = conn.execute(
                "SELECT 1 FROM consumer_skips WHERE payment_id=? LIMIT 1",
                (pid,)).fetchone()
            aged = conn.execute(
                "SELECT 1 FROM consumer_skips WHERE payment_id=? AND reason=? LIMIT 1",
                (pid, RW.AGED_SKIP_REASON)).fetchone()
            if aged:
                # An aged-out unpaid-order skip whose order is NOW eligible
                # is a lost mint, not a designed skip.
                mismatches.append({"kind": "eligible_without_pair", "payment_id": pid,
                                   "detail": "order paid after the hold grace"})
            elif not skip:
                if row["id"] <= baseline:
                    # Consumed by the pre-consumer_skips consumer: its
                    # designed skips were never recorded (Arena #293 R4).
                    # Surfaced as PENDING (ok False, never a freeze): it
                    # may be a real pre-deploy lost mint the operator must
                    # review/backfill (Arena #293 R5).
                    pending.append({"kind": "pre_baseline_skip_unrecorded",
                                 "payment_id": pid, "inbox_id": row["id"]})
                else:
                    mismatches.append({"kind": "eligible_without_pair", "payment_id": pid})
    # Global 1:1 both directions, independent of the consumed window.
    for row in conn.execute(
            "SELECT e.payment_id FROM entitlements e WHERE NOT EXISTS("
            " SELECT 1 FROM entries c WHERE c.type='referral_commission'"
            " AND c.payment_id=e.payment_id)").fetchall():
        mismatches.append({"kind": "entitlement_without_commission",
                           "payment_id": row["payment_id"]})
    for row in conn.execute(
            "SELECT c.payment_id FROM entries c WHERE c.type='referral_commission'"
            " AND NOT EXISTS(SELECT 1 FROM entitlements e WHERE e.payment_id=c.payment_id)").fetchall():
        mismatches.append({"kind": "commission_without_entitlement",
                           "payment_id": row["payment_id"]})
    return {"ok": not mismatches and not pending, "mismatches": mismatches[:50],
            "pending": pending[:50]}


def _check_milestones_vs_paid_counts(conn) -> Dict:
    """Live (not fully reversed) achievement rows per referrer == exactly the
    table thresholds <= the one count function (plan sections 4 + 10)."""
    mismatches = []
    referrers = sorted(
        {r[0] for r in conn.execute("SELECT DISTINCT referrer FROM entitlements")} |
        {r[0] for r in conn.execute(
            "SELECT DISTINCT member FROM entries WHERE type='milestone_bonus'")})
    for ref in referrers:
        expected = set(RR.achievements_expected(RL.count_qualifying(conn, ref)))
        live = set()
        for row in conn.execute(
                "SELECT DISTINCT achievement_n, generation FROM entries"
                " WHERE type='milestone_bonus' AND member=?", (ref,)).fetchall():
            if not RL._bonus_fully_reversed(conn, ref, row["achievement_n"], row["generation"]):
                live.add(row["achievement_n"])
        if live != expected:
            mismatches.append({"referrer": ref, "expected": sorted(expected),
                               "live": sorted(live)})
    return {"ok": not mismatches, "mismatches": mismatches[:50]}


def _check_ledger_rows(conn, now: Optional[datetime] = None) -> Dict:
    """Per-row invariants + append-only armour. Rows, not balances."""
    at = now or datetime.now(timezone.utc)
    mismatches = []
    pending = []
    for r in conn.execute(
            "SELECT * FROM entries WHERE type='referral_commission'").fetchall():
        settled, avail, hold = _iso(r["settled_at"]), _iso(r["available_at"]), _iso(r["holdback_at"])
        if r["amount_paise"] <= 0:
            mismatches.append({"kind": "commission_nonpositive", "key": r["key"]})
        if not str(r["payment_id"] or "").strip():
            mismatches.append({"kind": "commission_missing_payment", "key": r["key"]})
        if not settled or not avail or not hold \
                or avail != settled + timedelta(days=RL.AVAILABLE_DAYS) \
                or hold != avail + timedelta(days=RL.HOLDBACK_DAYS):
            mismatches.append({"kind": "commission_deadline_drift", "key": r["key"]})
    for r in conn.execute(
            "SELECT * FROM entries WHERE type='milestone_bonus'").fetchall():
        if r["achievement_n"] not in RR.ACHIEVEMENTS_PAISE:
            mismatches.append({"kind": "bonus_unknown_threshold", "key": r["key"]})
        if not r["generation"] or r["generation"] < 1:
            mismatches.append({"kind": "bonus_bad_generation", "key": r["key"]})
        if r["amount_paise"] <= 0:
            mismatches.append({"kind": "bonus_nonpositive", "key": r["key"]})
        # Bonus rows carry the same immutable deadlines as commissions
        # (settled + 30d / +60d): check the arithmetic, not just presence.
        bset, bavail, bhold = _iso(r["settled_at"]), _iso(r["available_at"]), _iso(r["holdback_at"])
        if not bset or not bavail or not bhold \
                or bavail != bset + timedelta(days=RL.AVAILABLE_DAYS) \
                or bhold != bavail + timedelta(days=RL.HOLDBACK_DAYS):
            mismatches.append({"kind": "bonus_deadline_drift", "key": r["key"]})
        expected_bonus = RM.effective_amounts(
            conn, RL._parse_iso(r["created_at"]))["achievements_paise"].get(
                r["achievement_n"], None)
        if expected_bonus is not None and r["amount_paise"] != expected_bonus:
            mismatches.append({"kind": "bonus_amount_drift", "key": r["key"],
                               "amount_paise": r["amount_paise"],
                               "expected_paise": expected_bonus})
    capture_pids = {str(r[0]).strip() for r in conn.execute(
        "SELECT DISTINCT payment_id FROM webhook_inbox WHERE event_type IN (%s)" %
        ",".join("?" * len(CAPTURE_EVENTS)), tuple(sorted(CAPTURE_EVENTS))).fetchall()}
    # Achievement clawbacks carry payment_id NULL by DESIGN
    # (_insert_achievement_reversal_txn): the counterparty is the reversed
    # bonus row's key. A clawback group is exempt only when EVERY row
    # matches the bonus row's member, achievement number and generation
    # AND the group's cumulative reversed total does not exceed the bonus
    # (Arena #293 R4: per-row exemptions let a duplicate clawback debit a
    # member twice).
    clawbacks = {}
    for r in conn.execute("SELECT * FROM entries WHERE type='reversal'").fetchall():
        if r["amount_paise"] >= 0:
            mismatches.append({"kind": "reversal_not_negative", "key": r["key"]})
        pid = str(r["payment_id"] or "").strip()
        if not pid:
            clawbacks.setdefault(str(r["counterparty"] or ""), []).append(r)
            continue
        if pid not in capture_pids:
            # Refund-first: the reversal landed before its capture; PENDING
            # inside the grace window, a mismatch after it (#293 R3).
            created = _iso(r["created_at"])
            if created is not None and created.tzinfo is not None \
                    and created + REFUND_FIRST_GRACE > at:
                pending.append({"kind": "reversal_unknown_capture",
                                "key": r["key"], "payment_id": pid,
                                "created_at": r["created_at"]})
                continue
            mismatches.append({"kind": "reversal_unknown_capture", "key": r["key"],
                               "payment_id": pid})
    for bonus_key, rows in clawbacks.items():
        bonus = conn.execute(
            "SELECT * FROM entries WHERE type='milestone_bonus' AND key=?",
            (bonus_key,)).fetchone()
        if not bonus:
            for r in rows:
                mismatches.append({"kind": "reversal_missing_payment", "key": r["key"]})
            continue
        for r in rows:
            if not (r["member"] == bonus["member"]
                    and r["achievement_n"] == bonus["achievement_n"]
                    and r["generation"] == bonus["generation"]):
                mismatches.append({"kind": "reversal_missing_payment",
                                   "key": r["key"]})
        total = sum(-int(r["amount_paise"]) for r in rows)
        if total > int(bonus["amount_paise"]):
            mismatches.append({"kind": "clawback_over_reversal",
                               "bonus_key": bonus_key,
                               "reversed_paise": total,
                               "bonus_paise": int(bonus["amount_paise"]),
                               "rows": [r["key"] for r in rows]})
    triggers = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()}
    for t in sorted(_REQUIRED_TRIGGERS - triggers):
        mismatches.append({"kind": "append_only_trigger_missing", "trigger": t})
    return {"ok": not mismatches and not pending,
            "mismatches": mismatches[:50], "pending": pending[:50]}


def _expected_balance(conn, member: str, at: str) -> Dict:
    """Second implementation of the fold (reconciliation, not the fold itself).

    The merged fold DEFINES the bucket semantics — including that admin /
    payout debits may push `available` negative (recovery owed back), and
    that each reversal row then clamps available at 0 and eats the remainder
    from holdback, then pending, then available again. An aggregated
    re-aggregation cannot reproduce that: min() over a negative available
    un-applies the debit (Arena #293 R1: pending 10,000 with a −2,500 debit
    recomputed to 7,500/0). So this mirrors the fold ROW BY ROW in its exact
    order — an independent transcription, so row drift (tampered, missing or
    re-ordered rows) still diverges and freezes. It intentionally shares
    HOLDBACK_PERCENT with the fold: a shared RULE change is a deploy event,
    not ledger drift."""
    rows = conn.execute(
        "SELECT * FROM entries WHERE member=? OR (type='reversal' AND payment_id IN"
        " (SELECT payment_id FROM entries WHERE member=? AND type='referral_commission'))"
        " ORDER BY CASE WHEN type='reversal' THEN 1 ELSE 0 END, id",
        (member, member)).fetchall()
    comm = {r["payment_id"]: r["amount_paise"] for r in rows
            if r["type"] == "referral_commission" and r["payment_id"] is not None}
    applied: Dict[str, int] = {}
    pending = available = holdback = 0
    for r in rows:
        t, amt = r["type"], r["amount_paise"]
        if t in ("referral_commission", "milestone_bonus"):
            part80 = amt * (100 - RL.HOLDBACK_PERCENT) // 100
            if at >= r["holdback_at"]:
                available += amt
            elif at >= r["available_at"]:
                available += part80
                holdback += amt - part80
            else:
                pending += amt
        elif t == "reversal":
            mag = -amt
            pid = r["payment_id"]
            if pid is not None and pid in comm:
                mag = max(0, min(mag, comm[pid] - applied.get(pid, 0)))
                applied[pid] = applied.get(pid, 0) + mag
            if available >= mag:
                available -= mag
            else:
                rest = mag - available
                available = 0
                take = min(holdback, rest); holdback -= take; rest -= take
                take = min(pending, rest); pending -= take; rest -= take
                if rest:
                    available -= rest   # negative is intentional (owed back)
        elif t in ("payout_reserve", "payout_success", "admin_adjust", "payout_return"):
            available += amt
    return {"pending_paise": pending, "available_paise": available,
            "holdback_paise": holdback}


def _check_derived_balances(conn, now: Optional[datetime]) -> Dict:
    """The production fold vs the independent re-aggregation, per member."""
    at = RL._now_iso(now)
    members = sorted({r[0] for r in conn.execute(
        "SELECT DISTINCT member FROM entries WHERE member IS NOT NULL").fetchall()})
    mismatches = []
    for m in members:
        got = RL.balance_paise(conn, m, now=now)
        exp = _expected_balance(conn, m, at)
        for k in ("pending_paise", "available_paise", "holdback_paise"):
            if got[k] != exp[k]:
                mismatches.append({"member": m, "bucket": k,
                                   "fold": got[k], "recomputed": exp[k]})
    return {"ok": not mismatches, "mismatches": mismatches[:50]}


def _check_payout_rows_absent_while_off(conn) -> Dict:
    """Payouts are OFF (gateway approval + owner go pending): no payout rows
    may exist at all. Step 12 replaces this with reserve-vs-provider checks."""
    n = conn.execute(
        "SELECT COUNT(*) FROM entries WHERE type IN"
        " ('payout_reserve','payout_success','payout_return')").fetchone()[0]
    mismatches = [{"kind": "payout_rows_while_off", "count": n}] if n else []
    return {"ok": not mismatches, "mismatches": mismatches}


# ------------------------------------------------------------------ runner

# Pending kinds an operator may acknowledge. Mismatches and freezes are never
# ackable: an ack only relabels a PENDING item (Arena #293 note b).
ACKABLE_KINDS = ("capture_order_unpaid", "pre_baseline_skip_unrecorded")


def acknowledge_pending(conn, *, kind: str, payment_id: str, admin: str,
                        note: str = "", attribute_fn: Optional[Callable] = None,
                        orders: Optional[List[Dict]] = None,
                        now: Optional[datetime] = None) -> Dict:
    """Append one acknowledgement. Idempotent per (kind, payment_id). The item
    must be PENDING right now (re-derived from the live checks, acks not
    applied): an ack for a non-pending item is refused, so it can never
    pre-ack an item that turns pending later (Arena #301 R1)."""
    ensure_schema(conn)
    if kind not in ACKABLE_KINDS:
        return {"ok": False, "reason": "not_ackable"}
    pid = payment_id.strip() if isinstance(payment_id, str) else ""
    if not pid or len(pid) > 128:
        return {"ok": False, "reason": "bad_payment_id"}
    if conn.execute("SELECT 1 FROM webhook_inbox WHERE payment_id=? LIMIT 1",
                    (pid,)).fetchone() is None:
        return {"ok": False, "reason": "no_capture_event"}
    if kind == "capture_order_unpaid":
        live = _check_captures_vs_orders(conn, orders, now)
    else:
        live = _check_eligible_vs_entitlements(conn, attribute_fn, now)
    if not any(i.get("kind") == kind and i.get("payment_id") == pid
               for i in (live.get("pending") or [])):
        return {"ok": False, "reason": "not_pending"}
    note = (note or "").strip()[:300] if isinstance(note, str) else ""
    with RL.writer(conn):
        try:
            cur = conn.execute(
                "INSERT OR IGNORE INTO reconcile_acks (kind,payment_id,acked_by,note,at)"
                " VALUES (?,?,?,?,?)", (kind, pid, admin, note, RL._now_iso(now)))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return {"ok": True, "reason": "acked" if cur.rowcount else "already_acked"}


def _apply_acks(conn, res: Dict) -> Dict:
    """Move acked PENDING items to an 'acked' list; ok is recomputed. Mismatches
    are never touched."""
    pend = res.get("pending") or []
    if not pend:
        return res
    acked = {(r["kind"], r["payment_id"]) for r in conn.execute(
        "SELECT kind, payment_id FROM reconcile_acks").fetchall()}
    keep, done = [], []
    for it in pend:
        (done if (it.get("kind"), it.get("payment_id")) in acked
         and it.get("kind") in ACKABLE_KINDS else keep).append(it)
    if not done:
        return res
    out = dict(res)
    out["pending"] = keep
    out["acked"] = done[:50]
    out["ok"] = not out.get("mismatches") and not keep and not out.get("error")
    return out


def run_reconciliation(conn, *, attribute_fn: Optional[Callable] = None,
                       orders: Optional[List[Dict]] = None,
                       now: Optional[datetime] = None) -> Dict:
    """Run every check, persist the run (append-only), freeze the affected
    flow on failure. Never clears an existing freeze."""
    ensure_schema(conn)
    at = RL._now_iso(now)
    run_id = "recon_%s_%s" % (datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
                              uuid.uuid4().hex[:8])
    checks = {
        "captures_vs_orders": _apply_acks(conn, _check_captures_vs_orders(conn, orders, now)),
        "eligible_vs_entitlements": _apply_acks(
            conn, _check_eligible_vs_entitlements(conn, attribute_fn, now)),
        "milestones_vs_paid_counts": _check_milestones_vs_paid_counts(conn),
        "ledger_rows": _check_ledger_rows(conn, now),
        "derived_balances": _check_derived_balances(conn, now),
        "payout_rows_absent_while_off": _check_payout_rows_absent_while_off(conn),
    }
    # Freeze on real failures only: a mismatch or a check error. A check
    # reporting only grace-window PENDING items (ok False, no mismatches)
    # never freezes mints (Arena #293 R4).
    mint_fail = any((checks[name].get("mismatches") or checks[name].get("error"))
                    for name in MINT_SIDE)
    froze = False
    with RL.writer(conn):
        try:
            for name, res in checks.items():
                conn.execute(
                    "INSERT INTO reconciliation_runs (run_id,check_name,ok,detail,at)"
                    " VALUES (?,?,?,?,?)",
                    (run_id, name, 1 if res["ok"] else 0,
                     json.dumps({k: v for k, v in res.items() if k != "ok"},
                                ensure_ascii=False), at))
            if mint_fail:
                # The freeze lands in the SAME transaction as the run record
                # (Arena #293 R1: a failure between the two left a failed run
                # with no freeze). An existing freeze keeps its original
                # set_by: the kill switch re-arms admin-clear only, and an
                # owner freeze must never be rewritten as 'reconciliation'.
                existing = conn.execute(
                    "SELECT value FROM admin_settings WHERE key=?",
                    (RAdmin.REWARDS_KILL_KEY,)).fetchone()
                if not (existing and existing["value"] == "1"):
                    conn.execute(
                        "INSERT INTO admin_settings (key,value,set_by,set_at)"
                        " VALUES (?,?,?,?)"
                        " ON CONFLICT(key) DO UPDATE SET value=excluded.value,"
                        " set_by=excluded.set_by, set_at=excluded.set_at",
                        (RAdmin.REWARDS_KILL_KEY, "1", "reconciliation", at))
                froze = True
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return {"run_id": run_id, "at": at, "ok": all(c["ok"] for c in checks.values()),
            "froze_mints": froze, "checks": checks}


def latest_run(conn) -> Dict:
    """The most recent persisted run as {run_id, at, ok, checks}."""
    ensure_schema(conn)
    row = conn.execute(
        "SELECT run_id, at FROM reconciliation_runs ORDER BY at DESC, run_id DESC LIMIT 1"
    ).fetchone()
    if row is None:
        # No run yet: the state is UNKNOWN, not healthy (Arena #293 R1 -
        # ok:true here would tell the console a never-checked ledger is fine).
        return {"run_id": None, "at": None, "ok": None, "checks": {}}
    checks = {}
    for r in conn.execute(
            "SELECT check_name, ok, detail FROM reconciliation_runs WHERE run_id=?",
            (row["run_id"],)).fetchall():
        detail = json.loads(r["detail"])
        checks[r["check_name"]] = {"ok": bool(r["ok"]), **detail}
    return {"run_id": row["run_id"], "at": row["at"],
            "ok": all(c["ok"] for c in checks.values()), "checks": checks}

"""Milestone engine (plan v2.3 build step 8).

The webhook consumer's money moves, one BEGIN IMMEDIATE transaction each:

* mint_with_milestones: commission + newly-reached achievement bonuses in
  the SAME transaction, with the monthly budget reserved atomically in
  that transaction (the inserted rows ARE the reservation). When the
  budget is used up nothing is written: no credit and no pending line.
* reverse_with_milestones: payment reversal + full reversal of every live
  achievement the lowered count no longer supports, in the SAME
  transaction. Re-earn is a new generation row when the count recovers.
* Refund-rate freeze and early-cohort review flags (member_flags table):
  a referrer whose last LAST_N_SALES sales hit REFUND_RATE_FREEZE refunds
  is frozen (no new credits) until the rate falls back below the
  threshold; 2 refunds inside the first EARLY_COHORT_SALES sales records a
  review flag (step 9 surfaces the admin queue; review never auto-blocks).
* A negative wallet blocks new credits until recovered (plan section 4);
  that state is derived from the fold, never stored.

Budget: MONTHLY_BUDGET_PAISE per UTC month over commission + milestone
bonus rows. A mint that would exceed it raises BudgetExhausted; the
consumer treats that like a transient store failure (cursor held, retried
on the next delivery) so a deliberate budget raise drains the queue.

This module decides nothing about eligibility (attribute_fn already ran)
and never touches the payout path.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional

import referral_ledger as RL
import referral_rules as RR

FLAG_FREEZE_REFUND_RATE = "freeze_refund_rate"
FLAG_REVIEW_EARLY_COHORT = "review_early_cohort"


class BudgetExhausted(RL.LedgerError):
    """The monthly reward budget cannot cover this credit; hold the event."""


# ---- flags (mutable processing state, not money) ----

def set_flag(conn, member: str, flag: str, *, note: str = "",
             now: Optional[datetime] = None) -> None:
    at = RL._now_iso(now)
    # Re-arm a previously-cleared flag (cleared_at back to NULL); an active
    # flag keeps its original created_at.
    conn.execute(
        "INSERT INTO member_flags (member,flag,note,created_at) VALUES (?,?,?,?)"
        " ON CONFLICT(member,flag) DO UPDATE SET cleared_at=NULL, note=excluded.note",
        (member, flag, (note or "")[:200], at))


def clear_flag(conn, member: str, flag: str, *, now: Optional[datetime] = None) -> None:
    conn.execute(
        "UPDATE member_flags SET cleared_at=? WHERE member=? AND flag=?"
        " AND cleared_at IS NULL",
        (RL._now_iso(now), member, flag))


def active_flags(conn, member: str) -> List[str]:
    rows = conn.execute(
        "SELECT flag FROM member_flags WHERE member=? AND cleared_at IS NULL",
        (member,)).fetchall()
    return sorted(r["flag"] for r in rows)


def is_frozen(conn, member: str) -> bool:
    return FLAG_FREEZE_REFUND_RATE in active_flags(conn, member)


# ---- budget ----

def month_key(now: Optional[datetime] = None) -> str:
    return RL._now_iso(now)[:7]   # UTC "YYYY-MM" from the entry clock


def day_key(now: Optional[datetime] = None) -> str:
    return RL._now_iso(now)[:10]  # UTC "YYYY-MM-DD" from the entry clock


def month_usage_paise(conn, month: str) -> int:
    """Reserved (minted) reward money in one UTC month: commissions and
    milestone bonuses. The rows themselves are the reservation."""
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_paise),0) AS s FROM entries"
        " WHERE type IN ('referral_commission','milestone_bonus')"
        " AND substr(created_at,1,7) = ?",
        (month,)).fetchone()
    return int(row["s"])


def day_usage_paise(conn, day: str) -> int:
    """Minted reward money in one UTC day (commissions + bonuses): the
    site-wide daily mint cap."""
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_paise),0) AS s FROM entries"
        " WHERE type IN ('referral_commission','milestone_bonus')"
        " AND substr(created_at,1,10) = ?",
        (day,)).fetchone()
    return int(row["s"])


def effective_amounts(conn, now: Optional[datetime] = None) -> Dict:
    """Commission + achievement amounts effective on this UTC day (step 9b).

    Admin config (admin_config) is LOWER-ONLY against the code hard caps
    and applies from the NEXT UTC day; unset keys use the code constants.
    Past ledger rows are never rewritten - this only shapes NEW mints,
    and a refund-first reversal sized from "the current constant" reads
    the same effective value. NOTE (Arena R1): a refund-first reversal row
    written before an amount was lowered keeps its original magnitude; the
    balance fold caps applied reversals at the eventual credit, so
    balances stay correct and only the ROW amount can look stale to
    reconciliation (step 10 reconciles rows, not just balances).
    """
    day = day_key(now)
    commission = RR.COMMISSION_PER_PAID_REFERRAL_PAISE
    achievements = dict(RR.ACHIEVEMENTS_PAISE)
    rows = conn.execute(
        "SELECT key, value_paise FROM admin_config WHERE effective_day<=?"
        " ORDER BY effective_day", (day,)).fetchall()
    for r in rows:
        if r["key"] == "commission_paise":
            commission = int(r["value_paise"])
        elif r["key"].startswith("achievement:"):
            n = int(r["key"].split(":", 1)[1])
            if n in achievements:
                achievements[n] = int(r["value_paise"])
    return {"commission_paise": commission, "achievements_paise": achievements}


def budget_remaining_paise(conn, now: Optional[datetime] = None,
                           cap: Optional[int] = None) -> int:
    if cap is None:
        cap = RR.MONTHLY_BUDGET_PAISE   # read at call time, not def time
    return cap - month_usage_paise(conn, month_key(now))


def daily_remaining_paise(conn, now: Optional[datetime] = None,
                          cap: Optional[int] = None) -> int:
    if cap is None:
        cap = RR.DAILY_MINT_CAP_PAISE   # read at call time, not def time
    return cap - day_usage_paise(conn, day_key(now))


# ---- refund-rate / early-cohort evaluation ----

def _sales_and_refunds(conn, referrer: str) -> List[Dict]:
    """The referrer's qualifying sales oldest-first with a reversed flag:
    a sale counts as reversed when its reversals reach its commission."""
    rows = conn.execute(
        "SELECT e.payment_id, e.settled_at FROM entitlements e"
        " WHERE e.referrer=? ORDER BY e.settled_at, e.rowid",
        (referrer,)).fetchall()
    out = []
    for r in rows:
        comm = conn.execute(
            "SELECT amount_paise FROM entries WHERE type='referral_commission'"
            " AND payment_id=?", (r["payment_id"],)).fetchone()
        if comm is None:
            continue
        rev = conn.execute(
            "SELECT COALESCE(SUM(-amount_paise),0) AS rev FROM entries"
            " WHERE type='reversal' AND payment_id=?", (r["payment_id"],)).fetchone()["rev"]
        out.append({"payment_id": r["payment_id"], "reversed": rev >= comm["amount_paise"]})
    return out


def evaluate_quality_flags(conn, referrer: str, *, now: Optional[datetime] = None) -> Dict:
    """Recompute the refund-rate freeze and early-cohort review flags from
    the ledger. The freeze SETS when the rate reaches the threshold; it is
    lifted by admin action (step 9 surface, clear_flag), never by the
    engine itself: the rate can only dilute through new clean sales, and
    those cannot be minted while the freeze blocks credits, so an
    engine-side auto-clear would be unreachable in normal operation
    (Arena R1 finding). The review flag is recorded once and stays for
    the step-9 admin queue (review, not confiscation)."""
    sales = _sales_and_refunds(conn, referrer)
    result = {"freeze_set": False, "review_set": False}
    # Early cohort: 2 refunds within the first 10 sales -> review flag.
    early = sales[:RR.EARLY_COHORT_SALES]
    if sum(1 for s in early if s["reversed"]) >= RR.EARLY_COHORT_REFUND_REVIEW_COUNT:
        if FLAG_REVIEW_EARLY_COHORT not in active_flags(conn, referrer):
            set_flag(conn, referrer, FLAG_REVIEW_EARLY_COHORT,
                     note="2+ refunds inside first %d sales" % RR.EARLY_COHORT_SALES, now=now)
            result["review_set"] = True
    # Refund-rate freeze over the last N sales (only once there ARE N).
    recent = sales[-RR.LAST_N_SALES:]
    if len(recent) >= RR.LAST_N_SALES:
        rate = sum(1 for s in recent if s["reversed"]) / float(len(recent))
        if rate >= RR.REFUND_RATE_FREEZE and not is_frozen(conn, referrer):
            set_flag(conn, referrer, FLAG_FREEZE_REFUND_RATE,
                     note="refund rate %.2f over last %d sales" % (rate, len(recent)), now=now)
            result["freeze_set"] = True
    return result


# ---- the engine ----

def mint_with_milestones(conn, *, provider: str, payment_id: str,
                         referrer: str, referred: str, settled_at,
                         now: Optional[datetime] = None, meta: str = "{}") -> Dict:
    """Commission + newly-reached achievements + budget, ONE transaction.

    Returns {"created", "key", "reason", "achievements": [...], "count"}.
    Duplicates and entitlement collisions return created=False with the
    reason, exactly like post_commission. A mint that would push the UTC
    month over MONTHLY_BUDGET_PAISE writes NOTHING and raises
    BudgetExhausted (the consumer holds the event for a later retry).
    A frozen referrer (refund-rate) or a negative wallet blocks the credit
    entirely: created=False, reason "frozen" / "blocked_recovery".
    """
    provider = RL._check_text(provider, "provider")
    payment_id = RL._check_text(payment_id, "payment_id")
    referrer = RL._check_text(referrer, "referrer")
    referred = RL._check_text(referred, "referred")
    settled = RL._now_iso(RL._parse_iso(settled_at))
    at = RL._now_iso(now)
    key = RL.commission_key(provider, payment_id)

    with RL.writer(conn):
        try:
            # Effective amounts are resolved INSIDE the writer transaction
            # (step 9b): the check-then-insert stays atomic, and admin
            # lower-only overrides apply to new mints from their effective
            # UTC day without rewriting past rows.
            amounts = effective_amounts(conn, RL._parse_iso(at))
            amount_paise = amounts["commission_paise"]
            achievements_paise = amounts["achievements_paise"]
            # Duplicate / entitlement answers first so replays stay cheap
            # and truthful, then the freeze / recovery gates: a
            # refund-rate-frozen referrer and a negative wallet get no new
            # credits (plan sections 4 and 6).
            existing = RL.get_by_key(conn, key)
            if existing is not None:
                conn.execute("COMMIT")
                return {"created": False, "key": key, "reason": "duplicate",
                        "row": existing, "achievements": [],
                        "count": RL.count_qualifying(conn, referrer)}
            ent = conn.execute("SELECT 1 FROM entitlements WHERE referred=?",
                               (referred,)).fetchone()
            if ent is not None:
                conn.execute("COMMIT")
                return {"created": False, "key": key, "reason": "entitlement_exists",
                        "achievements": [],
                        "count": RL.count_qualifying(conn, referrer)}
            if is_frozen(conn, referrer):
                conn.execute("COMMIT")
                return {"created": False, "key": key, "reason": "frozen",
                        "achievements": [],
                        "count": RL.count_qualifying(conn, referrer)}
            if RL.balance_paise(conn, referrer, now=now)["available_paise"] < 0:
                conn.execute("COMMIT")
                return {"created": False, "key": key, "reason": "blocked_recovery",
                        "achievements": [],
                        "count": RL.count_qualifying(conn, referrer)}
            # Budget: the commission plus every newly-due achievement must
            # fit inside the remaining daily + monthly reservations,
            # checked BEFORE the insert so the uncommitted rows are not
            # double-counted, and anchored to `at` - the very timestamp the
            # rows will carry - so a UTC rollover during the writer-lock
            # wait cannot split the check from the charge (Arena R1).
            # A refund-first payment whose existing reversals already cover
            # the full commission never qualifies (Arena R2): it must not
            # inflate the projected count or reserve a bonus it cannot earn.
            prior_reversed = conn.execute(
                "SELECT COALESCE(SUM(-amount_paise),0) AS rev FROM entries"
                " WHERE type='reversal' AND payment_id=?", (payment_id,)).fetchone()["rev"]
            will_qualify = prior_reversed < amount_paise
            count_after = RL.count_qualifying(conn, referrer) + (1 if will_qualify else 0)
            due = [n for n in sorted(achievements_paise) if n <= count_after]
            new_ns = []
            for n in due:
                row = conn.execute(
                    "SELECT MAX(generation) AS g FROM entries"
                    " WHERE type='milestone_bonus' AND member=? AND achievement_n=?",
                    (referrer, n)).fetchone()
                if row["g"] is None or RL._bonus_fully_reversed(conn, referrer, n, row["g"]):
                    new_ns.append(n)
            total = amount_paise + sum(achievements_paise[n] for n in new_ns)
            at_dt = RL._parse_iso(at)
            if total > daily_remaining_paise(conn, at_dt):
                conn.execute("ROLLBACK")
                raise BudgetExhausted(
                    "daily mint cap exhausted: need %d, left %d (drains next day)"
                    % (total, daily_remaining_paise(conn, at_dt)))
            if total > budget_remaining_paise(conn, at_dt):
                conn.execute("ROLLBACK")
                raise BudgetExhausted(
                    "monthly budget exhausted: need %d, left %d"
                    % (total, budget_remaining_paise(conn, at_dt)))
            res = RL._insert_commission_txn(
                conn, key=key, provider=provider, payment_id=payment_id,
                referrer=referrer, referred=referred, amount_paise=amount_paise,
                settled=settled, at=at, meta=meta)
            res["achievements"] = []
            if not res["created"]:
                conn.execute("COMMIT")
                res["count"] = RL.count_qualifying(conn, referrer)
                return res
            minted = []
            for n in new_ns:
                ach = RL._insert_achievement_txn(
                    conn, referrer=referrer, n=n,
                    amount_paise=achievements_paise[n],
                    settled=settled, at=at,
                    meta=json.dumps({"trigger_payment_id": payment_id}))
                if ach["created"]:
                    minted.append({"n": n, "key": ach["key"],
                                   "amount_paise": ach["amount_paise"],
                                   "generation": ach["generation"]})
            # Refund-first: if reversals for this payment already exist,
            # the sale just became attributable - re-evaluate the quality
            # flags so a threshold crossing is not missed (Arena R1).
            if conn.execute("SELECT 1 FROM entries WHERE type='reversal' AND payment_id=?",
                            (payment_id,)).fetchone() is not None:
                evaluate_quality_flags(conn, referrer, now=now)
            conn.execute("COMMIT")
            res["achievements"] = minted
            res["count"] = RL.count_qualifying(conn, referrer)
            return res
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK")
            # Only a collision on the very key we tried to insert is a
            # duplicate; any other constraint failure is a real error and
            # must propagate so the consumer holds the cursor (Arena R1).
            row = RL.get_by_key(conn, key)
            if row is None:
                raise
            return {"created": False, "key": key, "reason": "duplicate",
                    "row": row, "achievements": [],
                    "count": RL.count_qualifying(conn, referrer)}


def reverse_with_milestones(conn, *, refund_id: str, payment_id: str,
                            amount_paise: Optional[int] = None,
                            now: Optional[datetime] = None, meta: str = "{}") -> Dict:
    """Payment reversal + achievement reversals it forces, ONE transaction.

    Returns {"created", "key", "reason", "achievements_reversed": [...],
    "flags": {...}}. After the reversal lands, every live achievement whose
    threshold the count no longer supports is reversed in full. Quality
    flags (refund-rate freeze, early-cohort review) are re-evaluated in the
    same transaction.
    """
    refund_id = RL._check_text(refund_id, "refund_id")
    payment_id = RL._check_text(payment_id, "payment_id")
    if amount_paise is not None:
        amount_paise = RL._check_paise(amount_paise)
        if amount_paise < 0:
            raise RL.LedgerError("reversal_amount_must_be_positive")
    at = RL._now_iso(now)
    key = RL.reversal_key(refund_id)

    with RL.writer(conn):
        try:
            res = RL._insert_reversal_txn(
                conn, key=key, refund_id=refund_id, payment_id=payment_id,
                amount_paise=amount_paise, at=at, meta=meta)
            res["achievements_reversed"] = []
            res["flags"] = {"freeze_set": False, "review_set": False}
            if not res["created"]:
                conn.execute("COMMIT")
                return res
            member_row = RL.get_by_key(conn, key)
            member = member_row["member"]
            if member is not None:
                count = RL.count_qualifying(conn, member)
                reversed_ach = []
                # Highest threshold first: each insert re-checks the count.
                for n in sorted(RR.ACHIEVEMENTS_PAISE, reverse=True):
                    if count >= n:
                        continue
                    rev = RL._insert_achievement_reversal_txn(
                        conn, referrer=member, n=n, refund_id=refund_id, at=at,
                        meta=json.dumps({"trigger_refund_id": refund_id}))
                    if rev["created"]:
                        reversed_ach.append({"n": n, "key": rev["key"]})
                res["achievements_reversed"] = reversed_ach
                res["flags"] = evaluate_quality_flags(conn, member, now=now)
            conn.execute("COMMIT")
            return res
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK")
            # Only a collision on the very key we tried to insert is a
            # duplicate; any other constraint failure is a real error and
            # must propagate so the consumer holds the cursor (Arena R1).
            row = RL.get_by_key(conn, key)
            if row is None:
                raise
            return {"created": False, "key": key, "reason": "duplicate",
                    "row": row, "achievements_reversed": [],
                    "flags": {"freeze_set": False, "review_set": False}}

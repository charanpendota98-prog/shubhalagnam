"""Step 12a: operator backfill for a capture the consumer aged out.

Arena #293 (non-blocking note): an unpaid manual/UTR order that is verified
more than ORDER_HOLD_GRACE after its capture is skipped as 'order_never_paid'
and its late payment then freezes mints (eligible_without_pair). Nothing could
mint the lost commission. This module is that route's engine.

Doctrine (the freeze doctrine, unchanged):
  * one payment at a time, owner-triggered, audited by the caller;
  * the ordinary mint path (RM.mint_with_milestones) does the work, so the
    monthly budget, referrer freeze and negative-wallet rules all apply and a
    replay is a no-op duplicate;
  * eligibility is re-evaluated NOW through the attribution seam: a capture
    that is no longer eligible is never minted;
  * only two shapes are backfillable: an aged order_never_paid skip, or a
    pre-baseline capture with no recorded skip (the other pending shape from
    reconciliation). A capture with any other recorded skip was a designed
    skip and is refused;
  * a freeze set by the owner is honoured: backfill runs only when rewards
    are live or the freeze was set by reconciliation itself (the very latch
    this resolves). It NEVER clears a freeze: an admin resumes via the kill
    switch after a clean reconciliation.
"""
import json
from datetime import datetime
from typing import Callable, Dict, Optional

import referral_ledger as RL
import referral_admin as RAdmin
import referral_milestones as RM
import referral_webhook as RW

RECONCILIATION_ACTOR = "reconciliation"


def _refuse(reason: str, **extra) -> Dict:
    return {"ok": False, "minted": False, "reason": reason, **extra}


def backfill_aged_capture(conn, *, payment_id: str, attribute_fn: Callable,
                          now: Optional[datetime] = None) -> Dict:
    pid = str(payment_id or "").strip()
    if not pid or len(pid) > 128:
        return _refuse("bad_payment_id")
    RW.ensure_skip_schema(conn)

    kill = conn.execute("SELECT value, set_by FROM admin_settings WHERE key=?",
                        (RAdmin.REWARDS_KILL_KEY,)).fetchone()
    if kill and kill["value"] == "1" and kill["set_by"] != RECONCILIATION_ACTOR:
        return _refuse("owner_freeze_active")

    inbox = conn.execute(
        "SELECT * FROM webhook_inbox WHERE payment_id=? AND event_type IN (%s)"
        " ORDER BY id DESC LIMIT 1" % ",".join("?" * len(RW.CAPTURE_EVENTS)),
        (pid,) + tuple(sorted(RW.CAPTURE_EVENTS))).fetchone()
    if inbox is None:
        return _refuse("no_capture_event")

    cursor_row = conn.execute("SELECT last_seq FROM consumer_state WHERE flow=?",
                              (RW.CONSUMER_FLOW,)).fetchone()
    if inbox["id"] > (int(cursor_row["last_seq"]) if cursor_row else 0):
        return _refuse("capture_not_consumed")   # the ordinary consumer owns it

    if conn.execute("SELECT 1 FROM entitlements WHERE payment_id=?", (pid,)).fetchone() \
            or conn.execute("SELECT 1 FROM entries WHERE type='referral_commission'"
                            " AND payment_id=?", (pid,)).fetchone():
        return _refuse("already_minted")

    skips = [r["reason"] for r in conn.execute(
        "SELECT reason FROM consumer_skips WHERE payment_id=?", (pid,)).fetchall()]
    aged = RW.AGED_SKIP_REASON in skips
    pre_baseline = (not skips) and inbox["id"] <= RW.skip_baseline(conn)
    if not (aged or pre_baseline):
        return _refuse("not_backfillable", skip_reasons=skips)

    out = attribute_fn({
        "provider": inbox["provider"], "event_id": inbox["event_id"],
        "payment_id": pid, "order_id": inbox["order_id"],
        "amount_paise": inbox["amount_paise"],
        "payload": json.loads(inbox["payload"]),
    })
    attr, why = (out if isinstance(out, tuple) else (out, None))
    if attr is None:
        return _refuse("not_eligible", detail=why)

    try:
        r = RM.mint_with_milestones(
            conn, provider=inbox["provider"], payment_id=pid,
            referrer=attr["referrer"], referred=attr["referred"],
            settled_at=attr["settled_at"], now=now)
    except RM.BudgetExhausted:
        return _refuse("budget_exhausted")
    except RL.LedgerError as exc:
        return _refuse("ledger_rejected", detail=str(exc)[:120])
    if not r["created"]:
        return _refuse(str(r["reason"]), detail="mint_not_created")
    return {"ok": True, "minted": True, "reason": "backfilled",
            "payment_id": pid, "bonuses": len(r["achievements"]),
            "shape": "aged_skip" if aged else "pre_baseline"}

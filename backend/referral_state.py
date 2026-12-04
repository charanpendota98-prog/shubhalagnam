"""Member-facing referral lifecycle read model (plan v2.3, build step 5).

Pure derivations over the append-only ledger (referral_ledger) and the rules
constants (referral_rules). Nothing here writes: every value is computed
from rows plus constants, so the read model can never disagree with the
money record. This is the seam the UI (step 11), the milestone engine
(step 8) and reconciliation (step 10) read through.

Credit states are time-derived, never stored (referral_ledger.row_state):
  PENDING                   - credit younger than settled_at + 30 days
  AVAILABLE_WITH_HOLDBACK   - 80% available, 20% held until settled_at + 60d
  AVAILABLE                 - fully released

Wallet state:
  OK                - available >= 0
  BLOCKED_RECOVERY  - available < 0 after a post-release reversal (plan
                      section 4: a negative balance blocks withdrawal until
                      recovered; recovery is automatic as new credits or
                      payout returns fold in)

Nothing in this module is called by production code yet; the rewards flag
in referral.py stays the live guard.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

import referral_ledger as RL
import referral_milestones as RM
import referral_rules as RR

WALLET_OK = "OK"
WALLET_BLOCKED_RECOVERY = "BLOCKED_RECOVERY"

# Step 11b-3 (plan 17.5/17.6): the member share prompt hides automatically
# once the month's reserved reward budget reaches this percent.
SHARE_PROMPTS_BUDGET_HIDE_PERCENT = 80


def badge_for_count(count: int) -> str:
    """Display badge for a paid-referral count (plan section 2: badges only,
    never money). Thin wrapper so the read model has one import surface."""
    return RR.badge_for(count)


def next_milestone(count: int) -> Optional[Dict]:
    """The next un-reached achievement as a progress-bar payload, or None
    past the top of the table (plan section 0: nothing beyond 100 unless a
    tier is added)."""
    nxt = RR.next_achievement(count)
    if nxt is None:
        return None
    n, amount = nxt
    return {"n": n, "amount_paise": amount, "remaining": n - count}


def member_wallet(conn, member: str, now: Optional[datetime] = None) -> Dict:
    """The member's wallet fold plus its derived withdrawal state."""
    b = RL.balance_paise(conn, member, now=now)
    b["wallet_state"] = WALLET_BLOCKED_RECOVERY if b["available_paise"] < 0 else WALLET_OK
    return b


def member_progress(conn, referrer: str) -> Dict:
    """Count, badge and progress to the next achievement for the dashboard
    progress bar (plan section 9: "x of N to your next Rs.B bonus")."""
    count = RL.count_qualifying(conn, referrer)
    return {
        "referrer": referrer,
        "paid_referrals": count,
        "badge": badge_for_count(count),
        "next_achievement": next_milestone(count),
    }


def member_statement(conn, member: str, limit: int = 100,
                     now: Optional[datetime] = None) -> List[Dict]:
    """Ledger rows newest-first, each with its time-derived display state
    (the wallet statement the UI renders, plan section 9).

    Known blind spot (Arena PR #266 minor, owned by the step-11 UI PR):
    refund-first reversal rows (member NULL until their credit lands) are
    folded by balance_paise but not listed by list_entries, so they do not
    appear here yet."""
    member = RL._check_text(member, "member")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("limit must be a non-negative int")
    return [{**row, "state": RL.row_state(row, now=now)}
            for row in RL.list_entries(conn, member, limit=limit)]


# ---------------------------------------------------------------------------
# Step 11b-1: read-only member wallet view (flag OFF by default).
# ---------------------------------------------------------------------------
import os as _os

WALLET_UI_ENV = "MANA_VIVAHA_REFERRAL_WALLET_UI_ENABLED"

# The ONLY ledger-row fields a member may see. Everything else (key,
# counterparty = the referred member, payment_id, provider, meta, member)
# stays server-side. device_hash never reaches this module at all.
_VIEW_ROW_FIELDS = ("id", "type", "amount_paise", "achievement_n", "state",
                    "created_at", "available_at", "holdback_at")


def wallet_ui_enabled() -> bool:
    """Off unless MANA_VIVAHA_REFERRAL_WALLET_UI_ENABLED is EXACTLY "1" (no trimming).
    Read on every call. Read-only surface: it never writes the ledger."""
    return _os.environ.get(WALLET_UI_ENV, "") == "1"


def _seconds_until(deadline: Optional[str], now: datetime) -> Optional[int]:
    if not deadline:
        return None
    left = int((RL._parse_iso(deadline) - now).total_seconds())
    return max(0, left)


def member_wallet_view(conn, member: str, now: Optional[datetime] = None,
                       limit: int = 50) -> Dict:
    """What the member's wallet screen needs, integer paise only.

    Includes pending / available / held-back split, the progress bar payload
    and a whitelisted statement with per-row countdowns. ``available_paise``
    is reported signed (a negative value means recovery owed back) together
    with ``wallet_state``. No rupee strings, no referred-member identities.
    """
    member = RL._check_text(member, "member")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= 200:
        raise ValueError("limit must be an int between 0 and 200")
    when = now or datetime.now(timezone.utc)
    prompts_allowed = share_prompts_allowed(conn, now=when)

    def _paise(value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("ledger amount is not integer paise")
        return value
    wallet = member_wallet(conn, member, now=now)
    progress = member_progress(conn, member)
    rows = []
    for row in member_statement(conn, member, limit=limit, now=now):
        item = {k: row.get(k) for k in _VIEW_ROW_FIELDS}
        item["amount_paise"] = _paise(item["amount_paise"])
        if row["type"] in ("referral_commission", "milestone_bonus"):
            item["available_in_seconds"] = _seconds_until(row.get("available_at"), when)
            item["fully_released_in_seconds"] = _seconds_until(row.get("holdback_at"), when)
        rows.append(item)
    return {
        "wallet": {
            "pending_paise": _paise(wallet["pending_paise"]),
            "available_paise": _paise(wallet["available_paise"]),
            "holdback_paise": _paise(wallet["holdback_paise"]),
            "lifetime_credited_paise": _paise(wallet["lifetime_credited_paise"]),
            "wallet_state": wallet["wallet_state"],
            "as_of": wallet["as_of"],
        },
        "progress": {
            "paid_referrals": progress["paid_referrals"],
            "badge": progress["badge"],
            "next_achievement": progress["next_achievement"],
        },
        "statement": rows,
        "share_prompts_allowed": prompts_allowed,
    }


def share_prompts_allowed(conn, now: Optional[datetime] = None) -> bool:
    """May the member UI offer a share prompt right now?

    Fails CLOSED: False when the admin rewards kill switch is on, when the
    month's reserved reward budget is at or above the auto-hide threshold
    (plan 17.5/17.6), or on any storage error - a prompt whose budget state
    cannot be verified is a prompt we do not show. Integer paise math only.
    """
    try:
        import referral_admin as RAdmin
        if RAdmin.rewards_killed(conn):
            return False
        used = RM.month_usage_paise(conn, RM.month_key(now))
        return used * 100 < RR.MONTHLY_BUDGET_PAISE * SHARE_PROMPTS_BUDGET_HIDE_PERCENT
    except Exception:
        return False

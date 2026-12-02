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

from datetime import datetime
from typing import Dict, List, Optional

import referral_ledger as RL
import referral_rules as RR

WALLET_OK = "OK"
WALLET_BLOCKED_RECOVERY = "BLOCKED_RECOVERY"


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

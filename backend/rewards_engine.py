"""Rewards R3: qualification and hold engine (shadow mode, not wired).

Pure decisions over plain fact dicts plus ledger posts. It reads no user
store and calls no route. R4 maps real user fields into these facts.

Facts for one member: {"profile_complete": bool, "photo_approved": bool,
"signup_at": ISO str, "fraud_flag": bool, "removed": bool}.
"""
from __future__ import annotations

import functools
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

import rewards_ledger as L

VERIFY_AFTER_HOURS = 48
DAILY_REFERRAL_LIMIT = 10      # referral rewards created per referrer per day
LIFETIME_REFERRAL_LIMIT = 500  # per referrer, lifetime


# One lock covers every read-then-post sequence below, so two callers cannot
# both pass a limit or budget check, or settle the same reward twice.
_ENGINE_LOCK = threading.RLock()


def _atomic(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with _ENGINE_LOCK:
            return fn(*args, **kwargs)
    return wrapper


def _dt(value) -> Optional[datetime]:
    if isinstance(value, datetime):
        d = value
    else:
        try:
            d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _iso(now: datetime) -> str:
    return now.astimezone(timezone.utc).isoformat(timespec="seconds")


def _bad_input(facts, now, *names) -> Optional[Dict]:
    if not isinstance(facts, dict):
        return {"ok": False, "action": "invalid_input", "reasons": ["facts_must_be_dict"]}
    if not isinstance(now, datetime) or now.tzinfo is None:
        return {"ok": False, "action": "invalid_input", "reasons": ["now_needs_timezone"]}
    for n in names:
        if not isinstance(n, str) or not n.strip():
            return {"ok": False, "action": "invalid_input", "reasons": ["member_id_required"]}
    return None


def verification(facts: Dict, now: datetime) -> Dict:
    """Returns {"verified": bool, "reasons": [why not]}. Missing or malformed facts count as not met."""
    if not isinstance(facts, dict) or not isinstance(now, datetime) or now.tzinfo is None:
        return {"verified": False, "reasons": ["invalid_input"]}
    why = []
    if facts.get("removed"):
        why.append("removed")
    if facts.get("fraud_flag"):
        why.append("fraud_flag")
    if facts.get("profile_complete") is not True:
        why.append("profile_incomplete")
    if facts.get("photo_approved") is not True:
        why.append("photo_not_approved")
    s = _dt(facts.get("signup_at"))
    if s is None:
        why.append("signup_time_unknown")
    elif now - s < timedelta(hours=VERIFY_AFTER_HOURS):
        why.append("within_48h")
    return {"verified": not why, "reasons": why}


@_atomic
def grant_welcome(member: str, now: datetime) -> Dict:
    """Post the locked welcome 50 once, inside the engine lock and under the monthly budget.

    Welcomes are issued money like referral rewards, so the budget check and the post
    cannot be split from an award's check and post. Over budget: deferred, nothing posted.
    """
    if not member:
        return {"ok": False, "action": "refused", "reasons": ["no_member_id"]}
    key = f"welcome:{member}"
    prior = [e for e in L.statement(member) if e["key"] == key]
    if prior:
        return {"ok": True, "action": "already_granted", "entry": prior[0]}
    month = now.astimezone(timezone.utc).strftime("%Y-%m")
    if L.month_issued(month) + L.WELCOME_AMOUNT > L.MONTHLY_BUDGET:
        return {"ok": False, "action": "deferred", "reasons": ["monthly_budget"]}
    e = L.post(member, "welcome_credit", L.WELCOME_AMOUNT, key,
               "registration welcome, locked until verified", "register", at=_iso(now))
    return {"ok": True, "action": "granted", "entry": e}


@_atomic
def unlock_welcome(member: str, facts: Dict, now: datetime) -> Dict:
    """Move the locked welcome 50 to available once, only if verified."""
    bad = _bad_input(facts, now, member)
    if bad:
        return bad
    lines = {e["kind"] for e in L.statement(member)}
    if "welcome_credit" not in lines:
        return {"ok": False, "action": "no_welcome", "reasons": ["no_welcome_credit"]}
    if "welcome_cancel" in lines:
        return {"ok": False, "action": "welcome_cancelled", "reasons": ["welcome_cancelled"]}
    if "welcome_unlock" in lines:
        return {"ok": True, "action": "already_unlocked"}
    v = verification(facts, now)
    if not v["verified"]:
        return {"ok": False, "action": "stay_locked", "reasons": v["reasons"]}
    e = L.post(member, "welcome_unlock", L.WELCOME_AMOUNT, f"welcome_unlock:{member}",
               "verified: profile, photo, 48h, no flag", "rewards_engine", at=_iso(now))
    return {"ok": True, "action": "unlocked", "entry": e}


def qualified_count(referrer: str) -> int:
    """Referral rewards that were created for this referrer and not cancelled."""
    kinds = {}
    for e in L.statement(referrer):
        if e["kind"] in ("referral_pending", "referral_cancel"):
            ref = e["key"].split(":", 1)[1] if ":" in e["key"] else e["key"]
            kinds.setdefault(ref, set()).add(e["kind"])
    return sum(1 for k in kinds.values() if "referral_pending" in k and "referral_cancel" not in k)


def _referral_keys(referrer: str):
    return [e for e in L.statement(referrer) if e["kind"] == "referral_pending"]


@_atomic
def award_referral(referrer: str, referred: str, referred_facts: Dict, now: datetime,
                   rng=None) -> Dict:
    """Create a pending referral reward when the referred member is verified.

    Same referred member never pays twice. Self referral earns nothing. The
    monthly budget, daily limit and lifetime limit defer or refuse the reward.
    """
    bad = _bad_input(referred_facts, now, referrer, referred)
    if bad:
        return bad
    if referrer == referred:
        return {"ok": False, "action": "refused", "reasons": ["self_or_missing"]}
    key = f"referral:{referrer}:{referred}"
    stmt = L.statement(referrer)            # one scan: this call holds the engine lock
    prior = [e for e in stmt if e["key"] == key]
    if prior:
        cancelled = any(e["key"] == f"cancel:{referrer}:{referred}" for e in stmt)
        return {"ok": True, "action": "already_awarded_cancelled" if cancelled else "already_awarded",
                "entry": prior[0]}
    v = verification(referred_facts, now)
    if not v["verified"]:
        return {"ok": False, "action": "not_qualified", "reasons": v["reasons"]}
    pend = _referral_keys(referrer)
    if len(pend) >= LIFETIME_REFERRAL_LIMIT:
        return {"ok": False, "action": "refused", "reasons": ["lifetime_limit"]}
    today = now.astimezone(timezone.utc).date().isoformat()
    if sum(1 for e in pend if e["at"].startswith(today)) >= DAILY_REFERRAL_LIMIT:
        return {"ok": False, "action": "deferred", "reasons": ["daily_limit"]}
    amount = L.pick_reward(qualified_count(referrer), rng)
    month = now.astimezone(timezone.utc).strftime("%Y-%m")
    if L.month_issued(month) + amount > L.MONTHLY_BUDGET:
        return {"ok": False, "action": "deferred", "reasons": ["monthly_budget"]}
    e = L.post(referrer, "referral_pending", amount, key,
               f"referral of {referred}", "rewards_engine", at=_iso(now))
    return {"ok": True, "action": "pending", "entry": e}


@_atomic
def settle_referral(referrer: str, referred: str, referred_facts: Dict, now: datetime) -> Dict:
    """After the 7 day hold, release to available. Removed or flagged in the hold cancels."""
    bad = _bad_input(referred_facts, now, referrer, referred)
    if bad:
        return bad
    key = f"referral:{referrer}:{referred}"
    stmt = L.statement(referrer)            # one scan: this call holds the engine lock
    hit = [e for e in stmt if e["key"] == key]
    if not hit:
        return {"ok": False, "action": "no_such_reward"}
    pend = hit[0]
    amt = pend["amount"]
    rel_key, can_key = f"release:{referrer}:{referred}", f"cancel:{referrer}:{referred}"
    done = [e for e in stmt if e["key"] in (rel_key, can_key)]
    if done:
        was_cancelled = done[0]["kind"] == "referral_cancel"
        return {"ok": True, "action": "already_settled_cancelled" if was_cancelled else "already_settled",
                "entry": done[0]}
    if referred_facts.get("removed") or referred_facts.get("fraud_flag"):
        e = L.post(referrer, "referral_cancel", amt, can_key,
                   "referred member removed or flagged in hold", "rewards_engine", at=_iso(now))
        return {"ok": True, "action": "cancelled", "entry": e}
    start = _dt(pend["at"])
    if start is None:
        return {"ok": False, "action": "invalid_input", "reasons": ["bad_pending_time"]}
    if now - start < timedelta(days=L.HOLD_DAYS):
        return {"ok": True, "action": "still_holding",
                "releases_at": (start + timedelta(days=L.HOLD_DAYS)).isoformat()}
    v = verification(referred_facts, now)
    if not v["verified"]:
        return {"ok": False, "action": "held_unverified", "reasons": v["reasons"]}
    e = L.post(referrer, "referral_release", amt, rel_key, "7 day hold over", "rewards_engine", at=_iso(now))
    return {"ok": True, "action": "released", "entry": e}

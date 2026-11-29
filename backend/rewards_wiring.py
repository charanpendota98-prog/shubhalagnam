"""Rewards R4: wiring between member records and the shadow ledger.

Everything here is off unless MANA_VIVAHA_REWARDS_SHADOW=1. When on it only
records what members would earn. It never moves money, never raises into the
caller (registration must not fail because of rewards), and payouts stay
closed (see referral.payouts_enabled()).
"""
from __future__ import annotations

import logging

import os
import threading
from datetime import datetime, timezone
from typing import Dict, List, Optional

import rewards_engine as E
import rewards_ledger as L

PROFILE_COMPLETE_PERCENT = 70   # quality.profile_completeness "good" band and above
REMOVED_STATUSES = frozenset({"deleted", "banned", "rejected"})
STATEMENT_LIMIT = 100          # newest lines returned; statement_truncated says if older ones exist
FRAUD_FLAG_PREFIXES = ("fraud_review", "multi_account_review")

_LOADED = {"done": False}
_LOAD_LOCK = threading.Lock()


def enabled() -> bool:
    return os.environ.get("MANA_VIVAHA_REWARDS_SHADOW", "") == "1"


def display_enabled() -> bool:
    """Stage 2: members may see balances. Needs the shadow flag too. Default off."""
    return enabled() and os.environ.get("MANA_VIVAHA_REWARDS_DISPLAY", "") == "1"


def _ensure_loaded() -> None:
    with _LOAD_LOCK:
        if not _LOADED["done"]:
            L.load()
            _LOADED["done"] = True


def _member_id(user: Dict) -> str:
    return str(user.get("tsap_id") or "").strip()


def _utc_iso(value) -> str:
    """created_at is stored as naive UTC; make it explicit. Bad values stay unparseable."""
    text = str(value or "").strip()
    if not text:
        return ""
    if text.endswith("Z") or "+" in text[10:] or "-" in text[10:]:
        return text
    return text + "+00:00"


def facts_for_user(user: Dict, completeness_percent: Optional[int] = None) -> Dict:
    """Plain facts for the engine. Anything unknown stays False (fails closed)."""
    flags = ((user.get("referral_stats") or {}).get("flags") or [])
    flagged = bool(user.get("fraud_flag")) or any(
        str(f).startswith(FRAUD_FLAG_PREFIXES) for f in flags)
    pct = completeness_percent if isinstance(completeness_percent, int) else 0
    return {
        "profile_complete": pct >= PROFILE_COMPLETE_PERCENT,
        "photo_approved": str(user.get("photo_status") or "").lower() == "approved",
        "signup_at": _utc_iso(user.get("created_at")),
        "fraud_flag": flagged,
        "removed": str(user.get("status") or "").lower() in REMOVED_STATUSES,
    }


def on_register(user: Dict) -> Dict:
    """Locked welcome 50 at registration. Safe to call twice."""
    if not enabled():
        return {"enabled": False}
    try:
        _ensure_loaded()
        member = _member_id(user)
        if not member:
            return {"enabled": True, "ok": False, "reason": "no_member_id"}
        res = E.grant_welcome(member, datetime.now(timezone.utc))
        if not res.get("ok"):
            logging.getLogger("uvicorn.error").warning(
                "rewards welcome not granted: %s", ",".join(res.get("reasons") or ["not_granted"]))
            return {"enabled": True, "ok": False, "reason": ",".join(res.get("reasons") or ["not_granted"])}
        return {"enabled": True, "ok": True, "seq": res["entry"]["seq"]}
    except Exception as exc:  # never break registration
        return {"enabled": True, "ok": False, "reason": type(exc).__name__}


def sweep(users: List[Dict], now: Optional[datetime] = None, completeness=None) -> Dict:
    """Pull-based pass: unlock welcomes, award referrals, settle holds.

    completeness: callable(user) -> percent, so tests need no profile module.
    Referrer fraud or removed state blocks a new award (checked here).
    """
    out = {"enabled": enabled(), "unlocked": 0, "awarded": 0, "released": 0,
           "cancelled": 0, "deferred": 0, "errors": 0}
    if not enabled():
        return out
    _ensure_loaded()
    now = now or datetime.now(timezone.utc)
    by_id = {_member_id(u): u for u in users if _member_id(u)}

    def facts(u):
        pct = None
        if completeness:
            try:
                pct = int(completeness(u))
            except Exception:
                pct = None
        return facts_for_user(u, pct)

    for member, u in by_id.items():
        try:
            if E.unlock_welcome(member, facts(u), now).get("action") == "unlocked":
                out["unlocked"] += 1
            ref_id = str(u.get("referred_by") or "").strip()
            referrer = by_id.get(ref_id) or next(
                (x for x in by_id.values()
                 if ref_id and str(x.get("referral_code") or "").upper() == ref_id.upper()), None)
            if not referrer:
                continue
            rid = _member_id(referrer)
            rf = facts(referrer)
            if rf["fraud_flag"] or rf["removed"]:
                continue
            res = E.award_referral(rid, member, facts(u), now)
            if res.get("action") == "pending":
                out["awarded"] += 1
            elif res.get("action") == "deferred":
                out["deferred"] += 1
            st = E.settle_referral(rid, member, facts(u), now)
            if st.get("action") == "released":
                out["released"] += 1
            elif st.get("action") == "cancelled":
                out["cancelled"] += 1
        except Exception as exc:
            out["errors"] += 1
            logging.getLogger("uvicorn.error").warning(
                "rewards sweep member error: %s", type(exc).__name__)
    return out


def member_view(member: str) -> Dict:
    """Read API payload: balances and progress. Display only; payouts closed."""
    if not enabled():
        # Flag off: expose nothing. Balances stay unreadable until the flag is on.
        return {"shadow": True, "enabled": False, "display": False}
    try:
        _ensure_loaded()
        return _member_view_loaded(member)
    except L.LedgerError:
        logging.getLogger("uvicorn.error").error("rewards ledger unavailable for member_view")
        return {"shadow": True, "enabled": True, "display": False, "error": "ledger_unavailable"}


def _member_view_loaded(member: str) -> Dict:
    b = L.balances(member)
    count = E.qualified_count(member)
    lv = L.level_for(count)
    nxt = next((l for l in L.LEVELS if l[0] > count), None)
    lines = [{k: e[k] for k in ("seq", "kind", "amount", "from", "to", "at")}
             for e in L.statement(member)]
    return {
        "shadow": True,
        "enabled": enabled(),
        "display": display_enabled(),
        "balances": b,
        "level": lv["name"],
        "qualified_referrals": count,
        "next_level": ({"name": nxt[1], "at": nxt[0], "remaining": nxt[0] - count} if nxt else None),
        "withdraw_minimum": L.MIN_WITHDRAW,
        "progress_to_minimum": min(L.MIN_WITHDRAW, b["available"]),
        "can_request_payout": False,
        "payouts_open": False,
        "note_en": "Payout opens soon. Your balance is recorded and safe.",
        "note_te": "చెల్లింపులు త్వరలో ప్రారంభమవుతాయి. మీ బ్యాలెన్స్ భద్రంగా నమోదు అయింది.",
        "statement": lines[-STATEMENT_LIMIT:],
        "statement_total": len(lines),
        "statement_truncated": len(lines) > STATEMENT_LIMIT,
    }

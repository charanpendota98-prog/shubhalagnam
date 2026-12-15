"""Paid membership tier (₹200): the one definition of what a paid membership
costs and what it grants.

The checkout (``membership_checkout.py``) and the payment adapters
(``pay_providers.py``) never hardcode a price or a benefit. They read ``TIER``
and call ``grant()`` / ``revoke()`` here, so "what ₹200 buys" is one edit in one
file instead of a change spread across the payment code.

Status: built, switched OFF (see ``membership_checkout.enabled``).
  * Price is decided: ₹200 per member (Cherry, 2026-12-02). The free launch
    continues until he switches the earning phase on.
  * The two benefit numbers in ``PROVISIONAL`` are NOT decided by Cherry yet
    (open since 2026-12-10: does ₹200 replace the ₹99..₹499 credit ladder, and
    for how long is a membership valid). They are set here with a defensible
    default so the checkout can be tested end to end, and they must be
    confirmed before the flag is flipped.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

CODE = "MEMBER_200"

TIER: Dict[str, Any] = {
    "code": CODE,
    "price_rupees": 200,
    "currency": "INR",
    "label_en": "Membership (₹200)",
    "label_telugu": "సభ్యత్వం (₹200)",
    "validity_days": 365,
    "credits_on_purchase": 12,
}

# Benefit fields nobody has decided yet. Reported to the owner before the flag
# goes on; flipping the flag is not approval of these numbers.
PROVISIONAL = ("validity_days", "credits_on_purchase")


def public_tier() -> Dict[str, Any]:
    """Everything the site may show about the tier. No secrets, no internals."""
    return {
        "code": TIER["code"],
        "price": int(TIER["price_rupees"]),
        "currency": TIER["currency"],
        "label_en": TIER["label_en"],
        "label_telugu": TIER["label_telugu"],
        "validity_days": int(TIER["validity_days"]),
        "credits": int(TIER["credits_on_purchase"]),
        "provisional": list(PROVISIONAL),
    }


def amount_paise() -> int:
    """Server-side amount for the provider. Never read from the client."""
    return int(TIER["price_rupees"]) * 100


def _now() -> datetime:
    return datetime.utcnow()


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _parse(value: Any) -> Optional[datetime]:
    try:
        return datetime.strptime(str(value or "")[:19], "%Y-%m-%dT%H:%M:%S")
    except (TypeError, ValueError):
        return None


def status(user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Current membership state for one member, computed from the record."""
    if not isinstance(user, dict):
        return {"active": False, "code": "", "reason": "no_user"}
    rec = user.get("membership") if isinstance(user.get("membership"), dict) else {}
    if not rec:
        return {"active": False, "code": "", "reason": "no_membership"}
    expires = _parse(rec.get("expires_at"))
    revoked = str(rec.get("status") or "") == "revoked"
    active = bool(expires and expires > _now()) and not revoked
    days_left = max(0, (expires - _now()).days) if expires else 0
    return {
        "active": active,
        "code": str(rec.get("code") or ""),
        "status": str(rec.get("status") or ""),
        "order_id": str(rec.get("order_id") or ""),
        "started_at": str(rec.get("started_at") or ""),
        "expires_at": str(rec.get("expires_at") or ""),
        "days_left": days_left,
        "credits_granted": int(rec.get("credits_granted", 0) or 0),
    }


def grant(user: Dict[str, Any], order_id: str, paid_at: str = "") -> Dict[str, Any]:
    """Give one member what the tier buys. Idempotent per payment order.

    Credits go through the tracked bucket ledger (ecosystem3) so they expire and
    spend like every other paid credit; the membership record keeps the order id
    that bought it so a refund can reverse exactly this grant and nothing else.
    """
    if not isinstance(user, dict):
        return {"ok": False, "reason": "no_user",
                "message_en": "The member record is missing.", "message_telugu": "సభ్యుని రికార్డు దొరకలేదు."}
    order_id = str(order_id or "").strip()
    if not order_id:
        return {"ok": False, "reason": "order_id_required",
                "message_en": "A payment order is required.", "message_telugu": "చెల్లింపు ఆర్డర్ అవసరం."}
    current = user.get("membership") if isinstance(user.get("membership"), dict) else {}
    if current.get("order_id") == order_id and str(current.get("status") or "") == "active":
        return {"ok": True, "duplicate": True, "membership": status(user),
                "credits": int(user.get("credits", 0) or 0)}

    start = _now()
    validity = int(TIER["validity_days"])
    expires = start + timedelta(days=validity) if validity > 0 else None
    credits = max(0, int(TIER["credits_on_purchase"]))

    bucket_id = ""
    if credits:
        try:
            import ecosystem3 as ECOSYSTEM3
            granted = ECOSYSTEM3.grant_credit_bucket(
                user, credits, plan_code=CODE, validity_days=validity or None,
                ref_id=order_id, note="Membership %s (%s)" % (CODE, order_id),
            )
            bucket_id = str(((granted or {}).get("bucket") or {}).get("bucket_id") or "")
        except Exception:
            # The bucket ledger is the spending truth; if it is unavailable the
            # plain counter still keeps the member's paid credits visible.
            user["credits"] = int(user.get("credits", 0) or 0) + credits

    user["plan"] = CODE
    user["plan_expiry"] = _iso(expires) if expires else ""
    user["membership"] = {
        "code": CODE,
        "order_id": order_id,
        "status": "active",
        "started_at": _iso(start),
        "expires_at": _iso(expires) if expires else "",
        "credits_granted": credits,
        "credit_bucket_id": bucket_id,
        "price_paid": int(TIER["price_rupees"]),
        "paid_at": str(paid_at or _iso(start)),
    }
    return {"ok": True, "membership": status(user), "credits": int(user.get("credits", 0) or 0)}


def revoke(user: Dict[str, Any], order_id: str, reason: str = "refund") -> Dict[str, Any]:
    """Reverse the grant a refund undid, and only that grant.

    Idempotent: a second call for the same order reports nothing to reverse. A
    newer membership bought with a different order is left untouched.
    """
    if not isinstance(user, dict):
        return {"ok": False, "reason": "no_user", "reversed": []}
    order_id = str(order_id or "").strip()
    rec = user.get("membership") if isinstance(user.get("membership"), dict) else {}
    if not rec or str(rec.get("order_id") or "") != order_id:
        return {"ok": True, "reversed": [], "note": "no_membership_for_this_order"}
    if str(rec.get("status") or "") == "revoked":
        return {"ok": True, "reversed": [], "note": "already_revoked"}

    reversed_items: List[str] = []
    credits = max(0, int(rec.get("credits_granted", 0) or 0))
    bucket_id = str(rec.get("credit_bucket_id") or "")
    if credits:
        clawed = False
        if bucket_id:
            try:
                import ecosystem3 as ECOSYSTEM3
                clawed = _claw_bucket(ECOSYSTEM3, user, bucket_id)
            except Exception:
                clawed = False
        if not clawed:
            user["credits"] = max(0, int(user.get("credits", 0) or 0) - credits)
        reversed_items.append("credits -%d (balance %d)" % (credits, int(user.get("credits", 0) or 0)))
    if str(user.get("plan") or "") == CODE:
        user["plan"] = "FREE"
        user["plan_expiry"] = ""
        reversed_items.append("plan -> FREE")
    rec["status"] = "revoked"
    rec["revoked_at"] = _iso(_now())
    rec["revoke_reason"] = str(reason or "refund")[:120]
    user["membership"] = rec
    return {"ok": True, "reversed": reversed_items}


def _claw_bucket(ecosystem3: Any, user: Dict[str, Any], bucket_id: str) -> bool:
    """Zero the exact credit bucket this grant created, keeping the ledger honest."""
    tid = str(user.get("tsap_id") or "").strip().upper()
    if not tid or not bucket_id:
        return False
    with ecosystem3._LOCK:
        state = ecosystem3._ensure_loaded()
        buckets = state["credit_buckets"].get(tid, [])
        target = next((b for b in buckets if str(b.get("bucket_id") or "") == bucket_id), None)
        if not target:
            return False
        removed = max(0, int(target.get("remaining", 0) or 0))
        target["remaining"] = 0
        target["status"] = "revoked"
        user["credits"] = sum(max(0, int(b.get("remaining", 0) or 0)) for b in buckets)
        state["credit_events"].append({
            "id": "CEV-%06d" % (len(state["credit_events"]) + 1),
            "tsap_id": tid,
            "event": "revoked",
            "delta": -removed,
            "balance_after": user["credits"],
            "bucket_id": bucket_id,
            "plan_code": CODE,
            "at": _iso(_now()),
            "note": "membership refund reversal",
        })
        ecosystem3.save_state()
        return True

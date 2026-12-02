"""Seed helper for legacy wave scripts (v2.3 step 7b).

The legacy wallet mint (referral.process_referral_payment) is deleted:
commissions now mint ONLY from the signature-verified webhook pipeline
(referral_webhook + referral_bind) into the append-only referral_ledger.
Older wave scripts test OLD-wallet downstream surfaces (payouts, statements,
dashboards, creator reports) and need realistic wallet state to do it.
seed_commission() writes exactly what a successful legacy mint wrote, so
those scripts keep testing their own subject without the deleted function.
"""
from __future__ import annotations

import referral as R


def seed_commission(ref, referred, amount, plan_code, payment_id, all_users=None):
    """Write the state a successful legacy mint produced. Returns a dict
    shaped like the old result so call sites read .get('success')."""
    commission = R.FIRST_PAY_COMMISSION  # Rs.50 flat
    st = R.stats_of(ref)
    st["wallet"] = round(float(st.get("wallet", 0)) + commission, 2)
    st["lifetime_earned"] = round(float(st.get("lifetime_earned", 0)) + commission, 2)
    ref["wallet"] = st["wallet"]
    st["paid_count"] = int(st.get("paid_count", 0)) + 1
    referred["has_paid"] = True
    referred.setdefault("first_paid_at", R._now())
    referred["referral_first_qualifying_plan_paid_at"] = R._now()
    referred["referral_first_qualifying_plan_code"] = plan_code
    referred["referral_first_qualifying_payment_id"] = payment_id
    st.setdefault("ledger", []).append({
        "id": "SEED-%s" % payment_id, "at": R._now(), "type": "commission",
        "amount": commission, "from": referred.get("tsap_id"),
        "from_name": referred.get("full_name") or referred.get("name", ""),
        "plan_amount": amount, "plan_code": plan_code, "first_payment": True,
        "tier": R.tier_of(st["paid_count"])["key"], "payment_id": payment_id,
        "note": "seeded legacy mint state (step 7b repoint)"})
    st["tier"] = R.tier_of(st["paid_count"])["key"]
    ref["referral_tier"] = st["tier"]
    try:
        R.invite_mark_paid(str(referred.get("tsap_id", "")), commission,
                           all_users if all_users is not None else [ref])
    except Exception:
        pass
    return {"success": True, "commission": commission, "wallet": st["wallet"]}

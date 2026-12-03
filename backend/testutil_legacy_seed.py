"""Seed helper for legacy wave scripts (v2.3 step 7b).

TEST-ONLY. The .dockerignore testutil_*.py rule keeps this file out of the
production image, and no non-test backend module may import it (pinned by
tests/test_no_production_seed_import.py).

The legacy wallet mint (referral.process_referral_payment) is deleted:
commissions now mint ONLY from the signature-verified webhook pipeline
(referral_webhook + referral_bind) into the append-only referral_ledger.
Older wave scripts test OLD-wallet downstream surfaces (payouts, statements,
dashboards, creator reports) and need realistic wallet state to do it.
seed_commission() writes exactly what a successful legacy mint wrote
(field-by-field, including tier stamping, milestone bookkeeping and
save_state), so those scripts keep testing their own subject without the
deleted function. Unlike the mint it RAISES on inputs the mint rejected
(ineligible plan, amount mismatch, repeat) so a bad call site fails loud
instead of building state the mint never could. The mint's test-phone /
same-phone gates are NOT mirrored: fixtures routinely share phone numbers.
"""
from __future__ import annotations

import referral as R

_PLAN_PRICES = {"S_99": 99, "S_199": 199, "S_299": 299, "S_499": 499}


def seed_commission(ref, referred, amount, plan_code, payment_id, all_users=None):
    """Write the state a successful legacy mint produced. Returns a dict
    shaped like the old result so call sites read .get('success')."""
    code = str(plan_code or "").strip().upper()
    if code not in R.QUALIFYING_PLAN_CODES:
        raise ValueError("ineligible_plan: %r" % code)
    amount = int(amount or 0)
    if not (R.MIN_QUALIFYING_AMOUNT <= amount <= _PLAN_PRICES[code]):
        raise ValueError("amount_mismatch: %r for %s" % (amount, code))
    if referred.get("referral_first_qualifying_plan_paid_at"):
        raise ValueError("no_repeat_commission: %s already seeded"
                         % referred.get("tsap_id"))
    commission = R.FIRST_PAY_COMMISSION  # Rs.50 flat
    st = R.stats_of(ref)
    tier = R.tier_of(st["paid_count"])["key"]  # mint stamped the row pre-increment
    st["wallet"] = round(float(st.get("wallet", 0)) + commission, 2)
    st["lifetime_earned"] = round(float(st.get("lifetime_earned", 0)) + commission, 2)
    ref["wallet"] = st["wallet"]
    st["paid_count"] = int(st.get("paid_count", 0)) + 1
    referred["has_paid"] = True
    referred.setdefault("first_paid_at", R._now())
    referred["referral_first_qualifying_plan_paid_at"] = R._now()
    referred["referral_first_qualifying_plan_code"] = code
    referred["referral_first_qualifying_payment_id"] = payment_id or ""
    if st.get("paid_today_date") != R._today():
        st["paid_today_date"] = R._today()
        st["paid_today"] = 0
    st["paid_today"] = int(st.get("paid_today", 0)) + 1
    st["last_paid_at"] = R._now()
    st.setdefault("ledger", []).append({
        "id": "SEED-%s" % payment_id, "at": R._now(), "type": "commission",
        "amount": commission, "from": referred.get("tsap_id"),
        "from_name": referred.get("full_name") or referred.get("name", ""),
        "plan_amount": amount, "plan_code": code, "first_payment": True,
        "tier": tier, "payment_id": payment_id,
        "note": "seeded legacy mint state (step 7b repoint)"})
    bonus = R.check_bonus_eligibility(st)
    if bonus["credits"]:
        ref["credits"] = int(ref.get("credits", 0) or 0) + bonus["credits"]
        ref.setdefault("credit_history", []).append(
            {"at": R._now(), "change": bonus["credits"], "reason": "referral_milestone",
             "note": " + ".join(m["title"] for m in bonus["new_milestones"])})
    if bonus["bonus"]:
        st["wallet"] = round(float(st["wallet"]) + bonus["bonus"], 2)
        st["lifetime_earned"] = round(float(st["lifetime_earned"]) + bonus["bonus"], 2)
        ref["wallet"] = st["wallet"]
        st["ledger"].append({"id": "SEEDMB-%s" % payment_id, "at": R._now(),
                             "type": "milestone", "amount": bonus["bonus"],
                             "note": bonus["reward"]})
    for m in bonus["new_milestones"]:
        st["milestones_hit"].append(m["paid"])
    st["tier"] = R.tier_of(st["paid_count"])["key"]
    ref["referral_tier"] = st["tier"]
    try:
        R.invite_mark_paid(str(referred.get("tsap_id", "")), commission,
                           all_users if all_users is not None else [ref])
    except Exception:
        pass
    R.save_state()
    return {"success": True, "seeded": True, "commission": commission, "wallet": st["wallet"]}

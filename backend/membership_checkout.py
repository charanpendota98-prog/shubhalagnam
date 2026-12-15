"""Paid membership checkout for the ₹200 tier: one state machine, any gateway.

Built to be ready the day a payment gateway is approved, and switched OFF until
then. With the flag off every route that leads here returns 404, so a real
visitor cannot start a checkout, no order can be created and nothing can be
granted. The free launch is untouched: this module is the only place a paid
membership can be bought, and nothing else in the site calls it.

The money rules are the same as the rest of the site:
  * the amount is computed on the server from ``membership.TIER``, never from
    the request;
  * a payment grants a membership only when the gateway itself reports it
    captured, for this order, in INR, for exactly this amount;
  * one provider payment can fulfil one order, ever (the shared payment index);
  * a duplicate webhook is a no-op that reports ``duplicate``;
  * a refund reverses the exact grant and is itself idempotent.

Orders live in the existing payment ledger (``paypro.PAY_ORDERS``) with
``purpose="membership"``, so admin payment history, CSV export and the refund
clawback keep working unchanged.

Switch: ``PAY_MEMBERSHIP_CHECKOUT_ENABLED`` (see docs/paid-membership-checkout.md).
"""
from __future__ import annotations

import copy
import os
from datetime import datetime
from typing import Any, Dict, Optional

import membership
import pay_providers as PROV
import paypro as PP

FLAG_ENV = "PAY_MEMBERSHIP_CHECKOUT_ENABLED"
PROVIDER_ENV = "PAY_MEMBERSHIP_PROVIDER"
DEFAULT_PROVIDER = "razorpay"
PURPOSE = "membership"


def enabled() -> bool:
    return str(os.getenv(FLAG_ENV, "")).strip().lower() in ("1", "true", "yes", "on")


def provider_name() -> str:
    return str(os.getenv(PROVIDER_ENV, "")).strip().lower() or DEFAULT_PROVIDER


def _now() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")


def _provider_ready(name: str) -> Dict[str, Any]:
    try:
        PROV.get_provider(name)
        return {"name": name, "ready": True, "missing": []}
    except PROV.ProviderNotConfigured as e:
        return {"name": name, "ready": False, "missing": list(e.missing), "note": e.note}


def public_config() -> Dict[str, Any]:
    """What the site may show, plus the operator's readiness check.

    ``provider_ready`` says whether the chosen adapter has what it needs; it
    names environment variables, never their values.
    """
    name = provider_name()
    ready = _provider_ready(name)
    return {
        "enabled": enabled(),
        "provider": name,
        "provider_ready": ready["ready"],
        "provider_missing": ready["missing"],
        "provider_note": ready.get("note", ""),
        "providers": PROV.provider_names(),
        "tier": membership.public_tier(),
        "return_path": "/payments/membership/return",
    }


def _orders() -> list:
    return PP.PAY_ORDERS


def get_order(order_id: str) -> Optional[Dict[str, Any]]:
    oid = str(order_id or "").strip()
    if not oid:
        return None
    return next((o for o in _orders() if str(o.get("id")) == oid and o.get("purpose") == PURPOSE), None)


def order_view(po: Dict[str, Any]) -> Dict[str, Any]:
    """Client-safe order fields. No provider secrets, no device fingerprint."""
    safe_keys = ("id", "purpose", "ref", "amount", "final_amount", "discount", "label",
                 "provider", "provider_order_id", "status", "created_at", "paid_at")
    return {k: po.get(k) for k in safe_keys}


# ---------------------------------------------------------------------------
# create
# ---------------------------------------------------------------------------
def create_order(tsap_id: str, device_hash: str = "") -> Dict[str, Any]:
    """Server-priced membership order plus whatever the provider needs to start.

    Returns ``success: False`` with a reason instead of raising, so the route can
    answer honestly: a missing gateway credential is "not available yet", not a
    500 and never a fake checkout page.
    """
    if not enabled():
        return {"success": False, "reason": "disabled",
                "message_en": "Paid membership checkout is not open yet.",
                "message_telugu": "Paid membership checkout ఇంకా ప్రారంభం కాలేదు."}
    name = provider_name()
    try:
        provider = PROV.get_provider(name)
    except PROV.ProviderNotConfigured as e:
        return {"success": False, "reason": "provider_not_configured",
                "provider": name, "missing": list(e.missing),
                "message_en": "Paid membership checkout is not available yet.",
                "message_telugu": "Paid membership checkout ఇంకా అందుబాటులో లేదు."}

    amount_paise = membership.amount_paise()
    order_id = PP.allocate_order_id()
    created = provider.create_payment(
        order_ref=order_id, amount_paise=amount_paise, currency=membership.TIER["currency"],
        description=str(membership.TIER["label_en"]),
        return_url=PROV.site_url() + "/payments/membership/return",
        notes={"purpose": PURPOSE, "tier": membership.TIER["code"]},
    )
    if not created.get("ok"):
        return {"success": False, "reason": created.get("reason", "provider_error"),
                "provider": name,
                "message_en": "The payment could not be started. Nothing was charged.",
                "message_telugu": "చెల్లింపు ప్రారంభం కాలేదు. డబ్బులు కట్ అవ్వలేదు."}

    po = {
        "id": order_id,
        "tsap_id": str(tsap_id or "").upper(),
        "purpose": PURPOSE,
        "ref": membership.TIER["code"],
        "amount": int(membership.TIER["price_rupees"]),
        "final_amount": int(membership.TIER["price_rupees"]),
        "discount": 0,
        "offer_code": "",
        "label": str(membership.TIER["label_en"]),
        "mode": name,
        "provider": name,
        "provider_order_id": str(created.get("provider_order_id", "")),
        "provider_amount_paise": int(created.get("amount_paise", amount_paise)),
        "status": "created",
        "payment_id": "",
        "utr": "",
        "claim_utr": "",
        "created_at": _now(),
        "paid_at": "",
        "receipt": None,
        "device_hash": str(device_hash or "")[:64],
    }
    if not PP.append_order(po):
        return {"success": False, "reason": "persistence_failed",
                "message_en": "The order could not be saved. Nothing was charged.",
                "message_telugu": "ఆర్డర్ సేవ్ అవ్వలేదు. డబ్బులు కట్ అవ్వలేదు."}
    return {"success": True, "order": order_view(po), "checkout": created.get("checkout", {}),
            "message_en": "Order created. Complete the payment to activate membership.",
            "message_telugu": "ఆర్డర్ సిద్ధం. చెల్లింపు పూర్తి అయితే సభ్యత్వం యాక్టివ్ అవుతుంది."}


# ---------------------------------------------------------------------------
# confirm: browser return and webhook share one idempotent path
# ---------------------------------------------------------------------------
def _reject(po: Optional[Dict[str, Any]], reason: str, **extra) -> Dict[str, Any]:
    out = {"success": False, "reason": reason, "order_id": (po or {}).get("id", "")}
    out.update(extra)
    return out


def _apply_verified(po: Dict[str, Any], *, payment_id: str, amount_paise: Any,
                    currency: str, status: str, via: str) -> Dict[str, Any]:
    """Grant exactly once, and only for a captured payment that matches the order."""
    if str(status or "").lower() != PROV.CAPTURED:
        return _reject(po, "not_captured", provider_status=str(status or ""))
    if amount_paise is None:
        return _reject(po, "amount_missing")
    try:
        reported = int(amount_paise)
    except (TypeError, ValueError):
        return _reject(po, "amount_invalid")
    if reported != int(po.get("final_amount", 0) or 0) * 100:
        return _reject(po, "amount_mismatch", reported_paise=reported,
                       expected_paise=int(po.get("final_amount", 0) or 0) * 100)
    if str(currency or "").upper() != membership.TIER["currency"]:
        return _reject(po, "currency_mismatch")
    payment_id = str(payment_id or "").strip()
    if not payment_id:
        return _reject(po, "payment_id_missing")

    with PP.ledger_lock(str(po.get("id"))):
        if str(po.get("status")) == "paid":
            return {"success": True, "duplicate": True, "order_id": po.get("id"),
                    "receipt": po.get("receipt")}
        owner = PP.payment_id_owner(payment_id)
        if owner and owner != str(po.get("id")):
            return _reject(po, "payment_already_used", owner_order_id=owner)
        if owner == str(po.get("id")):
            return {"success": True, "duplicate": True, "order_id": po.get("id"),
                    "receipt": po.get("receipt")}
        if PP.order_expired(po):
            previous = copy.deepcopy(po)
            po["status"] = "expired"
            if not PP.save_ledger():
                po.clear()
                po.update(previous)
            return _reject(po, "expired")

        po_before = copy.deepcopy(po)
        state_before = PP.snapshot_fulfillment_state(po)
        po["payment_id"] = payment_id
        done = PP.fulfill_order(po, payment_id, via)
        if not done.get("ok"):
            po.clear()
            po.update(po_before)
            PP.restore_fulfillment_state(state_before)
            PP.save_ledger()
            return _reject(po, done.get("reason", "fulfillment_failed"))
        po["status"] = "paid"
        po["paid_at"] = _now()
        receipt = {"pay_order_id": po["id"], "payment_id": payment_id,
                   "amount": po["final_amount"], "purpose": PURPOSE, "ref": po["ref"],
                   "tsap_id": po["tsap_id"], "paid_at": po["paid_at"],
                   "provider": po.get("provider", ""), "via": via,
                   "detail": done.get("message_telugu", "")}
        po["receipt"] = receipt
        PP.remember_payment_receipt(payment_id, receipt)
        if not PP.save_ledger():
            po.clear()
            po.update(po_before)
            PP.restore_fulfillment_state(state_before)
            PP.save_ledger()
            return _reject(po, "persistence_failed")
        return {"success": True, "order_id": po["id"], "receipt": receipt,
                "membership": done.get("membership"),
                "message_en": "Membership active.",
                "message_telugu": "✅ సభ్యత్వం యాక్టివ్ అయింది."}


def confirm_return(order_id: str, payload: Dict[str, Any], tsap_id: str = "") -> Dict[str, Any]:
    """Handle the gateway's browser return. The signature, not the browser, decides."""
    po = get_order(order_id)
    if not po:
        return _reject(None, "unknown_order")
    if tsap_id and str(tsap_id).upper() != str(po.get("tsap_id")):
        return _reject(po, "wrong_owner")
    try:
        provider = PROV.get_provider(str(po.get("provider", "")))
    except PROV.ProviderNotConfigured as e:
        return _reject(po, "provider_not_configured", missing=list(e.missing))
    result = provider.verify_return(order_ref=str(po.get("id")), payload=payload or {})
    if not result.get("ok"):
        return _reject(po, result.get("reason", "verify_failed"),
                       provider_status=result.get("status", ""))
    provider_order = str(result.get("provider_order_id") or "")
    if provider_order and provider_order != str(po.get("provider_order_id") or ""):
        return _reject(po, "provider_order_mismatch")
    return _apply_verified(po, payment_id=result.get("provider_payment_id", ""),
                           amount_paise=result.get("amount_paise"),
                           currency=result.get("currency", ""),
                           status=result.get("status", ""), via="membership_return:" + str(po.get("provider")))


def handle_webhook(name: str, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
    """Gateway webhook: verify, find the order by provider order id, grant once."""
    if not enabled():
        return {"success": False, "reason": "disabled"}
    try:
        provider = PROV.get_provider(name)
    except PROV.ProviderNotConfigured as e:
        return {"success": False, "reason": "provider_not_configured", "missing": list(e.missing)}
    event = provider.parse_webhook(raw_body=raw_body or b"", headers=headers or {})
    if not event.get("ok"):
        return {"success": False, "reason": event.get("reason", "bad_signature")}
    provider_order = str(event.get("provider_order_id") or "")
    if not provider_order:
        return {"success": True, "ignored": True, "reason": "no_order_reference"}
    po = next((o for o in _orders()
               if o.get("purpose") == PURPOSE and str(o.get("provider")) == provider.name
               and str(o.get("provider_order_id") or "") == provider_order), None)
    if not po:
        return {"success": True, "ignored": True, "reason": "unknown_order"}

    status = str(event.get("status") or "").lower()
    if status == PROV.FAILED:
        with PP.ledger_lock(str(po.get("id"))):
            if str(po.get("status")) == "paid":
                return {"success": True, "duplicate": True, "order_id": po.get("id")}
            previous = copy.deepcopy(po)
            po["status"] = "failed"
            po["failed_at"] = _now()
            if not PP.save_ledger():
                po.clear()
                po.update(previous)
                return {"success": False, "reason": "persistence_failed"}
        return {"success": True, "order_id": po.get("id"), "status": "failed",
                "granted": False, "reason": "payment_failed"}
    if status in (PROV.PENDING, PROV.UNVERIFIED, ""):
        return {"success": True, "order_id": po.get("id"), "status": status or "pending",
                "granted": False, "reason": "not_captured"}

    result = _apply_verified(po, payment_id=event.get("provider_payment_id", ""),
                             amount_paise=event.get("amount_paise"),
                             currency=event.get("currency", ""),
                             status=status, via="membership_webhook:" + provider.name)
    result["granted"] = bool(result.get("success") and not result.get("duplicate"))
    return result


# ---------------------------------------------------------------------------
# refund: money back, then exactly this grant reversed
# ---------------------------------------------------------------------------
def refund(order_id: str, reason: str = "", admin_note: str = "") -> Dict[str, Any]:
    """Refund a paid membership and reverse its grant. Caller is admin-gated."""
    po = get_order(order_id)
    if not po:
        return {"success": False, "reason": "unknown_order"}
    with PP.ledger_lock(str(po.get("id"))):
        if str(po.get("status")) == "refunded":
            return {"success": True, "duplicate": True, "order_id": po.get("id"),
                    "refund_id": po.get("refund_id", "")}
        if str(po.get("status")) != "paid":
            return {"success": False, "reason": "not_paid", "status": po.get("status")}
        try:
            provider = PROV.get_provider(str(po.get("provider", "")))
        except PROV.ProviderNotConfigured as e:
            return {"success": False, "reason": "provider_not_configured", "missing": list(e.missing)}
        amount_paise = int(po.get("final_amount", 0) or 0) * 100
        if getattr(provider, "supports_refund", False):
            out = provider.refund(provider_payment_id=str(po.get("payment_id", "")),
                                  amount_paise=amount_paise, reason=reason)
            if not out.get("ok"):
                return {"success": False, "reason": out.get("reason", "refund_failed")}
            refund_id = str(out.get("refund_id", ""))
            via = str(po.get("provider", ""))
        else:
            if not str(admin_note or "").strip():
                return {"success": False, "reason": "note_required",
                        "message_en": "A manual refund needs a note (return reference) for the audit trail.",
                        "message_telugu": "Manual refund కి note కావాలి (audit కోసం)."}
            refund_id = "MANUAL:" + str(admin_note).strip()[:60]
            via = "manual"

        po_before = copy.deepcopy(po)
        state_before = PP.snapshot_fulfillment_state(po)
        po["status"] = "refunded"
        po["refunded_at"] = _now()
        po["refund_reason"] = str(reason or "customer_request")[:200]
        po["refund_id"] = refund_id
        po["refund_via"] = via
        reversal = PP.reverse_fulfillment(po)
        po["refund_reversal"] = reversal
        if not reversal.get("ok") or not PP.save_ledger():
            po.clear()
            po.update(po_before)
            PP.restore_fulfillment_state(state_before)
            PP.save_ledger()
            return {"success": False, "reason": "reversal_failed",
                    "message_en": "The refund was raised but the membership reversal could not be saved. Reconcile before retrying.",
                    "message_telugu": "Refund కొట్టారు కానీ సభ్యత్వం వెనక్కి తీసుకోవడం సేవ్ అవ్వలేదు. దయచేసి తనిఖీ చేయండి."}
        return {"success": True, "order_id": po.get("id"), "refund_id": refund_id,
                "reversed": reversal.get("reversed", [])}

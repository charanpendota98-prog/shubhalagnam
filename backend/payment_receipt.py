"""The member is sent a receipt when a payment succeeds.

/refund and the support bot both say "A receipt for every payment comes by email or WhatsApp"
(support_kb.py:366-367). Nothing sent one: the payment path fulfilled the benefit and never
called the mail channel. Same defect as the refund confirmation, one step earlier - and the
moment a member has just paid is the moment they are most likely to wonder whether it worked.

UNITS, CHECKED RATHER THAN ASSUMED: `final_amount` on a pay order is RUPEES. `create_order`
publishes `checkout_amount_paise = final_amount * 100`, the capture check compares the
provider's amount against `final_amount * 100`, and `razorpay_refund` takes `amount_rs` and
multiplies by 100 itself. So a receipt may print the figure, and the refund confirmation's
commit message saying the field was paise was wrong.

WHAT IT DOES NOT DO: it does not fail a payment. The money has already been taken when this
runs, so a mail failure is reported to the operator - in the admin/response field and the audit
log - and the member simply does not get mail. WhatsApp is not implemented as an outbound
channel in this codebase, so the receipt goes by email; the sentence that promises either is
satisfied by the one that exists, and the gap is named rather than papered over.
"""
from typing import Any, Dict, Optional

import email_channel

SENT = "sent"
NO_ADDRESS = "not_sent:no_address"
FAILED = "not_sent:"


def receipt_text(order: Dict[str, Any], member: Dict[str, Any]) -> str:
    amount = int(order.get("final_amount", 0) or 0)
    purpose = str(order.get("purpose") or "")
    ref = str(order.get("ref") or "")
    what = {"credits": "credits", "assisted": "assisted service"}.get(purpose, purpose or "purchase")
    lines = [
        "Payment received - thank you.",
        "",
        "Order: %s" % str(order.get("id") or ""),
        "Amount: Rs %d" % amount,
        "For: %s%s" % (what, (" (%s)" % ref) if ref else ""),
    ]
    if order.get("discount"):
        lines.append("Discount applied: Rs %d" % int(order.get("discount") or 0))
    if order.get("payment_id") or order.get("utr"):
        lines.append("Payment reference: %s" % (order.get("payment_id") or order.get("utr")))
    if member.get("credits") is not None:
        lines.append("Credit balance now: %s" % member.get("credits"))
    lines += [
        "",
        "Keep this message as your receipt. For a GST invoice, raise a ticket in the Help centre",
        "within 24 hours of the payment and send your GSTIN if you have one.",
        "",
        "%s" % email_channel.APP_NAME,
    ]
    return "\n".join(lines)


def send_payment_receipt(
    order: Optional[Dict[str, Any]],
    member: Optional[Dict[str, Any]],
    send=None,
) -> Dict[str, str]:
    """Send one receipt. Returns {status, detail}; never raises for a mail failure."""
    order = order or {}
    member = member or {}
    address = str(member.get("email") or "").strip().lower()
    if not address or "@" not in address:
        return {"status": NO_ADDRESS, "detail": "the paying member has no email address"}
    sender = send or email_channel.send_email
    subject = "%s - receipt for order %s" % (email_channel.APP_NAME, str(order.get("id") or ""))
    try:
        result = sender(address, subject, receipt_text(order, member))
    except Exception as exc:
        return {"status": FAILED + "exception:" + type(exc).__name__, "detail": str(exc)[:200]}
    if (result or {}).get("ok"):
        return {"status": SENT, "detail": str((result or {}).get("detail") or "")}
    return {"status": FAILED + str((result or {}).get("detail") or "unknown"), "detail": ""}

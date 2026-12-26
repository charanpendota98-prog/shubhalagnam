"""The member is told when a refund has gone through.

/refund has promised this for as long as it has existed - "Refund confirmation email is sent
to you" - and nothing sent it: neither refund endpoint called the mail channel, and the flow
has never run once because checkout is off. So the sentence described a system nobody built.

WHAT THIS DELIBERATELY DOES NOT DO: it does not change what the member is told about the
refund. By the time this runs the money has already moved, so a mail failure is reported to
the operator - in the admin response and the audit log - and the member simply does not get
mail. The alternative is a refund that looks failed because a mail provider was down, and an
operator refunding a second time because the first one looked broken.

It also does not print an amount. `final_amount` on the order is in paise in the Razorpay
path and the manual path carries an operator note instead, so a figure formatted here could
be wrong by a factor of a hundred in a mail about money. The order id and the refund
reference are the facts this module is sure of; the amount belongs on the member's receipt,
not in a sentence assembled from a field whose units depend on the rail.
"""
from typing import Any, Dict, Optional

import email_channel

SENT = "sent"
NO_ADDRESS = "not_sent:no_address"
FAILED = "not_sent:"


def confirmation_text(order_id: str, refund_id: str, refunded_at: str = "") -> str:
    lines = [
        "Your refund for order %s has been processed." % order_id,
        "",
        "Refund reference: %s" % (refund_id or "recorded on your order"),
    ]
    if refunded_at:
        lines.append("Processed: %s" % refunded_at)
    lines += [
        "",
        "Your plan benefits from that order have been reversed. If anything on your account",
        "still shows the old plan, reply through the Help centre and quote the reference above.",
        "",
        "%s" % email_channel.APP_NAME,
    ]
    return "\n".join(lines)


def send_refund_confirmation(
    order: Optional[Dict[str, Any]],
    member: Optional[Dict[str, Any]],
    refund_id: str = "",
    send=None,
) -> Dict[str, str]:
    """Send one confirmation. Returns {status, detail}; never raises for a mail failure.

    status is "sent", "not_sent:no_address", or "not_sent:<channel detail>". The caller is an
    admin endpoint: it puts the status in its own response and the audit log, which is how an
    operator sees that the mail did not go out without the member being told the refund failed.
    """
    order = order or {}
    member = member or {}
    address = str(member.get("email") or "").strip().lower()
    order_id = str(order.get("id") or order.get("order_id") or "").strip()
    if not address or "@" not in address:
        return {"status": NO_ADDRESS, "detail": "the order's member has no email address"}
    sender = send or email_channel.send_email
    subject = "%s - refund processed" % email_channel.APP_NAME
    try:
        result = sender(address, subject, confirmation_text(order_id, refund_id, str(order.get("refunded_at") or "")))
    except Exception as exc:  # a transport that raises is the same outcome as one that says no
        return {"status": FAILED + "exception:" + type(exc).__name__, "detail": str(exc)[:200]}
    if (result or {}).get("ok"):
        return {"status": SENT, "detail": str((result or {}).get("detail") or "")}
    return {"status": FAILED + str((result or {}).get("detail") or "unknown"), "detail": ""}

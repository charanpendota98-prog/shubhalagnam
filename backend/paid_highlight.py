"""Paid highlight: re-post a consented profile as a highlighted post after payment.

The ask (Cherry, 2026-12-17): a member who pays an amount gets their profile
highlighted and posted again. No payment gateway is live for this merchant, so
this module is wired but off. It can be called, it says exactly which gate
refused, and it never posts, queues, or claims a payment happened.

Gates, in order, all fail-closed:

  1. ``COMMUNITY_CHANNEL_HIGHLIGHT`` (default off) - the operator switch.
  2. The gateway. ``PAYMENT_GATEWAY_LIVE`` defaults to false because no provider
     has approved this merchant; a request never proves a payment.
  3. A verified payment record. There is no verified-payment store yet, so
     ``payment_verified`` answers False. No price, amount or currency is invented
     here; the operator supplies those with the gateway.
  4. The member's stored opt-in in ``channel_consent``. A paid highlight is still
     a public post, so it needs the same consent a free post needs.
"""
from __future__ import annotations

import os
from typing import Dict, Optional

FLAG_ENV = "COMMUNITY_CHANNEL_HIGHLIGHT"
GATEWAY_ENV = "PAYMENT_GATEWAY_LIVE"
HIGHLIGHT_MARKER = "⭐ Highlighted profile"


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def enabled() -> bool:
    """Whether the paid-highlight feature is switched on at all (default off)."""
    return _env_bool(FLAG_ENV, False)


def gateway_live() -> bool:
    """Whether a payment gateway is actually live for this merchant.

    Default false: Razorpay and Cashfree both declined matrimony, so there is no
    live provider and nothing may be treated as paid.
    """
    return _env_bool(GATEWAY_ENV, False)


def payment_verified(payment_reference: object) -> bool:
    """Whether this payment reference is a verified, settled payment.

    No verified-payment store exists yet, so the answer is always False. When the
    gateway lands, this single function is the one to replace with a lookup
    against its signed webhook records; nothing else in this module changes.
    """
    return False


def build_highlight_caption(profile: Dict, tsap_id: str) -> str:
    """The highlighted post body: the normal masked caption plus one clear marker."""
    from channels_config import build_caption
    return f"{HIGHLIGHT_MARKER}\n{build_caption(profile or {}, tsap_id)}"


def request_highlight(tsap_id: str, payment_reference: object = "") -> Dict:
    """Ask for a paid highlight. Returns the refusal, never a post."""
    import channel_consent

    if not enabled():
        return {"posted": False, "queued": False, "reason": "highlight_disabled",
                "note": f"{FLAG_ENV} is off; no highlight post was built."}
    if not gateway_live():
        return {"posted": False, "queued": False, "reason": "payment_gateway_not_live",
                "note": "No payment gateway is live for this merchant, so nothing can be paid or highlighted."}
    if not payment_verified(payment_reference):
        return {"posted": False, "queued": False, "reason": "payment_not_verified",
                "note": "There is no verified payment for this reference; a request is not proof of payment."}
    if not channel_consent.is_granted(tsap_id):
        return {"posted": False, "queued": False, "reason": "community_channel_consent_missing",
                "note": "The member has not opted in to community-channel posting; a payment does not supply that consent."}
    return {"posted": False, "queued": False, "reason": "highlight_posting_not_implemented",
            "note": "All gates are open; the highlight post itself still has to be wired to the queue."}


async def repost_as_highlight(profile: Dict, tsap_id: str, payment_reference: object = "",
                              photo_path: Optional[str] = None) -> Dict:
    """Repost a consented profile as a highlight once every gate above is open.

    Today this returns the same refusal ``request_highlight`` returns, because a
    gate is always closed. It exists so the payment path has one call site to
    wire, and so a future change cannot quietly post without consent.
    """
    refusal = request_highlight(tsap_id, payment_reference)
    if refusal.get("posted") is not True:
        return refusal
    import publisher  # local import: publisher imports this module's siblings
    return await publisher.publish_profile(profile, tsap_id, photo_path=photo_path)

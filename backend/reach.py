"""How do we actually reach this member?

One question, one answer, asked by every caller instead of each caller deciding for itself.
Tonight's finding was that nineteen call sites wrote to the WhatsApp queue, the queue refuses
everything when WHATSAPP_MODE is off, and not one of them had a second channel behind the gate -
so an interest request reached the person it was for by no channel at all.

`available_channels` returns the channels that can work for this member, in the order they should
be tried. `deliver` tries them and reports which one carried the message, so a caller records the
truth instead of an intention. WhatsApp first because it is the product's normal channel; email
second because it is the only other one this deployment can send.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import email_channel

CHANNEL_WHATSAPP = "whatsapp"
CHANNEL_EMAIL = "email"


def _email_of(member: Dict[str, Any]) -> str:
    addr = str((member or {}).get("email") or "").strip()
    return addr if "@" in addr else ""


def _phone_of(member: Dict[str, Any]) -> str:
    return str((member or {}).get("phone") or "").strip()


def available_channels(member: Dict[str, Any], wa_mode: str) -> List[str]:
    """Channels that can actually carry a message to this member right now, best first.

    A phone is only a channel when the WhatsApp queue is live: with wa_mode off the queue takes
    nothing, so listing whatsapp would be the same false promise this module exists to remove.
    """
    out: List[str] = []
    if str(wa_mode or "off").strip().lower() in ("bridge", "cloud_api") and _phone_of(member):
        out.append(CHANNEL_WHATSAPP)
    if _email_of(member):
        out.append(CHANNEL_EMAIL)
    return out


def deliver(member: Dict[str, Any], text: str, *, wa_mode: str, subject: str = "",
            kind: str = "", priority: int = 0, image_id: str = "",
            image_path: Optional[str] = None) -> Dict[str, Any]:
    """Send one message to one member over the first channel that works. Never raises.

    Returns {"channels": [...], "channel": "whatsapp"|"email"|"", "sent": bool, "detail": {...}}
    so the caller can record which channel carried it, or that none could. WhatsApp is queued
    rather than delivered, so its "sent" means queued - the detail says so and the caller should
    keep saying "queued, delivery not guaranteed" for that channel.
    """
    channels = available_channels(member, wa_mode)
    result: Dict[str, Any] = {"channels": channels, "channel": "", "sent": False, "detail": {}}
    if not channels:
        result["detail"] = {"reason": "no_reachable_channel"}
        return result

    if CHANNEL_WHATSAPP in channels:
        try:
            import publisher  # local import: publisher is heavy and not needed for the email path
            plan = publisher.enqueue_whatsapp([_phone_of(member)], text, image_id=image_id,
                                               image_path=image_path, priority=priority, kind=kind)
        except Exception as exc:  # noqa: BLE001 - a queue failure must fall through to email
            plan = {"queued": False, "reason": "queue_error:%s" % str(exc)[:60]}
        if plan.get("queued"):
            result.update({"channel": CHANNEL_WHATSAPP, "sent": True, "detail": plan})
            return result
        result["detail"]["whatsapp"] = plan

    if CHANNEL_EMAIL in channels:
        to = _email_of(member)
        try:
            res = email_channel.send_email(to, subject or "Mana Vivaha", text)
        except Exception as exc:  # noqa: BLE001 - never raise into a caller's request path
            res = {"ok": False, "detail": str(exc)[:120]}
        ok = bool((res or {}).get("ok"))
        result["detail"]["email"] = {"ok": ok, "to": to, "detail": str((res or {}).get("detail") or "")[:120]}
        if ok:
            result.update({"channel": CHANNEL_EMAIL, "sent": True})
        return result

    return result

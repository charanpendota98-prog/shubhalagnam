"""
📱🌊 WAVE 18 — FREE OTP CHANNELS (multi-channel sender + fallback chain)
============================================================================
"OTP free ga ela pampali?" — options (India, honest):
  1. WHATSAPP (own session/bridge) — FREE ✅ (mana WA bridge worker unna session nunchi)
     → WHATSAPP_MODE=bridge + bridge connected → priority-0 fast lane (60–120s gap).
  2. TELEGRAM (linked users) — FREE ✅ (mana bot nunchi linked chat_id ki DM)
     → BOT_TOKEN + user /link chesi unte.
  3. SMS provider (MSG91/Fast2SMS) — trial FREE, tarvata ~₹0.15/SMS (env keys unte).

Priority: OTP_CHANNELS env (default "wa,telegram,sms"). First success wins.
If no configured delivery channel succeeds, OTP delivery fails closed; codes are never returned to the client.
Returns {ok, channel, detail} — channel ∈ wa|telegram|sms|none.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

OTP_TEXT = "మన వివాహ OTP: {code} (10 min valid). ఎవరికీ చెప్పకండి 🙏"


def _wa_send(phone: str, text: str) -> Dict[str, Any]:
    """WhatsApp bridge queue (FREE — own session). priority=0 fast lane."""
    try:
        from publisher import enqueue_whatsapp  # lazy (circular import avoid)
    except Exception as e:
        return {"ok": False, "detail": f"wa_import:{str(e)[:60]}"}
    try:
        r = enqueue_whatsapp([phone], text, priority=0, kind="otp")
        if r.get("queued"):
            return {"ok": True, "detail": f"wa_queue:{r.get('queued_total', 0)}"}
        return {"ok": False, "detail": str(r.get("reason", "wa_off"))}
    except Exception as e:
        return {"ok": False, "detail": f"wa_err:{str(e)[:60]}"}


def _telegram_send(phone: str, text: str, users: Optional[List[Dict]] = None) -> Dict[str, Any]:
    """Telegram DM to linked chat (FREE). Needs BOT_TOKEN + /link చేసిన user."""
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        return {"ok": False, "detail": "no_bot_token"}
    chat_id = ""
    try:
        for u in (users or []):
            if str(u.get("phone", "")) == str(phone):
                chat_id = str(u.get("telegram_chat_id", "") or u.get("chat_id", ""))
                break
    except Exception:
        pass
    if not chat_id:
        return {"ok": False, "detail": "not_linked (/link చెయ్యండి)"}
    try:
        import urllib.request
        import urllib.parse
        import json
        data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                     data=data, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            j = json.load(resp)
        if j.get("ok"):
            return {"ok": True, "detail": f"tg_chat:{chat_id[-4:]}"}
        return {"ok": False, "detail": f"tg_api:{str(j)[:60]}"}
    except Exception as e:
        return {"ok": False, "detail": f"tg_err:{str(e)[:60]}"}


def _email_send(phone: str, text: str, users: Optional[List[Dict]] = None) -> Dict[str, Any]:
    """Email OTP to the member's VERIFIED email (WAVE 22). Needs email_verified=True."""
    try:
        for u in (users or []):
            if str(u.get("phone", "")) == str(phone):
                addr = str(u.get("email", "") or "").strip().lower()
                if not addr or not u.get("email_verified"):
                    return {"ok": False, "detail": "no_verified_email"}
                try:
                    from email_channel import send_email, APP_NAME
                except Exception as e:
                    return {"ok": False, "detail": f"email_import:{str(e)[:60]}"}
                r = send_email(addr, APP_NAME + " OTP", text)
                return {"ok": bool(r.get("ok")), "detail": str(r.get("detail", ""))}
        return {"ok": False, "detail": "user_not_found"}
    except Exception as e:
        return {"ok": False, "detail": f"email_err:{str(e)[:60]}"}


def _sms_delivery_id(body: str) -> str:
    """The provider's own id for the message, when the body carries one."""
    text = (body or "").strip()
    if not text:
        return ""
    try:
        import json as _json
        data = _json.loads(text)
    except Exception:
        data = None
    if isinstance(data, dict):
        for key in ("request_id", "message_id", "id", "messageId"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
            if isinstance(value, (int, float)):
                return str(value)
        return ""
    # MSG91 answers with a bare message id; Fast2SMS with a request id.
    if len(text) <= 64 and " " not in text and text.isalnum():
        return text
    return ""


def _sms_send(phone: str, text: str) -> Dict[str, Any]:
    """SMS provider (MSG91/Fast2SMS) — env keys ఉంటే మాత్రమే (trial free)."""
    key = os.getenv("MSG91_KEY", "").strip() or os.getenv("FAST2SMS_KEY", "").strip()
    if not key:
        return {"ok": False, "detail": "no_sms_key (MSG91_KEY/FAST2SMS_KEY పెట్టండి)"}
    sender = os.getenv("SMS_SENDER", "MNVIVH").strip() or "MNVIVH"
    route = os.getenv("SMS_ROUTE", "4").strip() or "4"
    try:
        import urllib.request
        import urllib.parse
        if os.getenv("MSG91_KEY", "").strip():
            url = ("https://api.msg91.com/api/sendhttp.php?authkey=" + urllib.parse.quote(key)
                   + "&mobiles=91" + urllib.parse.quote(phone)
                   + "&message=" + urllib.parse.quote(text)
                   + "&sender=" + urllib.parse.quote(sender) + "&route=" + urllib.parse.quote(route)
                   + "&DLT_TE_ID=" + urllib.parse.quote(os.getenv("MSG91_TEMPLATE", "")))
        else:
            url = ("https://www.fast2sms.com/dev/bulkV2?authorization=" + urllib.parse.quote(key)
                   + "&message=" + urllib.parse.quote(text) + "&language=english&route=q"
                   + "&numbers=91" + urllib.parse.quote(phone))
        req = urllib.request.Request(url, method="GET",
                                     headers={"User-Agent": "manavivaha-otp/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            body = resp.read()[:300].decode("utf-8", "replace")
        if resp.status != 200 or "error" in body.lower():
            return {"ok": False, "detail": f"sms_api:{body[:60]}"}
        # A 200 is not a delivery. Call it sent only when the body carries an id
        # we can point at later; otherwise say unconfirmed, because the old
        # "no error in the body" test told the member the code was sent while
        # the trace recorded a healthy send for a message that never left.
        ident = _sms_delivery_id(body)
        if ident:
            return {"ok": True, "detail": f"sms_id:{ident[:24]}"}
        # The instinct here will be to relax this: widen what counts as success
        # until the unconfirmed count goes away. Do not. The right move when a
        # real send comes back unconfirmed is to log the body and teach the
        # parser the shape the provider actually returns; relaxing the rule just
        # moves the lie back into the trace, which is where it was found.
        return {"ok": False, "unconfirmed": True, "detail": f"sms_unconfirmed:{body[:60]}"}
    except Exception as e:
        return {"ok": False, "detail": f"sms_err:{str(e)[:60]}"}


# Every name send_otp() knows how to attempt. A name outside this set is
# skipped by the dispatch below, which makes a typo in OTP_CHANNELS behave
# exactly like configuring nothing at all: phone verification silently off, with
# no error anywhere. The probe exists to tell those two states apart.
CHANNEL_ALIASES = {"wa": "wa", "whatsapp": "wa", "telegram": "telegram", "tg": "telegram",
                   "email": "email", "sms": "sms"}


def configured_channels() -> List[str]:
    """The raw OTP_CHANNELS entries, in order, exactly as configured."""
    return [c.strip().lower() for c in os.getenv("OTP_CHANNELS", "wa,telegram,sms").split(",") if c.strip()]


def channel_readiness() -> Dict[str, Any]:
    """What can be attempted right now, without attempting anything.

    Reads environment only: no network, no send, no state change. Each configured
    name comes back recognised or not, and ready or not with a reason, so an
    operator can tell "nobody configured a channel" from "a channel name is
    misspelt" from "the channel is configured and missing a key".
    """
    configured = configured_channels()
    recognised: List[str] = []
    unknown: List[str] = []
    ready: List[str] = []
    not_ready: Dict[str, str] = {}
    for name in configured:
        canonical = CHANNEL_ALIASES.get(name)
        if not canonical:
            unknown.append(name)
            continue
        if canonical not in recognised:
            recognised.append(canonical)
        if canonical in ready or canonical in not_ready:
            continue
        ok, reason = _channel_ready(canonical)
        if ok:
            ready.append(canonical)
        else:
            not_ready[canonical] = reason
    return {"configured": configured, "recognised": recognised, "unknown": unknown,
            "ready": ready, "not_ready": not_ready,
            "can_attempt_send": bool(ready)}


def _channel_ready(channel: str) -> tuple:
    if channel == "wa":
        mode = os.getenv("WHATSAPP_MODE", "off").strip().lower()
        if mode not in ("bridge", "cloud_api"):
            return False, f"WHATSAPP_MODE={mode or 'off'}"
        if mode == "bridge" and not os.getenv("WHATSAPP_BRIDGE_URL", "").strip():
            return False, "WHATSAPP_BRIDGE_URL missing"
        return True, ""
    if channel == "telegram":
        if not os.getenv("BOT_TOKEN", "").strip():
            return False, "BOT_TOKEN missing"
        return True, ""
    if channel == "email":
        mode = os.getenv("EMAIL_MODE", "off").strip().lower()
        if mode not in ("resend", "on", "live"):
            return False, f"EMAIL_MODE={mode or 'off'}"
        if not os.getenv("RESEND_API_KEY", "").strip():
            return False, "RESEND_API_KEY missing"
        return True, ""
    if channel == "sms":
        if os.getenv("MSG91_KEY", "").strip():
            if not os.getenv("MSG91_TEMPLATE", "").strip():
                return False, "MSG91_TEMPLATE missing (DLT template id)"
            return True, ""
        if os.getenv("FAST2SMS_KEY", "").strip():
            return True, ""
        return False, "MSG91_KEY / FAST2SMS_KEY missing"
    return False, "unknown_channel"


def send_otp(phone: str, code: str, users: Optional[List[Dict]] = None) -> Dict[str, Any]:
    """Try configured delivery channels only; never expose the OTP as a fallback."""
    text = OTP_TEXT.format(code=code)
    order = configured_channels()
    tried: Dict[str, str] = {}
    unknown: List[str] = []
    for ch in order:
        if ch in ("wa", "whatsapp"):
            result = _wa_send(phone, text)
        elif ch in ("telegram", "tg"):
            result = _telegram_send(phone, text, users)
        elif ch == "email":
            result = _email_send(phone, text, users)
        elif ch == "sms":
            result = _sms_send(phone, text)
        else:
            # Keep the misspelt name rather than dropping it: "no channel
            # configured" and "a channel name nobody recognises" are different
            # operator mistakes and only one of them looks like a decision.
            unknown.append(ch)
            continue
        tried[ch] = str(result.get("detail", ""))
        if result.get("ok"):
            return {"ok": True, "channel": ch if ch != "tg" else "telegram",
                    "detail": result.get("detail", ""), "tried": tried, "unknown": unknown}
        if result.get("unconfirmed"):
            return {"ok": False, "unconfirmed": True,
                    "channel": ch if ch != "tg" else "telegram",
                    "detail": result.get("detail", ""), "tried": tried, "unknown": unknown}
    detail = "no_channel_configured" if not unknown else f"unknown_channel:{','.join(unknown)[:40]}"
    return {"ok": False, "channel": "none", "detail": detail, "tried": tried, "unknown": unknown}


CHANNEL_TELUGU = {
    "wa": "📲 WhatsApp లో OTP పంపించాం (FREE)",
    "telegram": "✈️ Telegram lo OTP pampinchaam (FREE)",
    "email": "📧 Email lo OTP pampinchaam (FREE)",
    "sms": "📩 SMS lo OTP pampinchaam",
    "none": "⚠️ OTP channel configure కాలేదు — support కి చెప్పండి",
}

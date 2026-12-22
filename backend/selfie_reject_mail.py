"""
🤳 SELFIE REJECTION EMAIL — tell the member their selfie was not approved.

The photo rejection email's twin, and deliberately separate: the two decisions live on
different screens, so they point at different places. A rejected profile photo is fixed
in the photo card on /me; a rejected selfie is fixed in the selfie card on /verify,
which already shows the reviewer's reason with a "Verify with a live selfie" control
directly under it.

Rules it keeps, the same as the photo message:
  * one decision, one email - the revision is stamped on the member record;
  * the reason is the one the reviewer picked, read back from `selfie_reason_te` /
    `selfie_reason`, i.e. the same sentence the member's own screen shows;
  * verified addresses only, and a member with no address is a skip that is reported,
    never a silent failure;
  * the words in the email match the control on the screen it links to, so the member
    arrives recognising the thing they were told to press.
"""
from __future__ import annotations

from typing import Any, Dict

import email_channel
from photo_reject_mail import SITE, SUPPORT_EMAIL, TELUGU_GENERIC_REASON, has_telugu

SELFIE_ANCHOR = "verify-selfie"


def replace_selfie_url(lang: str = "te") -> str:
    path = "/en/verify" if str(lang).lower() == "en" else "/verify"
    return f"{SITE}{path}#{SELFIE_ANCHOR}"


def reject_subject() -> str:
    return "మీ సెల్ఫీ approve కాలేదు (selfie not approved)"


def _mask(address: str) -> str:
    addr = str(address or "").strip()
    if "@" not in addr:
        return ""
    local, _, domain = addr.partition("@")
    return f"{local[:1]}***@{domain}"


def reject_email_text(user: Dict[str, Any], reason_en: str, reason_te: str) -> str:
    name = str(user.get("full_name") or "").strip()
    greet = f"నమస్కారం {name} గారు," if name else "నమస్కారం,"
    te_reason = str(reason_te or "").strip()
    en_reason = str(reason_en or "").strip()
    if not has_telugu(te_reason):
        te_reason = TELUGU_GENERIC_REASON
    if not en_reason:
        en_reason = "The selfie was not approved."

    te_lines = [
        greet,
        "",
        "మీరు పంపిన సెల్ఫీని మా టీమ్ చూసింది. ఆ సెల్ఫీని approve చేయలేదు.",
        "",
        f"కారణం: {te_reason}",
        "",
        "మీరు ఇప్పుడు ఏం చేయాలి:",
        f"1. ఈ లింక్ తెరవండి: {replace_selfie_url('te')}",
        '2. "లైవ్ సెల్ఫీతో వెరిఫై చేయండి" నొక్కి కొత్త సెల్ఫీ తీయండి.',
        "3. ఆ సెల్ఫీని మళ్లీ మా టీమ్ చూస్తుంది.",
        "",
        "కొత్త సెల్ఫీ approve అయ్యే వరకు మీ ప్రొఫైల్‌లో సెల్ఫీ బ్యాడ్జ్ ఉండదు. మీ ప్రొఫైల్ ఫోటోకి ఇది వర్తించదు.",
    ]
    en_lines = [
        "English",
        "",
        "Your selfie was not approved.",
        "",
        f"Reason: {en_reason}",
        "",
        "What to do next:",
        f"1. Open this link: {replace_selfie_url('en')}",
        '2. Tap "Verify with a live selfie" and take a new selfie.',
        "3. Our team reviews it again.",
        "",
        "Until the new selfie is approved, your profile shows no selfie badge. This does not affect your profile photo.",
    ]
    tail = []
    if SUPPORT_EMAIL:
        tail = ["", f"సహాయం కావాలంటే {SUPPORT_EMAIL} కి రాయండి. / Need help? Write to {SUPPORT_EMAIL}."]
    footer = ["", "--",
              f"This message is about your own selfie submission on {email_channel.APP_NAME}. "
              "It was sent because this address is on your account."]
    return "\n".join(te_lines + ["", "--"] + en_lines + tail + footer)


def send_reject_email(user: Dict[str, Any]) -> Dict[str, Any]:
    to = str(user.get("email") or "").strip().lower()
    if "@" not in to:
        return {"ok": False, "detail": "no_address", "to": "", "fatal": False}
    if user.get("email_verified") is not True:
        return {"ok": False, "detail": "unverified_address", "to": _mask(to), "fatal": False}
    reason_te = str(user.get("selfie_reason_te") or "").strip()
    reason_en = str(user.get("selfie_reason") or "").strip()
    text = reject_email_text(user, reason_en, reason_te)
    sent = email_channel.send_email(to, reject_subject(), text)
    if not sent.get("ok"):
        return {"ok": False, "detail": str(sent.get("detail") or "send_failed"),
                "to": _mask(to), "fatal": True}
    return {"ok": True, "detail": str(sent.get("detail") or "sent"),
            "to": _mask(to), "fatal": False, "text": text}

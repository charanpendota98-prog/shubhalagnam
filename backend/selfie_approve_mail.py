"""
✅ SELFIE APPROVAL EMAIL — tell the member their selfie was verified.

The same asymmetry as the profile photo, one screen over: a rejected selfie emails the
member, an approved one told them nothing, so the only selfie mail that existed was bad
news.

The body is NOT the photo body with a word changed, because there is nothing new to see
on the profile afterwards. What a member needs to know is what the badge means and what
it does not: a human compared their selfie with their profile photo, the badge shows on
their profile, and it is not an identity check.

Rules, identical to the photo approval: one email per approval EVENT (`selfie_approve_seq`),
verified addresses only, and never fail-loud - an approval that cannot be emailed still
stands.
"""
from __future__ import annotations

from typing import Any, Dict

import email_channel
from photo_reject_mail import SITE, SUPPORT_EMAIL

VERIFY_ANCHOR = "verify-selfie"


def verify_url(lang: str = "te") -> str:
    path = "/en/verify" if str(lang).lower() == "en" else "/verify"
    return f"{SITE}{path}#{VERIFY_ANCHOR}"


def approve_subject() -> str:
    return "మీ సెల్ఫీ వెరిఫై అయ్యింది (selfie verified)"


def _mask(address: str) -> str:
    addr = str(address or "").strip()
    if "@" not in addr:
        return ""
    local, _, domain = addr.partition("@")
    return f"{local[:1]}***@{domain}"


def approve_email_text(user: Dict[str, Any]) -> str:
    name = str(user.get("full_name") or "").strip()
    greet = f"నమస్కారం {name} గారు," if name else "నమస్కారం,"
    te_lines = [
        greet,
        "",
        "మీరు పంపిన సెల్ఫీని మా టీమ్ చూసింది. అది మీ ప్రొఫైల్ ఫోటోతో సరిపోలింది.",
        "",
        "దీని అర్థం ఏంటి:",
        "1. మీ ప్రొఫైల్‌లో \"లైవ్ సెల్ఫీ సరిపోలిక\" బ్యాడ్జ్ కనిపిస్తుంది.",
        "2. మీ ప్రొఫైల్ చూసే సభ్యులు ఆ బ్యాడ్జ్ చూస్తారు — మీ సెల్ఫీని మనిషి పరిశీలించారని అది చెబుతుంది.",
        "3. ఇది మీ గుర్తింపు (identity) తనిఖీ కాదు, మీ ప్రొఫైల్‌లోని ఇతర వివరాలను వెరిఫై చేయదు.",
        "",
        f"మీ వెరిఫికేషన్ స్టేటస్ ఇక్కడ చూడవచ్చు: {verify_url('te')}",
    ]
    en_lines = [
        "English",
        "",
        "Your selfie was reviewed and it matches your profile photo.",
        "",
        "What that means:",
        '1. A "Live Selfie Match" badge now shows on your profile.',
        "2. Members viewing your profile see that badge - it says a person checked your selfie.",
        "3. It is not an identity check, and it does not verify the other details on your profile.",
        "",
        f"You can see your verification status here: {verify_url('en')}",
    ]
    tail = []
    if SUPPORT_EMAIL:
        tail = ["", f"సహాయం కావాలంటే {SUPPORT_EMAIL} కి రాయండి. / Need help? Write to {SUPPORT_EMAIL}."]
    footer = ["", "--",
              f"This message is about your own selfie submission on {email_channel.APP_NAME}. "
              "It was sent because this address is on your account."]
    return "\n".join(te_lines + ["", "--"] + en_lines + tail + footer)


def send_approve_email(user: Dict[str, Any]) -> Dict[str, Any]:
    to = str(user.get("email") or "").strip().lower()
    if "@" not in to:
        return {"ok": False, "detail": "no_address", "to": "", "fatal": False}
    if user.get("email_verified") is not True:
        return {"ok": False, "detail": "unverified_address", "to": _mask(to), "fatal": False}
    text = approve_email_text(user)
    sent = email_channel.send_email(to, approve_subject(), text)
    if not sent.get("ok"):
        return {"ok": False, "detail": str(sent.get("detail") or "send_failed"),
                "to": _mask(to), "fatal": False}
    return {"ok": True, "detail": str(sent.get("detail") or "sent"),
            "to": _mask(to), "fatal": False, "text": text}

"""
✅ PHOTO APPROVAL EMAIL — tell the member their photo was approved.

Why this exists: the site emailed a member when a photo was rejected and never when it
was approved. So the only email this system ever sent about a photo decision was bad
news, and an approved member - the outcome everyone wants - heard nothing, had to
remember to come back, and had no reason to believe anything had happened.

Rules, mirroring the rejection message with one deliberate difference:
  * one email per APPROVAL EVENT, not per revision. Approve, un-approve, re-approve is
    two approvals and two emails; a retried call for the same decision is one.
  * the same verified-address gate: an unverified address may belong to somebody else.
  * NOT fail-loud. A rejection that cannot be sent is rolled back, because recording it
    would leave the member untold about a decision against them. An approval that cannot
    be sent must still stand: refusing an approval because a mail provider is down would
    be worse than a member who is not told.
"""
from __future__ import annotations

from typing import Any, Dict

import email_channel
from photo_reject_mail import SITE, SUPPORT_EMAIL, has_telugu  # noqa: F401  (shared register rules)

APPROVED_ANCHOR = "me-photo_url"


def profile_url(lang: str = "te") -> str:
    """The member's own account page, where the approved photo and their profile live."""
    return f"{SITE}{'/en/me' if str(lang).lower() == 'en' else '/me'}"


def approve_subject() -> str:
    return "మీ ప్రొఫైల్ ఫోటో approve అయ్యింది (photo approved)"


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
        "మీరు పంపిన ప్రొఫైల్ ఫోటోను మా టీమ్ చూసింది. ఆ ఫోటో approve అయ్యింది.",
        "",
        "ఇప్పుడు ఏం జరుగుతుంది:",
        f"1. మీ ఫోటో మీ ప్రొఫైల్‌లో కనిపిస్తుంది: {profile_url('te')}",
        "2. మీరు ఎంచుకున్న గోప్యత సెట్టింగ్ ప్రకారం మాత్రమే ఇతర సభ్యులు మీ ప్రొఫైల్ చూస్తారు.",
        "3. ఫోటో మార్చాలంటే అదే పేజీలో \"ఫోటో మార్చండి\" నొక్కండి.",
    ]
    en_lines = [
        "English",
        "",
        "Your profile photo was reviewed and approved.",
        "",
        "What happens now:",
        f"1. Your photo appears on your profile: {profile_url('en')}",
        "2. Other members see your profile only as far as your privacy choice allows.",
        '3. To change it, tap "Replace photo" on the same page.',
    ]
    tail = []
    if SUPPORT_EMAIL:
        tail = ["", f"సహాయం కావాలంటే {SUPPORT_EMAIL} కి రాయండి. / Need help? Write to {SUPPORT_EMAIL}."]
    footer = ["", "--",
              f"This message is about your own photo submission on {email_channel.APP_NAME}. "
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
        # Recorded and reported, never fatal: the approval stands either way.
        return {"ok": False, "detail": str(sent.get("detail") or "send_failed"),
                "to": _mask(to), "fatal": False}
    return {"ok": True, "detail": str(sent.get("detail") or "sent"),
            "to": _mask(to), "fatal": False, "text": text}

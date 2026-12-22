"""
📷 PHOTO REJECTION EMAIL — tell the member their photo was not approved.

Why this exists: a rejected photo used to be silent. The reason was stored and
shown on the member's own photo screen, but nothing told them to come back, so a
member who did not revisit learned nothing and stayed photoless believing they
were still waiting. This module composes and sends that one message.

Rules it keeps:
  * One rejection, one email. The decision's revision is stamped on the member
    record, so a repeated call for the same revision sends nothing.
  * The reason is the one the reviewer picked, read back from the member record
    (`photo_reason_te` / `photo_reason`) - the same text the member's own screen
    shows. Nothing is re-worded here.
  * Both languages in one message. The site does not store a per-member language
    (the preference lives in localStorage + the mv_lang cookie), so the message
    is Telugu first with the English below it, and each block links to its own
    locale of the replace-photo screen.
  * Fail loud. `send_email` returning not-ok is reported as a fatal failure so the
    caller can refuse the decision instead of recording a rejection nobody was
    told about.
  * Verified addresses only. An unverified address may have been typed by somebody
    else, and a message here would tell whoever holds it that this person has a
    profile on a matrimony site. That is a disclosure that cannot be taken back; the
    member loses a notification, not the information, because the same reason is on
    their own photo screen. The skip is reported and recorded, never silent.
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict

import email_channel

SITE = (os.getenv("SITE_URL", "https://manavivaha.in") or "https://manavivaha.in").rstrip("/")
SUPPORT_EMAIL = (os.getenv("SUPPORT_EMAIL", "manavivaha@gmail.com") or "").strip()

# The photo block on the member's own screen. `id="me-photo_url"` is the anchor
# that block already carries (frontend/src/app/(telugu)/me/page-client.tsx), and
# /en/me renders the same screen in English.
REPLACE_PHOTO_ANCHOR = "me-photo_url"
TELUGU_GENERIC_REASON = "ఈ ఫోటో approve కాలేదు — మీ clear original ఫోటో మళ్లీ పంపండి"

_TELUGU_RANGE = re.compile(r"[\u0C00-\u0C7F]")


def has_telugu(text: str) -> bool:
    """True when the string actually contains Telugu letters.

    Staff presets always carry Telugu. A reason typed by an API caller may not,
    and Latin letters sitting inside a Telugu sentence are a defect on this site,
    so such a reason is not allowed to occupy the Telugu line.
    """
    return bool(_TELUGU_RANGE.search(str(text or "")))


def replace_photo_url(lang: str = "te") -> str:
    path = "/en/me" if str(lang).lower() == "en" else "/me"
    return f"{SITE}{path}#{REPLACE_PHOTO_ANCHOR}"


def reject_subject() -> str:
    return "మీ ప్రొఫైల్ ఫోటో approve కాలేదు (photo not approved)"


def _mask(address: str) -> str:
    """A mailbox the owner can recognise without writing the full address into a log."""
    addr = str(address or "").strip()
    if "@" not in addr:
        return ""
    local, _, domain = addr.partition("@")
    head = local[:1] if local else ""
    return f"{head}***@{domain}"


def _name(user: Dict[str, Any]) -> str:
    return str(user.get("full_name") or "").strip()


def reject_email_text(user: Dict[str, Any], reason_en: str, reason_te: str) -> str:
    """The whole message, verbatim, in the order the member reads it."""
    name = _name(user)
    greet = f"నమస్కారం {name} గారు," if name else "నమస్కారం,"
    te_reason = str(reason_te or "").strip()
    en_reason = str(reason_en or "").strip()
    if not has_telugu(te_reason):
        # Keep the Telugu line Telugu. The caller's words still reach the member
        # in the English block, so nothing the reviewer chose is lost.
        te_reason = TELUGU_GENERIC_REASON
    if not en_reason:
        en_reason = "The photo was not approved."

    te_lines = [
        greet,
        "",
        "మీరు పంపిన ప్రొఫైల్ ఫోటోను మా టీమ్ చూసింది. ఆ ఫోటోను approve చేయలేదు.",
        "",
        f"కారణం: {te_reason}",
        "",
        "మీరు ఇప్పుడు ఏం చేయాలి:",
        "1. మీ అసలు ఫోటో ఎంచుకోండి — మీరు ఒక్కరే, ముఖం స్పష్టంగా కనిపించాలి.",
        f"2. ఈ లింక్ తెరవండి: {replace_photo_url('te')}",
        '3. "మరో ఫోటో అప్‌లోడ్ చేయండి" నొక్కి కొత్త ఫోటో పంపండి.',
        "",
        "కొత్త ఫోటో మళ్లీ మా టీమ్ చూస్తుంది. Approve అయ్యే వరకు మీ ప్రొఫైల్‌లో ఫోటో కనిపించదు.",
    ]
    en_lines = [
        "English",
        "",
        "Your profile photo was not approved.",
        "",
        f"Reason: {en_reason}",
        "",
        "What to do next:",
        "1. Choose an original photo of you alone, with your face clearly visible.",
        f"2. Open this link: {replace_photo_url('en')}",
        '3. Tap "Upload another photo" and send the new photo.',
        "",
        "Our team reviews the new photo. Until it is approved, your profile shows no photo.",
    ]
    tail = []
    if SUPPORT_EMAIL:
        tail = ["", f"సహాయం కావాలంటే {SUPPORT_EMAIL} కి రాయండి. / Need help? Write to {SUPPORT_EMAIL}."]
    footer = ["", "--",
              f"This message is about your own photo submission on {email_channel.APP_NAME}. "
              "It was sent because this address is on your account."]
    return "\n".join(te_lines + ["", "--"] + en_lines + tail + footer)


def send_reject_email(user: Dict[str, Any]) -> Dict[str, Any]:
    """Send the rejection message for the reason already stored on the record.

    Returns {ok, detail, to, fatal}. `fatal` says whether the caller must refuse
    the decision: a member with no address on file cannot be emailed at all, and
    that must not block moderation - it must be reported instead. A transport
    failure is fatal, because recording the rejection would leave the member
    untold, which is the defect this whole path exists to fix.
    """
    to = str(user.get("email") or "").strip().lower()
    if "@" not in to:
        return {"ok": False, "detail": "no_address", "to": "", "fatal": False}
    if user.get("email_verified") is not True:
        # An unverified address may have been typed by somebody else. Mailing it would
        # tell whoever holds it that this person has a profile on a matrimony site - a
        # disclosure that cannot be taken back. The member loses a notification, not the
        # information: the same reason is on their own photo screen. So this is a skip,
        # not a failure, and the caller records it as one.
        return {"ok": False, "detail": "unverified_address", "to": _mask(to), "fatal": False}
    reason_te = str(user.get("photo_reason_te") or "").strip()
    reason_en = str(user.get("photo_reason") or "").strip()
    text = reject_email_text(user, reason_en, reason_te)
    sent = email_channel.send_email(to, reject_subject(), text)
    if not sent.get("ok"):
        return {"ok": False, "detail": str(sent.get("detail") or "send_failed"),
                "to": _mask(to), "fatal": True}
    return {"ok": True, "detail": str(sent.get("detail") or "sent"),
            "to": _mask(to), "fatal": False, "text": text}

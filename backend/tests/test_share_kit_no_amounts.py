"""Step 11b-4: member-to-friend share text must never carry rupee amounts.

Scope: everything share_kit() returns for a member to send to a friend
(WhatsApp/Telegram/SMS/status text, wa.me/t.me share URLs, video scripts)
plus the poster image source. Amounts stay in member-facing surfaces
(programme terms, wallet, dashboard stats, notifications) - only the
outbound share copy is scrubbed.
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

import referral  # noqa: E402

MONEY = re.compile(r"₹|\bRs\b\.?|\brupees?\b|रूपा|రూపాయ", re.IGNORECASE)

# Every share_kit key whose value a member can paste/send to a friend.
TEXT_KEYS = [
    "whatsapp_messages", "whatsapp_messages_te", "whatsapp_messages_en",
    "telegram_share", "telegram_share_te", "telegram_share_en",
    "sms_text", "sms_text_te", "sms_text_en",
    "poster_text", "poster_text_te", "poster_text_en",
    "status_text", "status_text_te", "status_text_en",
    "whatsapp_share",
]
URL_LIST_KEYS = [
    "whatsapp_share_variants", "whatsapp_share_variants_te",
    "whatsapp_share_variants_en",
]
VIDEO_KEYS = ["video_kit", "video_kit_te", "video_kit_en"]


def _flatten(kit):
    chunks = []
    for key in TEXT_KEYS:
        value = kit.get(key)
        if isinstance(value, str):
            chunks.append((key, unquote(value)))
        elif isinstance(value, list):
            chunks.extend((key, unquote(v)) for v in value if isinstance(v, str))
    for key in URL_LIST_KEYS:
        for url in kit.get(key) or []:
            chunks.append((key, unquote(url)))
    for key in VIDEO_KEYS:
        for item in kit.get(key) or []:
            script = (item or {}).get("script")
            if isinstance(script, str):
                chunks.append((key + ".script", unquote(script)))
    return chunks


def _user():
    return {
        "tsap_id": "TSAP-M-2025-1042",
        "full_name": "Test Member",
        "referral_code": "MVTST42",
        "referral_link": "https://manavivaha.in/r/MVTST42",
    }


def test_share_kit_no_amounts_anywhere():
    kit = referral.share_kit(_user())
    offenders = [(k, t) for k, t in _flatten(kit) if MONEY.search(t)]
    assert not offenders, f"share text carries an amount: {offenders[:3]}"


def test_share_kit_every_message_links_terms():
    kit = referral.share_kit(_user())
    terms = "manavivaha.in/referral"
    for key, text in _flatten(kit):
        if key.startswith("video_kit"):
            assert "Terms:" in text or "నిబంధనలు:" in text, f"{key} missing terms pointer"
        else:
            assert terms in text, f"{key} missing terms link: {text[:80]}"


def test_money_matcher_catches_mutations():
    # The matcher itself must fire on every amount spelling we banned.
    for bad in ["₹50", "₹ 99", "Rs 50", "Rs.50", "50 rupees", "fifty-rupee",
                "50 रूपा", "50 రూపాయలు", "రూపాయి"]:
        assert MONEY.search(bad), f"matcher missed {bad!r}"
    kit = referral.share_kit(_user())
    poisoned = kit["whatsapp_messages_en"][0] + " Win ₹50 now!"
    assert MONEY.search(poisoned)


def test_poster_source_has_no_amounts():
    source = (BACKEND / "referral_kit.py").read_text(encoding="utf-8")
    assert "₹" not in source, "poster source still renders a rupee glyph"
    assert "POSSIBLE REWARD" not in source
    assert not re.search(r"\brupees?\b", source, re.IGNORECASE)

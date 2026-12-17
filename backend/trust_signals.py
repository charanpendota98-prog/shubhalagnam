"""Trust and safety signals: contact quality, account clustering, scam wording.

Pure functions, standard library only (no network, no paid API, no member data).
Every function returns evidence with the reasons it fired, so a staff reviewer
can judge the case; nothing here bans, hides or accuses a member on its own.

Bands, from the score each detector returns:

  clear    nothing to look at
  watch    recorded, visible to staff in the review queue, no action needed
  review   a human should look before the profile gets reach (approval, badge)
  high     a human should look first, and the profile should not go public
           until they have

The scores are heuristics tuned on synthetic cases. They are deliberately
conservative on the two things that hurt a genuine member most: a legitimate
Telugu bio that mentions a visa or a salary, and a family that registers from
one phone. Both are covered by false-positive tests in tests/.
"""
from __future__ import annotations

import re
import unicodedata

BAND_ORDER = ("clear", "watch", "review", "high")


def band_for(score: int) -> str:
    if score >= 70:
        return "high"
    if score >= 40:
        return "review"
    if score >= 20:
        return "watch"
    return "clear"


def worse_band(a: str, b: str) -> str:
    try:
        return a if BAND_ORDER.index(a) >= BAND_ORDER.index(b) else b
    except ValueError:
        return a if a in BAND_ORDER else b


# ---------------------------------------------------------------------------
# Contact quality
# ---------------------------------------------------------------------------

# Disposable / throwaway mail providers. A static list: no lookup service, no
# API key, nothing to pay for. Extend it from staff experience, not from a feed.
DISPOSABLE_DOMAINS = {
    "10minutemail.com", "10minutemail.net", "20minutemail.com", "33mail.com", "guerrillamail.com",
    "guerrillamail.net", "guerrillamail.org", "sharklasers.com", "grr.la", "spam4.me",
    "mailinator.com", "mailinator.net", "mailinator2.com", "notmailinator.com", "reallymymail.com",
    "tempmail.com", "tempmail.net", "tempmail.org", "temp-mail.org", "temp-mail.io", "tempmailo.com",
    "throwawaymail.com", "throwaway.email", "trashmail.com", "trashmail.de", "trash-mail.com",
    "yopmail.com", "yopmail.net", "yopmail.fr", "getnada.com", "nada.email", "dispostable.com",
    "maildrop.cc", "mailnesia.com", "mintemail.com", "mytemp.email", "spamgourmet.com",
    "fakeinbox.com", "fakemail.net", "emailondeck.com", "burnermail.io", "mohmal.com",
    "mailcatch.com", "mail-temp.com", "tempail.com", "linshiyouxiang.net", "moakt.com",
    "1secmail.com", "1secmail.net", "1secmail.org", "dropmail.me", "mailpoof.com",
    "inboxkitten.com", "mailsac.com", "harakirimail.com", "spambox.us", "discard.email",
    "emailfake.com", "generator.email", "mailforspam.com", "anonbox.net", "getairmail.com",
    "mvrht.net", "mailtemp.info", "temporarymail.com", "throwam.com", "wegwerfemail.de",
    "trbvm.com", "byom.de", "cuvox.de", "dayrep.com", "einrot.com", "fleckens.hu",
    "gustr.com", "jourrapide.com", "rhyta.com", "superrito.com", "teleworm.us", "armyspy.com",
    "mailimate.com", "mailnull.com", "spamfree24.org", "tempinbox.com", "thankyou2010.com",
}

FREE_PROVIDERS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "yahoo.in", "ymail.com",
    "outlook.com", "hotmail.com", "live.com", "msn.com", "rediffmail.com", "icloud.com",
    "me.com", "protonmail.com", "proton.me", "zoho.com", "zohomail.in", "aol.com",
    "yandex.com", "gmx.com", "mail.com", "tutanota.com", "fastmail.com",
}

# Misspellings of providers that a real member almost never types on purpose.
TYPO_DOMAINS = {
    "gmal.com": "gmail.com", "gmial.com": "gmail.com", "gmai.com": "gmail.com",
    "gmail.co": "gmail.com", "gmail.con": "gmail.com", "gmail.cm": "gmail.com",
    "gmail.in": "gmail.com", "gmail.om": "gmail.com", "gnail.com": "gmail.com",
    "yaho.com": "yahoo.com", "yahoo.co": "yahoo.com", "yahooo.com": "yahoo.com",
    "yhoo.com": "yahoo.com", "outlok.com": "outlook.com", "outlook.co": "outlook.com",
    "hotmial.com": "hotmail.com", "hotmai.com": "hotmail.com", "hotmail.co": "hotmail.com",
    "rediffmail.co": "rediffmail.com", "redifmail.com": "rediffmail.com",
    "iclod.com": "icloud.com", "icloud.co": "icloud.com", "protonmai.com": "protonmail.com",
}

ROLE_LOCALPARTS = {
    "admin", "administrator", "support", "info", "sales", "contact", "help", "helpdesk",
    "noreply", "no-reply", "postmaster", "abuse", "webmaster", "office", "care", "service",
    "accounts", "billing", "hr", "jobs", "enquiry", "enquiries", "team", "mail", "root",
}

_EMAIL_RE = re.compile(r"^[a-z0-9][a-z0-9._%+-]{0,63}@([a-z0-9-]{1,63}\.)+[a-z]{2,24}$")
_VOWELS = set("aeiou")


def _email_parts(email: str):
    text = str(email or "").strip().lower()
    if "@" not in text:
        return None, None
    local, _, domain = text.rpartition("@")
    return local, domain


def email_signals(email: str) -> dict:
    """Quality and reuse signals for an email address. Never a verdict."""
    local, domain = _email_parts(email)
    out = {
        "present": bool(local and domain),
        "valid": False,
        "domain": domain or "",
        "disposable": False,
        "free_provider": False,
        "role_account": False,
        "typo_of": "",
        "plus_tag": False,
        "dot_trick": False,
        "digit_heavy": False,
        "random_looking": False,
        "score": 0,
        "reasons": [],
    }
    if not str(email or "").strip():
        out["reasons"].append("EMAIL_MISSING")
        return out
    if not local or not domain:
        out["score"] += 40
        out["reasons"].append("EMAIL_INVALID_FORMAT")
        return out
    out["valid"] = bool(_EMAIL_RE.match(f"{local}@{domain}"))
    if not out["valid"]:
        out["score"] += 40
        out["reasons"].append("EMAIL_INVALID_FORMAT")
        return out
    out["disposable"] = domain in DISPOSABLE_DOMAINS
    out["free_provider"] = domain in FREE_PROVIDERS
    out["role_account"] = local.split("+")[0] in ROLE_LOCALPARTS
    out["typo_of"] = TYPO_DOMAINS.get(domain, "")
    out["plus_tag"] = "+" in local
    out["dot_trick"] = domain in ("gmail.com", "googlemail.com") and "." in local
    digits = sum(ch.isdigit() for ch in local)
    letters = sum(ch.isalpha() for ch in local)
    out["digit_heavy"] = digits >= 5 and letters <= 3
    core = re.sub(r"[^a-z]", "", local)
    out["random_looking"] = bool(core) and len(core) >= 6 and not (_VOWELS & set(core))
    if out["disposable"]:
        out["score"] += 45
        out["reasons"].append("EMAIL_DISPOSABLE")
    if out["role_account"]:
        out["score"] += 25
        out["reasons"].append("EMAIL_ROLE_ACCOUNT")
    if out["typo_of"]:
        out["score"] += 20
        out["reasons"].append("EMAIL_PROVIDER_TYPO")
    if out["digit_heavy"]:
        out["score"] += 10
        out["reasons"].append("EMAIL_DIGIT_HEAVY")
    if out["random_looking"]:
        out["score"] += 15
        out["reasons"].append("EMAIL_RANDOM_LOCALPART")
    if out["plus_tag"] or out["dot_trick"]:
        # Ordinary mailbox aliasing: recorded so the cluster check can collapse
        # the addresses, but not suspicious on its own.
        out["reasons"].append("EMAIL_ALIASED")
    return out


def canonical_email(email: str) -> str:
    """Comparison key: same mailbox written two ways collapses to one key."""
    local, domain = _email_parts(email)
    if not local or not domain:
        return ""
    base = local.split("+")[0]
    if domain in ("gmail.com", "googlemail.com"):
        base = base.replace(".", "")
        domain = "gmail.com"
    return f"{base}@{domain}"


_PHONE_RE = re.compile(r"^[0-9]{8,15}$")


def phone_signals(phone: str, *, is_nri: bool = False, country: str = "India") -> dict:
    """Format and pattern signals for a phone number, India-first.

    A family sharing one phone, or an NRI whose number stays Indian, is normal:
    the country/NRI pair is recorded as information and never scored."""
    raw = re.sub(r"[^0-9+]", "", str(phone or ""))
    digits = raw.lstrip("+")
    if digits.startswith("91") and len(digits) > 10:
        digits = digits[2:]
    if digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    out = {
        "present": bool(digits),
        "valid_mobile": False,
        "invalid_length": False,
        "invalid_prefix": False,
        "repeated_digits": False,
        "sequential_digits": False,
        "country_mismatch": False,
        "score": 0,
        "reasons": [],
    }
    if not digits or not _PHONE_RE.match(digits):
        out["invalid_length"] = True
        out["score"] += 40
        out["reasons"].append("PHONE_INVALID_FORMAT")
        return out
    if len(digits) == 10:
        out["valid_mobile"] = digits[0] in "6789"
        if not out["valid_mobile"]:
            out["invalid_prefix"] = True
            out["score"] += 30
            out["reasons"].append("PHONE_INVALID_PREFIX")
    if len(set(digits)) <= 2:
        out["repeated_digits"] = True
        out["score"] += 25
        out["reasons"].append("PHONE_REPEATED_DIGITS")
    longest = runs = 1
    for prev, cur in zip(digits, digits[1:]):
        if int(cur) - int(prev) in (1, -1):
            runs += 1
            longest = max(longest, runs)
        else:
            runs = 1
    if longest >= 6:
        out["sequential_digits"] = True
        out["score"] += 20
        out["reasons"].append("PHONE_SEQUENTIAL_DIGITS")
    if is_nri and len(digits) == 10:
        out["country_mismatch"] = False  # Indian number on an NRI profile: family number, normal
    elif not is_nri and str(country or "").strip().lower() not in ("india", "in", ""):
        out["country_mismatch"] = True  # declared elsewhere but the format is Indian
    return out


# ---------------------------------------------------------------------------
# Names
# ---------------------------------------------------------------------------

_NAME_NOISE = re.compile(r"[^a-z\u0c00-\u0c7f ]+")


def normalise_name(name: str) -> str:
    text = unicodedata.normalize("NFKC", str(name or "")).lower()
    text = _NAME_NOISE.sub(" ", text)
    return " ".join(text.split())


def name_tokens(name: str) -> set:
    return {tok for tok in normalise_name(name).split() if len(tok) > 1}


def name_similarity(a: str, b: str) -> float:
    """Jaccard over name tokens, 0..1. Spelling variants of one name score high."""
    ta, tb = name_tokens(a), name_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


# ---------------------------------------------------------------------------
# Registration / account clustering
# ---------------------------------------------------------------------------

def _norm_dob(dob) -> str:
    text = re.sub(r"[^0-9]", "", str(dob or ""))
    return text


def registration_signals(*, phone: str = "", email: str = "", name: str = "", dob: str = "",
                         device_hash: str = "", photo: dict | None = None,
                         existing_accounts: list | None = None, is_nri: bool = False,
                         country: str = "India", bio: str = "", photo_compare=None) -> dict:
    """Aggregate the signals that the same person may hold several accounts.

    existing_accounts: other profiles as dicts with optional keys
        tsap_id, phone, email, name, dob, device_hash, photo_fp
    photo_compare: callable(a, b) -> comparison dict; defaults to photo_dup.compare.
    Nothing here rejects or hides; the caller stores the result for staff.
    """
    accounts = [a for a in (existing_accounts or []) if isinstance(a, dict)]
    reasons = []

    def add(code, weight, detail=""):
        reasons.append({"code": code, "weight": weight, "detail": detail})

    e = email_signals(email)
    p = phone_signals(phone, is_nri=is_nri, country=country)
    score = int(round(e["score"] * 0.6 + p["score"] * 0.7))
    for code in e["reasons"] + p["reasons"]:
        add(code, 0, "")

    if photo_compare is None:
        try:
            import photo_dup

            photo_compare = photo_dup.compare
        except Exception:
            photo_compare = None

    same_phone = same_email = 0
    device_reuse = 0
    name_dob_hits = 0
    name_similar_hits = 0
    best_photo = None
    canon = canonical_email(email)
    norm_dob = _norm_dob(dob)
    norm_name = normalise_name(name)
    for other in accounts:
        if str(other.get("phone") or "").strip() and str(other["phone"]).strip() == str(phone).strip():
            same_phone += 1
        if canon and canonical_email(other.get("email", "")) == canon:
            same_email += 1
        if device_hash and str(other.get("device_hash") or "") == device_hash:
            device_reuse += 1
        if norm_dob and _norm_dob(other.get("dob")) == norm_dob and norm_name \
                and normalise_name(other.get("name")) == norm_name:
            name_dob_hits += 1
        elif norm_name and name_similarity(other.get("name", ""), name) >= 0.8:
            name_similar_hits += 1
        if photo and photo_compare and isinstance(other.get("photo_fp"), dict):
            c = photo_compare(photo, other["photo_fp"])
            if c and c.get("verdict") in ("near_duplicate", "same_file"):
                if best_photo is None or c.get("dhash", 64) < best_photo.get("dhash", 64):
                    best_photo = dict(c, tsap_id=other.get("tsap_id", ""))

    if same_phone:
        score += 40
        add("PHONE_ALREADY_REGISTERED", 40, f"{same_phone} other account(s)")
    if same_email:
        score += 30
        add("EMAIL_ALREADY_REGISTERED", 30, f"{same_email} other account(s)")
    if device_reuse:
        weight = 20 if device_reuse >= 2 else 10
        score += weight
        add("DEVICE_REUSED", weight, f"{device_reuse} other account(s)")
    if name_dob_hits:
        score += 30
        add("NAME_AND_DOB_MATCH", 30, f"{name_dob_hits} other account(s)")
    elif name_similar_hits:
        score += 15
        add("NAME_SIMILAR", 15, f"{name_similar_hits} other account(s)")
    if best_photo:
        weight = 55 if best_photo["verdict"] == "same_file" else 50
        score += weight
        add("PHOTO_ALREADY_USED", weight, f"{best_photo['verdict']} of {best_photo.get('tsap_id', '')}")
    if bio:
        t = text_signals(bio)
        if t["score"]:
            score += int(round(t["score"] * 0.5))
            for hit in t["categories"]:
                add(f"BIO_{hit.upper()}", 0, "")

    score = max(0, min(100, score))
    return {
        "score": score,
        "band": band_for(score),
        "reasons": reasons,
        "email": e,
        "phone": p,
        "photo_match": best_photo,
        "counts": {"same_phone": same_phone, "same_email": same_email,
                   "device_reuse": device_reuse, "name_dob": name_dob_hits,
                   "name_similar": name_similar_hits},
    }


# ---------------------------------------------------------------------------
# Scam / spam wording
# ---------------------------------------------------------------------------

_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b",
                       "@": "a", "$": "s", "!": "i", "|": "l"})
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad\u202a\u202b\u202c\u202d\u202e"), None)
_SPACED = re.compile(r"\b(?:[a-z]\s+){3,}[a-z]\b")


def _contact_view(text: str) -> str:
    """Lowercased text with width/zero-width folds only. Leet folding and
    separator stripping would destroy the @, digits and dots that a UPI handle,
    a URL or a phone number are made of."""
    return unicodedata.normalize("NFKC", str(text or "")).translate(_ZERO_WIDTH).lower()


def normalise_text(text: str) -> str:
    """Fold the shapes a scammer uses to slip past a word list: width/compat
    forms, zero-width characters, leetspeak, and letters spaced one by one."""
    raw = unicodedata.normalize("NFKC", str(text or "")).translate(_ZERO_WIDTH)
    low = raw.lower()
    low = _SPACED.sub(lambda m: m.group(0).replace(" ", ""), low)
    low = low.translate(_LEET)
    low = re.sub(r"[_*~`'\"“”‘’]+", "", low)
    low = re.sub(r"\s+", " ", low)
    return low.strip()


# category -> (weight, phrases). Phrases, not single words, so "visa" in a bio
# about an H1B job is not a scam signal on its own.
_CATEGORY_PATTERNS = {
    "money_request": (45, [
        "send money", "transfer money", "transfer the amount", "advance payment", "pay the amount",
        "pay now", "payment first", "upi id", "upi number", "gpay", "google pay", "phonepe",
        "paytm", "bank account number", "account number", "ifsc", "western union", "moneygram",
        "bitcoin", "usdt", "crypto wallet", "registration fee", "visa fee", "processing fee",
        "customs fee", "hospital fee", "ticket money", "courier charges", "gift card",
        "డబ్బు పంపండి", "డబ్బులు పంపండి", "డబ్బు కావాలి", "అడ్వాన్స్ ఇవ్వండి", "ఖాతాలో వేయండి",
        "upi కి పంపండి", "పంపండి డబ్బు",
    ]),
    "abroad_job_scam": (35, [
        "visa sponsor", "work permit", "free visa", "visa agent", "job in canada", "job in australia",
        "job in uk", "job in germany", "settle abroad", "pr visa", "ఉద్యోగం ఇప్పిస్తాను",
        "వీసా ఇప్పిస్తాను", "విదేశాల్లో ఉద్యోగం",
    ]),
    "army_defence_fraud": (30, [
        "army officer", "defence personnel", "un peacekeeping", "on peacekeeping mission",
        "deployed in", "military officer posted", "ఆర్మీ ఆఫీసర్",
    ]),
    "off_platform_contact": (15, [
        "whatsapp me", "message me on whatsapp", "telegram", "signal app", "call me on",
        "my number is", "my whatsapp", "dm me on insta", "instagram id", "వాట్సప్ చేయండి",
        "ఫోన్ నంబర్ ఇస్తాను", "నా నంబర్",
    ]),
    "advertising": (25, [
        "visit my website", "click here", "http://", "https://", "www.", "promo code",
        "discount code", "loan offer", "instant loan", "investment plan", "earn daily",
        "part time job", "work from home earn", "join my channel", "subscribe my channel",
        "ప్రకటన", "లోన్ ఇస్తాం", "డైలీ ఇన్కమ్",
    ]),
    "urgency": (10, [
        "urgent", "immediately", "today only", "last chance", "hurry up", "limited offer",
        "వెంటనే", "ఈరోజే", "తొందరగా",
    ]),
    "harassment": (30, [
        "send your photo", "send nude", "nude photo", "sleep with me", "నగ్న ఫోటో",
    ]),
}

_UPI_RE = re.compile(r"\b[a-z0-9._-]{2,}@(?:okhdfcbank|okicici|oksbi|okaxis|ybl|paytm|upi|apl|axl)\b")
_URL_RE = re.compile(r"\b(?:https?://|www\.)\S+")
# Dots join the separators: "98765.43210" is the same number written another way,
# and a bio date such as 12.03.1990 has only 8 digits, so it stays clear.
_LONG_DIGITS = re.compile(r"(?<!\d)(?:\d[\s.\-]?){10,13}(?!\d)")
# Ten number words in a row is a phone number spelled out, not prose.
_NUMBER_WORDS = {"zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4",
                 "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}
_WORD_RUN = re.compile(r"\b(?:(?:%s)\b[\s.,-]*){10,}" % "|".join(_NUMBER_WORDS))


_INLINE_EMAIL = re.compile(r"[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,24}")


def contact_details_in_text(text: str) -> bool:
    """True when free text carries a way to reach the member off-platform.

    One rule for every long free-text field. The registration About check and the
    profile-edit path used to disagree, so a member could register clean and then
    paste a number into the same fields. Detection only: the caller decides what
    to do with the answer.
    """
    raw = str(text or "")
    if not raw.strip():
        return False
    view = _contact_view(raw)
    if _LONG_DIGITS.search(view):        # 10-13 digits, spaces and dashes allowed
        return True
    if _URL_RE.search(view) or _UPI_RE.search(view):
        return True
    if _INLINE_EMAIL.search(view):
        return True
    # "name at gmail dot com", and the "at the rate" spelling of the same trick.
    spelled = re.sub(r"\s+at\s+the\s+rate\s+", "@", view)
    spelled = re.sub(r"\s*attherate\s*", "@", spelled)
    spelled = re.sub(r"\s+(?:at|@)\s+", "@", spelled)
    spelled = re.sub(r"\s+dot\s+", ".", spelled)
    if _INLINE_EMAIL.search(spelled):
        return True
    # "nine eight seven six five four three two one zero" - only a run of ten or
    # more number words counts, so "one of the two families" stays prose.
    if _WORD_RUN.search(view):
        return True
    return False


def text_signals(text: str) -> dict:
    """Scam and spam wording score for a bio or a message.

    Returns score, band, the categories that fired and the matched phrases so a
    reviewer can read the evidence. Never returns the member a verdict."""
    low = normalise_text(text)
    categories = {}
    hits = []
    if not low:
        return {"score": 0, "band": "clear", "categories": [], "hits": [], "contact_details": {}}
    for category, (weight, phrases) in _CATEGORY_PATTERNS.items():
        matched = [p for p in phrases if p in low]
        if matched:
            categories[category] = weight
            hits.extend({"category": category, "phrase": p} for p in matched[:5])
    view = _contact_view(text)
    contact = {
        "urls": len(_URL_RE.findall(view)),
        "upi": bool(_UPI_RE.search(view)),
        "long_digits": len(_LONG_DIGITS.findall(view)),
    }
    if contact["upi"]:
        categories["money_request"] = max(categories.get("money_request", 0), 45)
        hits.append({"category": "money_request", "phrase": "upi handle"})
    if contact["urls"] and "advertising" not in categories:
        categories["advertising"] = 25
        hits.append({"category": "advertising", "phrase": "link"})
    if contact["long_digits"] and "off_platform_contact" not in categories:
        categories["off_platform_contact"] = 20
        hits.append({"category": "off_platform_contact", "phrase": "phone-like number"})
    # One strong category stands on its own; weak ones add up but cannot reach
    # "review" alone (a bio that says "urgent" is not a scam).
    strong = sorted((w for w in categories.values() if w >= 25), reverse=True)
    weak = sum(w for w in categories.values() if w < 25)
    score = 0
    if strong:
        score = strong[0] + sum(int(w * 0.4) for w in strong[1:]) + min(weak, 15)
    else:
        score = min(weak, 15)
    score = max(0, min(100, score))
    return {
        "score": score,
        "band": band_for(score),
        "categories": sorted(categories, key=lambda c: -categories[c]),
        "hits": hits[:12],
        "contact_details": contact,
    }


_SHINGLE = re.compile(r"[a-z0-9\u0c00-\u0c7f]+")


def message_fingerprint(text: str) -> str:
    """Order-free token key for spotting the same message sent to many members."""
    import hashlib

    tokens = sorted(_SHINGLE.findall(normalise_text(text)))
    return hashlib.sha256(" ".join(tokens).encode("utf-8")).hexdigest()[:16]


def repetition_signals(text: str, sent_texts: list) -> dict:
    """How many near-identical messages this account already sent."""
    key = message_fingerprint(text)
    tokens = set(_SHINGLE.findall(normalise_text(text)))
    same = 0
    close = 0
    for previous in sent_texts or []:
        if message_fingerprint(previous) == key:
            same += 1
            continue
        other = set(_SHINGLE.findall(normalise_text(previous)))
        if tokens and other and len(tokens & other) / len(tokens | other) >= 0.8:
            close += 1
    score = 0
    if same >= 3:
        score = 40
    elif same + close >= 3:
        score = 25
    elif same + close == 2:
        score = 10
    return {"score": score, "band": band_for(score), "identical": same, "similar": close,
            "reasons": ["MESSAGE_REPEATED"] if score else []}


def review_item(*, tsap_id: str, kind: str, signals: dict, detail: str = "") -> dict:
    """One row for the staff review queue. Staff-facing text only."""
    return {
        "tsap_id": str(tsap_id or ""),
        "kind": kind,
        "score": int(signals.get("score") or 0),
        "band": signals.get("band") or band_for(int(signals.get("score") or 0)),
        "reasons": [r.get("code") for r in signals.get("reasons", []) if r.get("code")],
        "categories": signals.get("categories", []),
        "detail": str(detail or "")[:300],
    }

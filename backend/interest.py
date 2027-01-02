"""
మన వివాహ — INTEREST / REQUEST ENGINE  💌  (CHATTING LEDU — anthe fix)
=======================================================================
Model (in-site chat లేదు):
  1. User profile చూసి "Interest" పంపుతారు (1 request credit).
  2. Owner inbox లో request/profile వివరాలు కనిపిస్తాయి; configured notifications queue కావచ్చు,
     కానీ queue status external delivery proof కాదు.
  3. Owner accept చేసినప్పుడు accepted-request account views లో contact access grant అవుతుంది;
     optional WhatsApp notifications delivery హామీ కాదు.
  4. Decline returns one credit; unanswered seven-day expiry is a separate path.

Enduku chatting ledu (mee decision — correct):
  • Chat = time waste + fake accounts + harassment risk + moderation cost (24/7 team kavali)
  • Request + consent = consent-led, safe, report-friendly — Bharat Matrimony "Express Interest" la
  • Chalu: accept ayithe direct WhatsApp/phone — anthe, manam middle lo undakkarledu

Credits (final ladder — prati tier lo request count perugutundi):
  FREE  → 3 requests   (modati 3 FREE — register cheyagane)
  ₹99 plan  : 5 interest requests
  ₹199 plan : 12 interest requests
  ₹299 plan : 25 interest requests
  ₹499 plan : 50 interest requests (90-day validity)
  ₹299 and ₹499 plans include Who-viewed access while the plan is active.
  Add-ons: ⚡ 1-day Boost ₹49 • 👀 Who-viewed 30 days ₹49 • 📸 Manual photo review request ₹199
  Referral ₹50 may qualify once on the referred user's first qualifying consumer plan (S_99/S_199/S_299/S_499, paid amount ≥₹99); exclusions and manual payout review apply.

Rules (anti-spam + trust):
  • Oka profile ki rendu sarlu request pampalevu (duplicate block)
  • Oka roju max 20 requests (spam/fraud block)
  • Request 7 days valid → auto expire (interest fresh ga untundi)
  • Same-gender / own profile / fake ID → block
  • Decline aithe one request credit refund (published-policy invariant)
"""
from __future__ import annotations

import os
import uuid
import re
import threading
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from typing import Dict, List, Optional, Tuple

from models import is_never_married_status

import profile_grants

SITE = os.getenv("SITE_URL", "https://manavivaha.in").rstrip("/")
SUPPORT = os.getenv("SUPPORT_WHATSAPP", "").strip()
SUPPORT_SUFFIX = f" • Support: {SUPPORT}" if SUPPORT else ""
SUPPORT_HELP_LINE = f"❓ సహాయం కోసం: {SUPPORT}\n" if SUPPORT else ""

_PUBLIC_PHONE_TEXT = re.compile(r"(?<!\d)(?:\+?91[\s().-]*)?[6-9](?:[\s().-]*\d){9}(?!\d)")
_PUBLIC_EMAIL_TEXT = re.compile(r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w-])", re.IGNORECASE)


def sanitize_public_text(value: object) -> str:
    """Hide contact strings accidentally pasted into member-entered public text."""
    text = str(value or "")
    text = _PUBLIC_EMAIL_TEXT.sub("[contact hidden]", text)
    return _PUBLIC_PHONE_TEXT.sub("[contact hidden]", text)


def sanitize_public_payload(value):
    """Recursively sanitize free-text values before member-facing serialization."""
    if isinstance(value, str):
        return sanitize_public_text(value)
    if isinstance(value, dict):
        return {key: sanitize_public_payload(item) for key, item in value.items()}
    if isinstance(value, list):
        return [sanitize_public_payload(item) for item in value]
    if isinstance(value, tuple):
        return tuple(sanitize_public_payload(item) for item in value)
    return value

# ------------------------------------------------------------------ PLANS
# 📊 PUBLIC PRICING LADDER — free requests first, then four paid plans.
#    FREE 3 requests, then ₹99/5, ₹199/12, ₹299/25, ₹499/50
PLANS: Dict[str, Dict] = {
    "FREE": {
        "code": "FREE", "price": 0, "profiles": 3, "validity_days": 365,
        "label": "Free Start", "telugu": "మొదటి 3 రిక్వెస్ట్‌లు ఉచితం", "badge": "No payment required",
        "perks": ["3 interest requests", "Profile card generation", "No payment required"],
        "perksTe": ["3 ఉచిత రిక్వెస్ట్‌లు", "ప్రొఫైల్ కార్డ్", "చెల్లింపు అవసరం లేదు"],
    },
    "S_99": {
        "code": "S_99", "price": 99, "profiles": 5, "validity_days": 30,
        "label": "Sambandham", "telugu": "5 రిక్వెస్ట్‌లు", "badge": "Entry",
        "perks": ["5 interest requests", "30-day credit validity", "Contact access in accepted-request account views after owner acceptance", "Refund policy as shown in your account"],
        "perksTe": ["5 రిక్వెస్ట్‌లు", "క్రెడిట్ల గడువు 30 రోజులు", "ఎదుటి వ్యక్తి అంగీకరించాక, మీ ఖాతాలో అంగీకరించిన రిక్వెస్ట్ వద్ద సంప్రదింపు వివరాలు కనిపిస్తాయి", "మీ ఖాతాలో చూపిన వాపసు నిబంధనలు వర్తిస్తాయి"],
    },
    "S_199": {
        "code": "S_199", "price": 199, "profiles": 12, "validity_days": 45,
        "label": "Family", "telugu": "12 రిక్వెస్ట్‌లు", "badge": "",
        "perks": ["12 interest requests", "45-day credit validity", "Contact access in accepted-request account views after owner acceptance", "Refund policy as shown in your account"],
        "perksTe": ["12 రిక్వెస్ట్‌లు", "క్రెడిట్ల గడువు 45 రోజులు", "ఎదుటి వ్యక్తి అంగీకరించాక, మీ ఖాతాలో అంగీకరించిన రిక్వెస్ట్ వద్ద సంప్రదింపు వివరాలు కనిపిస్తాయి", "మీ ఖాతాలో చూపిన వాపసు నిబంధనలు వర్తిస్తాయి"],
    },
    "S_299": {
        "code": "S_299", "price": 299, "profiles": 25, "validity_days": 60,
        "label": "Premium", "telugu": "25 రిక్వెస్ట్‌లు", "badge": "",
        "perks": ["25 interest requests", "60-day credit validity", "Who-viewed names while this plan is active", "Contact details only after the profile owner accepts", "Refund policy as shown in your account"],
        "perksTe": ["25 రిక్వెస్ట్‌లు", "క్రెడిట్ల గడువు 60 రోజులు", "ప్లాన్ గడువు ముగిసేవరకు మీ ప్రొఫైల్ చూసిన వారి పేర్లు", "ఎదుటి వ్యక్తి అంగీకరించాక, మీ ఖాతాలో అంగీకరించిన రిక్వెస్ట్ వద్ద సంప్రదింపు వివరాలు కనిపిస్తాయి", "మీ ఖాతాలో చూపిన వాపసు నిబంధనలు వర్తిస్తాయి"],
    },
    "S_499": {
        "code": "S_499", "price": 499, "profiles": 50, "validity_days": 90,
        "label": "VIP", "telugu": "50 రిక్వెస్ట్‌లు", "badge": "VIP",
        "perks": ["50 interest requests", "90-day credit validity", "Who-viewed names while this plan is active", "Contact details only after the profile owner accepts", "Refund policy as shown in your account"],
        "perksTe": ["50 రిక్వెస్ట్‌లు", "క్రెడిట్ల గడువు 90 రోజులు", "ప్లాన్ గడువు ముగిసేవరకు మీ ప్రొఫైల్ చూసిన వారి పేర్లు", "ఎదుటి వ్యక్తి అంగీకరించాక, మీ ఖాతాలో అంగీకరించిన రిక్వెస్ట్ వద్ద సంప్రదింపు వివరాలు కనిపిస్తాయి", "మీ ఖాతాలో చూపిన వాపసు నిబంధనలు వర్తిస్తాయి"],
    },
    "BUREAU_999": {
        "code": "BUREAU_999", "price": 999, "profiles": 25, "validity_days": 30,
        "label": "Bureau Starter", "telugu": "బ్యూరోల కోసం: 25 రిక్వెస్ట్‌లు", "badge": "Bureau/Agents",
        "perks": ["25 interest requests", "30-day credit validity"],
        "perksTe": ["25 రిక్వెస్ట్‌లు", "క్రెడిట్ల గడువు 30 రోజులు"],
    },
    "BUREAU_2999": {
        "code": "BUREAU_2999", "price": 2999, "profiles": 100, "validity_days": 30,
        "label": "Bureau Pro", "telugu": "బ్యూరోల కోసం: 100 రిక్వెస్ట్‌లు", "badge": "Bureau Pro",
        "perks": ["100 interest requests", "30-day credit validity"],
        "perksTe": ["100 రిక్వెస్ట్‌లు", "క్రెడిట్ల గడువు 30 రోజులు"],
    },
}

# 🎁 IMPLEMENTED OPTIONAL ADD-ONS (separate from request-credit plans).
ADDONS: Dict[str, Dict] = {
    "BOOST_49": {"code": "BOOST_49", "price": 49, "label": "Profile Boost (1 day)",
                 "telugu": "ఒక రోజు మీ ప్రొఫైల్‌కు ప్రచారం; చూపించే చోటు అందుబాటుపై ఆధారపడుతుంది", "kind": "boost", "days": 1, "pack_code": "B_1"},
    "WHOVIEWED_49": {"code": "WHOVIEWED_49", "price": 49, "label": "Who viewed me (30 days)",
                     "telugu": "30 రోజుల పాటు మీ ప్రొఫైల్ చూసిన వారి పేర్లు చూడండి", "kind": "whoviewed", "days": 30},
    "VERIFY_199": {"code": "VERIFY_199", "price": 199, "label": "Manual photo review request",
                   "telugu": "ఫోటోను రివ్యూకు పంపుతుంది; ఆమోదం లేదా గుర్తింపు చిహ్నం వస్తుందని హామీ లేదు", "kind": "photo_review", "days": 0},
}

# 🔁 RENEWAL OFFER — pata customer ki ekkuva value (loyalty + repeat revenue)
RENEWALS: Dict[str, Dict] = {
    "RENEW_99": {"code": "RENEW_99", "price": 99, "profiles": 8, "validity_days": 30,
                 "label": "Renewal Bonus", "telugu": "పాత సభ్యులకు: 8 రిక్వెస్ట్‌లు",
                 "badge": "Renewal", "perks": ["8 interest requests", "30-day credit validity"]},
}

MAX_PER_DAY = int(os.getenv("INTEREST_MAX_PER_DAY", "20"))
from request_credit_policy import validate_request_credit_policy
validate_request_credit_policy(os.environ)
EXPIRY_DAYS = 7
REFUND_ON_DECLINE = True
AUTO_EXPIRE_CHECK = True
_EXPIRY_LOCK = threading.RLock()


def plan_list() -> List[Dict]:
    """Purchasable plans (FREE separate ga chupistham)."""
    return [PLANS["S_99"], PLANS["S_199"], PLANS["S_299"], PLANS["S_499"]]


def plan_list_with_free() -> List[Dict]:
    return [PLANS["FREE"]] + plan_list()


def addon_list() -> List[Dict]:
    return list(ADDONS.values())


def renewal_offer() -> Dict:
    return RENEWALS["RENEW_99"]


def bureau_list() -> List[Dict]:
    """B2B bureau plans (pricing page single-source)."""  # WAVE 29: bureau key miss fix
    return [PLANS[k] for k in ("BUREAU_999", "BUREAU_2999") if k in PLANS]


def get_plan(code: str) -> Dict:
    key = (code or "").upper()
    return PLANS.get(key) or ADDONS.get(key) or RENEWALS.get(key) or PLANS["FREE"]


def get_addon(code: str) -> Optional[Dict]:
    return ADDONS.get((code or "").upper())


def is_addon(code: str) -> bool:
    return (code or "").upper() in ADDONS


def get_renewal(code: str = "RENEW_99") -> Optional[Dict]:
    return RENEWALS.get((code or "").upper())


def plan_by_amount(amount: int) -> Dict:
    for p in PLANS.values():
        if p["price"] == amount:
            return p
    return PLANS["FREE"]


def apply_payment(user: Dict, amount: int, plan_code: str = "") -> Dict:
    """Apply a verified plan or implemented add-on; never grant unsupported perks."""
    code = (plan_code or "").upper()
    plan = None
    kind = "plan"
    if code:
        plan = PLANS.get(code)
        if not plan and code in ADDONS:
            plan, kind = ADDONS[code], "addon"
        if not plan and code in RENEWALS:
            plan, kind = RENEWALS[code], "renewal"
    if code and not plan:
        return {"ok": False, "error": "unknown plan/add-on code", "amount": amount, "code": code}
    if not plan:
        # Amount-only fallback is limited to plans; add-on prices can be ambiguous.
        matches = [p for p in PLANS.values() if p["price"] == amount and p["price"] > 0]
        if matches:
            plan = matches[0]
    if not plan:
        return {"ok": False, "error": "amount/plan match avvaledu", "amount": amount, "code": code}

    addon_kind = str(plan.get("kind") or "") if kind == "addon" else ""
    if kind == "addon" and addon_kind not in {"boost", "whoviewed", "photo_review"}:
        return {"ok": False, "error": "This add-on is not available for purchase."}

    profiles = int(plan.get("profiles", 0) or 0)
    validity_days = int(plan.get("validity_days", 30)) if kind in ("plan", "renewal") else None
    if profiles:
        try:
            import ecosystem3 as ECOSYSTEM3
            ECOSYSTEM3.grant_credit_bucket(
                user, profiles, plan_code=str(plan.get("code") or code or "PAID"),
                validity_days=validity_days, note=f"Verified {kind} {plan.get('code') or code}",
            )
        except Exception:
            user["credits"] = int(user.get("credits", 0)) + profiles
    if kind in ("plan", "renewal"):
        user["plan"] = plan["code"]
        user["plan_expiry"] = (datetime.utcnow() + timedelta(days=int(plan.get("validity_days", 30)))).isoformat()

    effect = ""
    if addon_kind == "boost":
        import advanced11 as A11
        boost = A11.apply_boost(user, str(plan.get("pack_code") or "B_1"))
        effect = str(boost.get("message_telugu") or "Profile boost applied.")
    elif addon_kind == "whoviewed":
        until = datetime.utcnow() + timedelta(days=int(plan.get("days", 30)))
        user["whoviewed_until"] = until.isoformat()
        effect = "Viewer names unlocked until " + until.strftime("%Y-%m-%d")
    elif addon_kind == "photo_review":
        # Payment requests review; it never sets an approval or identity-verification flag.
        user["photo_review_requested_at"] = datetime.utcnow().isoformat()
        if user.get("photo_url") or user.get("photo_urls") or user.get("selfie_url"):
            user["photo_status"] = "pending"
            effect = "ఫోటో మాన్యువల్ రివ్యూ కోసం queue లో ఉంది; badge approval తర్వాత మాత్రమే"
        else:
            user["photo_review_pending_upload"] = True
            effect = "రివ్యూ ప్రారంభించడానికి ముందుగా profile photo upload చేయండి"

    user["last_payment"] = {"amount": amount, "plan": plan["code"], "kind": kind,
                            "at": datetime.utcnow().isoformat()}
    return {"ok": True, "kind": kind, "plan": plan,
            "profiles_added": profiles, "credits": user.get("credits", 0),
            "expiry": str(user.get("plan_expiry") or ""), "effect": effect,
            "message_telugu": ("🎉 ₹%d payment success — %s" % (amount, plan.get("telugu", plan.get("label", ""))))
                              + (" • మీ దగ్గర ఇప్పుడు %d requests" % user.get("credits", 0) if profiles else "")
                              + ((" • " + effect) if effect else "")}


# ------------------------------------------------------------------ helpers
def _now() -> datetime:
    return datetime.utcnow()


def _id(prefix: str = "REQ") -> str:
    # Map the UUID hex alphabet to letters so an opaque token cannot resemble
    # a phone number in privacy scans or member-visible notification previews.
    suffix = uuid.uuid4().hex.translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))
    return f"{prefix}-{datetime.utcnow().strftime('%y%m%d')}-{suffix}"


def mask_phone(phone: str) -> str:
    """📱 98•••••45 — free users కి ide కనిపిస్తుంది (chivari 2 digits మాత్రమే)."""
    d = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if len(d) < 4:
        return "🔒 •••••"
    return d[:2] + "•" * max(0, len(d) - 4) + d[-2:]


def _public_photo_path(value: object) -> str:
    """Return only same-site uploaded /photos paths; external and traversal URLs fail closed."""
    raw = str(value or "").strip()
    if not raw or len(raw) > 220 or raw.startswith("//") or "\\" in raw:
        return ""
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return ""
    if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
        return ""
    if not re.fullmatch(r"/photos/[A-Za-z0-9._-]{1,180}", parsed.path):
        return ""
    if ".." in parsed.path.split("/"):
        return ""
    return parsed.path


def member_age(u: Optional[Dict]):
    """The member's age TODAY, derived from the date of birth.

    The stored ``age`` is written at registration and on an explicit DOB edit and is
    never recomputed, so a member who registered at 24 still reads 24 years later
    while ``dob`` says otherwise. Every surface that shows or filters on a member's
    age reads this instead of the stored number. A blank or unusable dob returns the
    stored value untouched, so a record without a date behaves exactly as before.

    SCOPE, and it is a decision rather than an oversight: the staff and internal
    surfaces still read the stored number - the matchmaker rows, the control
    directory, high-intent leads, the CSV export and the admin profile view. A stale
    age in a staff view is an inconsistency, not a member-facing lie, and widening
    this patch would put the flip on surfaces the live dob-vs-stored comparison does
    not cover. Whoever widens it must re-run that comparison for the new surfaces
    first: any record whose derived age differs from the stored one by more than a
    year, or a derived age under 21, is a wrong dob and waits.
    """
    u = u if isinstance(u, dict) else {}
    text = str(u.get("dob") or "").strip()[:10]
    if len(text) == 10:
        try:
            born = datetime.strptime(text, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            born = None
        if born is not None:
            today = datetime.now().date()
            years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
            if 0 < years < 120:
                return years
    return u.get("age", "—")


def safe_user(u: Optional[Dict]) -> Dict:
    """
    Contact details teesesi (privacy first) — **numbers ivvamu**.
    Contact details are never included here; an accepted interest is required to reveal them.
    """
    if not u:
        return {}
    phone_verified = bool(u.get("phone_verified"))
    photo_verified = bool(u.get("selfie_verified") or u.get("photo_status") == "approved")
    id_verified = bool(u.get("id_verified"))
    verification_level = "id" if id_verified else "photo" if photo_verified else "phone" if phone_verified else "none"
    private_photo = bool(u.get("photo_private") or u.get("privacy_mode") == "private")
    photo_values = u.get("photo_urls", []) if isinstance(u.get("photo_urls"), list) else []
    raw_photo_url = u.get("photo_url") or (photo_values[0] if photo_values else "")
    # A private photo is not advertised to members in general, but a member who granted
    # THIS viewer access from her grants page has approved that viewer more specifically
    # than the older "private until I approve a request" switch. The page needs a path to
    # render, and the photo route serves exactly this viewer, so the payload advertises
    # what the route will serve and nothing more. active_grant is a read: it logs nothing.
    _granted_photo_viewer = bool(profile_grants.current_viewer()) and (
        profile_grants.active_grant(u.get("tsap_id"), profile_grants.current_viewer(),
                                    profile_grants.FIELD_PHOTO) is not None)
    public_photo_url = ("" if (private_photo and not _granted_photo_viewer)
                        else _public_photo_path(raw_photo_url))
    public = {
        "tsap_id": u.get("tsap_id"),
        "full_name": u.get("full_name") or "",
        "age": member_age(u),
        "gender": u.get("gender", "—"),
        "caste": u.get("caste", "—"),
        "sub_caste": u.get("sub_caste", ""),
        "education": u.get("education", "—"),
        "education_detail": u.get("education_detail", ""),
        "job": u.get("job", "—"),
        "company": u.get("company", ""),
        "salary": u.get("salary", "—"),
        "height": u.get("height", "—"),
        "marital_status": u.get("marital_status", "—"),
        "children": "" if is_never_married_status(u.get("marital_status")) else u.get("children", ""),
        "physical_status": u.get("physical_status", ""),
        # Optional self-declared facts; empty means the member never set them.
        "profile_for": u.get("profile_for", ""),
        "diet": u.get("diet", ""),
        "district": u.get("district", "—"),
        "state": u.get("state", ""),
        "work_location": u.get("work_location", ""),
        "gothram": u.get("gothram", ""),
        "star": u.get("star", ""),
        "rasi": u.get("rasi", ""),
        "family_type": u.get("family_type", ""),
        "photo_url": (public_photo_url if u.get("photo_status") == "approved"
                      and (not private_photo or _granted_photo_viewer) else ""),
        # Review state is account-private; public consumers get only whether an approved,
        # privacy-eligible photo is actually available.
        "has_photo": bool(public_photo_url and u.get("photo_status") == "approved"),
        "phone_verified": phone_verified,
        "selfie_verified": bool(u.get("selfie_verified", False)),
        "photo_verified": photo_verified,
        "id_verified": id_verified,
        "verification_level": verification_level,
        # 🔒 CONTACT LOCK — public la kanipinchE prathi profile ki idi untundi
        #
        # No phone-derived field travels here, not even a mask. A mask is a rendering
        # choice: four digits in the payload are four digits the caller keeps whatever the
        # card draws, and the card's own copy promises contact is held back until the owner
        # accepts. The number is released by contact_reveal after acceptance, which builds
        # its own mask and is the only route to any digits.
        "contact_locked": True,
        "contact_note_telugu": "🔒 Public profile లో number చూపించము. Profile owner accept చేసిన తర్వాత accepted-request account views లో contact access వస్తుంది; paid credits consent‌ను bypass చేయవు.",
    }
    # P1-9 - a member can share their birth details per viewer instead of with every
    # member. This serializer is the single place every public profile surface builds
    # its payload, so the grant check runs here and the decision is logged there.
    # The viewer comes from the request scope main.py binds; no viewer means withheld.
    public = profile_grants.view_public_profile(
        u.get("tsap_id"), profile_grants.current_viewer(), public, surface="safe_user")
    # A birth key is emitted only when it has a value. Withheld and never-filled then look
    # the same to every caller - absent - which is the only shape where comparing two
    # members tells you nothing. Emitting them empty instead made a member who filled her
    # details in and restricted them distinguishable from one who left them blank, by the
    # presence of the key alone. The field names are schema, identical for every member, so
    # nothing is lost by omitting the empty ones; every consumer reads the property and
    # already defaults it (p.star || ""), so absent and empty are the same value to the UI.
    for _birth_key in profile_grants.PUBLIC_BIRTH_KEYS:
        if not public.get(_birth_key):
            public.pop(_birth_key, None)
    # P1-9 - the payload may only advertise a photo the photo route would serve. The
    # member's per-viewer choice is the same decision on both sides: a member who
    # restricted their photo to named viewers is not shown as having an openable photo
    # to anyone else, and their file name does not travel in another member's payload.
    if not profile_grants.photo_urls_for_viewer(
            u.get("tsap_id"), profile_grants.current_viewer(), [public.get("photo_url")]):
        public["photo_url"] = ""
        public["has_photo"] = False
    # Defense in depth for imported/legacy records: member-entered text fields must not
    # bypass the structured contact lock by embedding a phone number or email address.
    return sanitize_public_payload(public)


def daily_sent_count(interests: List[Dict], from_id: str) -> int:
    """Sends made today, whatever later happened to the row.

    A withdrawn row used to drop out of this count, which turned the daily cap into a
    suggestion: send, withdraw, send again, and MAX_PER_DAY never applied. A request
    that was sent was sent, so the row status no longer filters here.
    """
    today = _now().strftime("%Y-%m-%d")
    return len([i for i in interests
                if i["from_id"] == from_id and str(i.get("created_at", "")).startswith(today)])


def existing_request(interests: List[Dict], from_id: str, to_id: str) -> Optional[Dict]:
    for i in interests:
        if i["from_id"] == from_id and i["to_id"] == to_id and i.get("status") in ("pending", "accepted"):
            return i
    return None


def withdrawn_block(interests: List[Dict], from_id: str, to_id: str) -> Optional[Dict]:
    """The request this sender withdrew from this member, while it would still be open.

    Withdrawing is not an undo. The pair stays closed until the withdrawn request's own
    expires_at, which is the seven days an unanswered request has always had: no new
    constant to explain, and the member can be told the exact date it reopens.
    """
    now = _now()
    for i in interests:
        if i["from_id"] != from_id or i["to_id"] != to_id or i.get("status") != "withdrawn":
            continue
        try:
            when = datetime.fromisoformat(str(i.get("expires_at") or ""))
        except (TypeError, ValueError):
            continue
        if when > now:
            return i
    return None


def has_expirable(interests: List[Dict]) -> bool:
    """Cheap read-only pre-check: could ``expire_old`` change any record right now?

    Deliberately over-approximates (it ignores whether the requester exists), so a
    False result guarantees ``expire_old`` would return 0 and mutate nothing.
    """
    if not AUTO_EXPIRE_CHECK:
        return False
    limit = _now() - timedelta(days=EXPIRY_DAYS)
    for record in interests:
        status = record.get("status")
        if status not in ("pending", "expired"):
            continue
        if status == "expired" and record.get("credit_refunded"):
            continue
        try:
            if datetime.fromisoformat(str(record.get("created_at", ""))) >= limit:
                continue
        except (TypeError, ValueError):
            continue
        return True
    return False


def expire_old(interests: List[Dict], users: Optional[List[Dict]] = None) -> int:
    """Expire unanswered requests and return their spent request credit once.

    ``users`` is supplied by the API so the credit is actually restored, not just
    described as refunded in the UI. The record flag makes repeated inbox/sent
    reads idempotent. Legacy callers without a user store still get status-only
    expiry; production API routes always pass the user list.
    """
    if not AUTO_EXPIRE_CHECK:
        return 0
    changed = 0
    limit = _now() - timedelta(days=EXPIRY_DAYS)
    by_id = {str(user.get("tsap_id", "")): user for user in (users or []) if user.get("tsap_id")}
    with _EXPIRY_LOCK:
        for record in interests:
            if record.get("status") not in ("pending", "expired"):
                continue
            try:
                if datetime.fromisoformat(str(record.get("created_at", ""))) >= limit:
                    continue
            except (TypeError, ValueError):
                continue

            record_changed = False
            if record.get("status") == "pending":
                record["status"] = "expired"
                record["status_at"] = _now().isoformat()
                record_changed = True

            requester = by_id.get(str(record.get("from_id", "")))
            if requester is not None and not record.get("credit_refunded"):
                try:
                    spent = max(1, int(record.get("credit_spent", 1) or 1))
                except (TypeError, ValueError):
                    spent = 1
                requester["credits"] = max(0, int(requester.get("credits", 0) or 0)) + spent
                record["credit_refunded"] = True
                record["credit_refund_reason"] = "expired_no_response"
                record["credit_refunded_at"] = _now().isoformat()
                record_changed = True

            if record_changed:
                changed += 1
    return changed


# ------------------------------------------------------------------ core flow
def can_send_interest(frm: Dict, to: Dict, interests: List[Dict]) -> Tuple[bool, str]:
    if not frm or not to:
        return False, "TSAP ID correct గా ఇవ్వండి"
    if frm.get("tsap_id") == to.get("tsap_id"):
        return False, "మీ profile కి మీరు request pampalervu 🙂"
    g1, g2 = (frm.get("gender") or "").lower(), (to.get("gender") or "").lower()
    if g1 and g2 and g1 == g2:
        return False, "Telugu matrimony లో opposite gender కి మాత్రమే interest pampali"
    if existing_request(interests, frm["tsap_id"], to["tsap_id"]):
        return False, "ఈ profile కి already request pampincharu — reply కోసం wait చెయ్యండి"
    withdrawn = withdrawn_block(interests, frm["tsap_id"], to["tsap_id"])
    if withdrawn:
        until = str(withdrawn.get("expires_at") or "")[:10]
        return False, (f"ఈ profile కి మీరు request withdraw చేశారు — {until} వరకు మళ్లీ పంపలేరు"
                       " (withdrawn request, closed until its original expiry)")
    if int(frm.get("credits", 0)) <= 0:
        return False, "credits_ledu"
    if daily_sent_count(interests, frm["tsap_id"]) >= MAX_PER_DAY:
        return False, f"Rojuki {MAX_PER_DAY} requests limit — రేపు మళ్లీ try చెయ్యండి (spam block)"
    return True, "ok"


def create_interest(frm: Dict, to: Dict, note: str = "", score: Optional[int] = None,
                    reasons: Optional[List[str]] = None, channel: str = "website",
                    observations: Optional[List[str]] = None) -> Dict:
    """Create a consent request; legacy scores are ignored and factual details stay neutral."""
    factual_observations = observations if observations is not None else reasons
    rec = {
        "request_id": _id("REQ"),
        "from_id": frm["tsap_id"],
        "to_id": to["tsap_id"],
        "from_name": frm.get("full_name", ""),
        "to_name": to.get("full_name", ""),
        "note": (note or "").strip()[:280],
        "observations": (factual_observations or [])[:4],
        "status": "pending",           # pending | accepted | declined | expired | withdrawn
        "channel": channel,
        "credit_spent": 1,
        "credit_refunded": False,
        "contact_shared": False,
        "created_at": _now().isoformat(),
        "status_at": _now().isoformat(),
        "expires_at": (_now() + timedelta(days=EXPIRY_DAYS)).isoformat(),
    }
    return rec


def respond_interest(rec: Dict, owner: Dict, requester: Dict, action: str) -> Dict:
    """Owner accept/decline; acceptance grants in-service contact access."""
    action = (action or "").lower()
    if rec.get("status") != "pending":
        return {"success": False, "message": f"ఈ request already {rec.get('status')} — ఇంకా action లేదు"}
    rec["status_at"] = _now().isoformat()
    out = {"success": True, "request_id": rec["request_id"], "action": action}
    if action == "accept":
        rec["status"] = "accepted"
        rec["contact_shared"] = True
        # Masked only: the full number is reached through the single-use contact QR
        # on the other member's profile page (contact_reveal), never in a JSON list.
        out["owner_phone"] = mask_phone(owner.get("phone", ""))
        out["requester_phone"] = mask_phone(requester.get("phone", ""))
        out["contact_access_granted"] = True
        out["message"] = "✅ Accept అయ్యింది — accepted-request account views లో contact access అందుబాటులో ఉంది; notification delivery నిర్ధారించబడలేదు."
    elif action == "decline":
        rec["status"] = "declined"
        if REFUND_ON_DECLINE:
            rec["credit_refunded"] = True
            out["refund"] = 1
        out["message"] = "Request decline అయ్యింది" + (" — మీ credit refund అయ్యింది ✅" if REFUND_ON_DECLINE else "")
    elif action == "withdraw":
        rec["status"] = "withdrawn"
        out["message"] = "Request withdraw అయ్యింది"
    else:
        return {"success": False, "message": "action = accept | decline | withdraw"}
    return out


# ------------------------------------------------------------------ WhatsApp texts
def interest_to_owner_text(requester: Dict, owner: Dict, rec: Dict) -> str:
    """Owner కి message — requester profile (idi user adigina 'profile share')."""
    r = safe_user(requester)
    # The horoscope line quotes the SENDER's star to the OWNER. Whether the owner
    # may see it is the sender's setting, not the owner's, so it is resolved here
    # the same way the scorer resolves it: a sender who restricted her birth
    # details to named viewers is not quoted in a WhatsApp card either.
    try:
        _show_birth = profile_grants.birth_public_visible(
            str(r.get("tsap_id") or ""), str(owner.get("tsap_id") or ""), surface="interest_card")
    except Exception:
        _show_birth = False
    observations = "\n".join(f"  • {x}" for x in (rec.get("observations") or [])[:3])
    verification_fact = {
        "phone": "📱 Phone OTP check recorded",
        "photo": "📷 Photo review recorded",
        "id": "🪪 ID review recorded",
    }.get(str(r.get("verification_level") or ""), "")
    return (
        f"💌 *MANA VIVAHA — మీ ప్రొఫైల్‌కు INTEREST వచ్చింది!*\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"మీ ప్రొఫైల్ వివరాలు చూసి క్రింది వారు సంబంధం కోసం ఆసక్తి (Interest) తెలిపారు 👇\n\n"
        f"👤 *{r['full_name']}*  ({r['age']} సం.)\n"
        f"🆔 {r['tsap_id']}{f'  • {verification_fact}' if verification_fact else ''}\n"
        f"🎓 {r['education']} {r['education_detail']}\n"
        f"💼 {r['job']} {r['company']}\n"
        f"💰 {r['salary']}  |  📏 {r['height']}\n"
        f"📍 {r['district']}, {r['state']}{'  •  💼 ' + r['work_location'] if r['work_location'] else ''}\n"
        f"💍 {r['caste']}{' / ' + r['sub_caste'] if r['sub_caste'] else ''}"
        # Read with .get: a birth key is only present when it has a value, so a member who
        # never filled hers has no key at all and a subscript raises. The line is built the
        # same way either way - an absent value and an empty one read identically here.
        f"{'  |  గోత్రం: ' + r.get('gothram', '') if _show_birth and r.get('gothram') else ''}\n"
        + (f"🌟 నక్షత్రం / రాశి (సభ్యుడు నమోదు చేసినవి; verify అయిన జాతకం కాదు): {r.get('star') or '—'}  |  {r.get('rasi') or '—'}\n" if _show_birth else "")
        + (f"📝 *చూడటానికి profile వివరాలు (match verdict కాదు):*\n{observations}\n" if observations else "")
        + (f"📝 *సందేశం:* \"{rec['note']}\"\n" if rec.get("note") else "")
        + f"━━━━━━━━━━━━━━━━\n"
        f"📸 ఫోటో & పూర్తి వివరాలు: {SITE}/search/{r['tsap_id']}\n\n"
        f"👉 *1-క్లిక్‌తో ఆమోదించడానికి (Accept / Decline):*\n"
        f"🔗 {SITE}/requests?id={owner.get('tsap_id','')}\n\n"
        f"✅ *Accept* చేస్తే → accepted-request account views లో ఇరువైపుల contact details అందుబాటులోకి వస్తాయి.\n"
        f"ℹ️ Configured WhatsApp notification queue కావచ్చు; delivery హామీ లేదు.\n"
        f"❌ *Decline* చేస్తే → మర్యాదపూర్వకంగా తెలియజేయబడుతుంది.\n"
        f"🚫 Chatting లేదు — *డైరెక్ట్ ఫ్యామిలీ కాంటాక్ట్ మాత్రమే* (Direct Contact Only).\n"
        f"🆔 Request ID: {rec['request_id']}  •  ⏳ 7 రోజులు చెల్లుబాటు అవుతుంది\n"
        f"⚠️ మన వివాహ ఎప్పుడూ ముందస్తు అడ్వాన్స్ డబ్బులు అడగదు{SUPPORT_SUFFIX}"
    )


def interest_accepted_text(requester: Dict, owner: Dict, rec: Dict) -> str:
    """Requester notification; contact access comes from acceptance, delivery is not implied."""
    o = safe_user(owner)
    phone = str(owner.get("phone", "") or "").strip()
    phone_line = f"📞 *{phone}*" if phone else f"📞 మీ accepted request చూడండి: {SITE}/requests?id={requester.get('tsap_id','')}"
    return (
        f"🎉 *మన వివాహ (MANA VIVAHA) — శుభవార్త! మీ interest ఆమోదించబడింది!*\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"👤 *{o['full_name']}* ({o['tsap_id']}) మీ request ను accept చేశారు ✅\n\n"
        f"📞 *వారి contact:* {phone_line}\n"
        f"📍 *ప్రాంతం:* {o['district']}, {o['state']}  |  💍 *సమాజం:* {o['caste']}\n"
        f"🎓 *విద్య:* {o['education']}  |  💼 *వృత్తి:* {o['job']}\n\n"
        f"Accepted request లో మీ account ద్వారా contact details చూడవచ్చు. ఈ WhatsApp message queue/notification మాత్రమే; delivery నిర్ధారించబడలేదు.\n"
        f"💐 *మన వివాహ బృందం తరఫున శుభాకాంక్షలు!*\n"
        f"{SUPPORT_HELP_LINE}"
        f"⚠️ ముందస్తు అడ్వాన్స్ డబ్బులు / బంగారం అడిగితే independently verify చేసి report చేయండి."
    )


def interest_accepted_owner_text(owner: Dict, requester: Dict, rec: Dict) -> str:
    """Owner notification; explicitly identifies the requester's contact after acceptance."""
    r = safe_user(requester)
    phone = str(requester.get("phone", "") or "").strip()
    phone_line = f"📞 *{phone}*" if phone else f"📞 మీ accepted request చూడండి: {SITE}/requests?id={owner.get('tsap_id','')}"
    return (
        f"✅ *మన వివాహ — మీరు interest ను accept చేశారు*\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"👤 *Request చేసినవారు:* {r['full_name']} ({r['tsap_id']})\n"
        f"📞 *వారి contact:* {phone_line}\n\n"
        f"Accepted request లో requester contact మీ account view లో కూడా అందుబాటులో ఉంటుంది.\n"
        f"ఈ WhatsApp message queue/notification మాత్రమే; delivery నిర్ధారించబడలేదు.\n"
        f"⚠️ ముందస్తు అడ్వాన్స్ డబ్బులు / బంగారం అడిగితే independently verify చేసి report చేయండి."
    )


def interest_declined_text(requester: Dict, owner: Dict, rec: Dict) -> str:
    o = safe_user(owner)
    credits_left = requester.get("credits", 0)
    caste_filter = f"?caste={o.get('caste', '')}" if o.get("caste") else ""
    refund_line = (
        f"మీ account కు 1 request credit తిరిగి వచ్చింది (credits: {credits_left}); ఇది cash refund కాదు."
        if REFUND_ON_DECLINE and rec.get("credit_refunded") else
        "ఈ decline పై request credit తిరిగి రాలేదు; account లోని refund policy చూడండి."
    )
    return (
        f"🙏 *మన వివాహ (MANA VIVAHA) — సంబంధం అప్‌డేట్*\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"👤 *{o['full_name']}* ({o['tsap_id']}) ఈ ఆసక్తి రిక్వెస్ట్ను accept చేయలేదు.\n\n"
        f"{refund_line}\n\n"
        f"💚 *ఇతర profiles ను పరిశీలించండి:*\n"
        f"జాబితాలోని వివరాలు సభ్యులు అందించినవి; మీకు అవసరమైన వివరాలను స్వతంత్రంగా నిర్ధారించండి 👇\n"
        f"🔗 {SITE}/matches{caste_filter}\n\n"
        f"💡 స్పందన సమయం recipient పై ఆధారపడుతుంది; హామీ లేదు.\n"
        f"🆔 Request ID: {rec['request_id']}"
    )


def interest_notify_text(requester: Dict, owner: Dict, rec: Dict) -> str:
    """Requester కి confirmation (మన WhatsApp నుంచి)."""
    o = safe_user(owner)
    return (
        f"✅ *మన వివాహ — సంబంధం ఆసక్తి (Interest) విజయవంతంగా పంపబడింది!*\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"👤 ఎవరికి: *{o['full_name']}* ({o['tsap_id']}) — {o['district']}, {o['caste']}\n"
        f"🆔 Request ID: {rec['request_id']}\n"
        f"⏳ వారి స్పందన ఎప్పుడు వస్తుందో recipient పై ఆధారపడి ఉంటుంది; response సమయానికి హామీ లేదు.\n"
        f"📊 మిగిలిన క్రెడిట్స్: {requester.get('credits', 0)}\n"
        f"📸 వారి ప్రొఫైల్: {SITE}/search/{o['tsap_id']}\n\n"
        f"🔒 *భద్రతా విధానం:* వారు ఆమోదించిన వెంటనే మాత్రమే వారి ఫోన్ నంబర్ మీకు అందించబడుతుంది.\n"
        f"{('💡 సహాయం కోసం: ' + SUPPORT) if SUPPORT else '💡 సహాయం కోసం మీ account dashboard చూడండి.'}"
    )


# ------------------------------------------------------------------ inbox views
REMOVED_MEMBER = "Removed member"


def _profile_erased(u: Optional[Dict]) -> bool:
    """True when this member asked for deletion and the erasure has run.

    The request row survives so the counterparty's record and the credit audit stay
    true; the person in it does not. The row renders them as "Removed member"
    rather than as a blank name, so the other member sees what happened to the
    record instead of a broken one.
    """
    return isinstance(u, dict) and str(u.get("erasure_state") or "") == "erased"


def _profile_deactivated(u: Optional[Dict]) -> bool:
    """A deactivated profile is hidden from the other member, not deleted from the row.

    Deletion closes a member's requests but keeps the record, so a restore can put
    the row back. What must not survive is the person: name, age, caste, job and the
    verification flags are personal data that "delete my account" withdraws. Callers
    keep the request row and serialize an empty profile instead.
    """
    if not isinstance(u, dict):
        return True
    # married_fixed is unreachable here today (a married member is never serialized
    # to another member by any other path), and it stays: the belt-and-braces clause
    # is what stops it becoming reachable later without anyone noticing.
    if str(u.get("status") or "").strip().lower() in {"deleted", "married_fixed", "hidden", "inactive"}:
        return True
    return u.get("is_active") is False


# Public alias: the shortlist serializer in main.py uses the same rule, so one
# definition decides what "deactivated" means across every member-facing list.
profile_deactivated = _profile_deactivated


def _never_connected(row: Dict) -> bool:
    """True when this request never became a connection between the two members.

    A row the other member accepted is a connection: each person holds the other's
    number, and the row is part of a conversation already under way. Anything else
    (pending, withdrawn, declined, expired) is a name that was only ever sitting in
    a queue.
    """
    before = str(row.get("status_before_deactivation") or "").strip().lower()
    if before:
        return before != "accepted"
    return str(row.get("status") or "").strip().lower() != "accepted"


def counterpart_unavailable(row: Dict, counterpart: Optional[Dict]) -> bool:
    """Whether this row must stop showing the other member.

    A hidden profile keeps the row, so the counterparty's record and the credit
    audit stay true, and it keeps the name and the note where the two members were
    actually in touch. Where nobody ever answered, the row shows a neutral label
    and the note is withdrawn: the person in it asked not to be seen, and a note
    nobody replied to is their words, not a conversation.

    Read-time projection only. The stored row keeps the name and the note, so a
    restore puts the name back and erasure stays the only path that rewrites rows.
    """
    return _profile_deactivated(counterpart) and _never_connected(row)


UNAVAILABLE_MEMBER = "Unavailable member"


def _counterpart_label(counterpart: Optional[Dict], member_visible: bool) -> str:
    """The one label this counterpart gets, or "" when the member may be shown.

    Erased is checked first and always says so. Erasure is a state the member chose
    to be in and it is permanent, and reporting "unavailable" for an erased member
    would tell a stranger the record still exists and is merely restricted.

    Every other reason - staff-hidden, blocked, unapproved, masked, or anything
    added later - shares the second label, so a stranger cannot tell a moderation
    action from a member's own privacy choice. The reason stays in the audit log and
    never in the response.
    """
    if _profile_erased(counterpart):
        return REMOVED_MEMBER
    return "" if member_visible else UNAVAILABLE_MEMBER


_HISTORY_FIELDS = (
    "request_id", "from_id", "to_id", "from_name", "to_name", "status", "created_at",
    "status_at", "expires_at", "credit_spent", "credit_refunded", "revoked_at",
)
_QUEUE_FIELDS = ("owner_queued", "sender_queued", "queued_at", "recorded_at", "created_at")


def member_request_view(row: Dict, *, hide_sender: bool = False, hide_recipient: bool = False) -> Dict:
    """Keep the request history but never send stored personal copies of a hidden member."""
    if not (hide_sender or hide_recipient):
        return dict(row)
    item = {key: row[key] for key in _HISTORY_FIELDS if key in row}
    if hide_sender:
        item["from_name"] = UNAVAILABLE_MEMBER
    if hide_recipient:
        item["to_name"] = UNAVAILABLE_MEMBER
    # Notes, translated text, observations and unknown legacy fields may quote either party.
    item.update(counterpart_unavailable=True, note="", note_en="", contact_shared=False)
    if isinstance(row.get("notification_queue"), dict):
        item["notification_queue"] = {key: row["notification_queue"][key] for key in _QUEUE_FIELDS
                                      if key in row["notification_queue"]}
    return item


def inbox_for(user: Dict, users: List[Dict], interests: List[Dict],
              member_visible_fn=None) -> Dict:
    """Received requests — contact owner accept చేసిన తర్వాత మాత్రమే కనిపిస్తుంది."""
    me = user["tsap_id"]
    recv = [i for i in interests if i["to_id"] == me]
    recv.sort(key=lambda x: (x.get("status") != "pending", x.get("created_at", "")), reverse=False)
    out = []
    for i in recv:
        req_user = next((u for u in users if u["tsap_id"] == i["from_id"]), None)
        hidden = _profile_deactivated(req_user)
        item = member_request_view(i, hide_sender=hidden)
        # Strip old numeric match/trust fields and generated reasons from persisted requests.
        for key in ("score", "match_score", "compatibility_score", "trust_score", "grade", "reasons"):
            item.pop(key, None)
        member_visible = (bool(member_visible_fn(req_user)) if member_visible_fn
                          else not _profile_deactivated(req_user))
        erased = _profile_erased(req_user)
        label = _counterpart_label(req_user, member_visible)
        item["requester"] = ({"full_name": REMOVED_MEMBER} if erased
                             else safe_user(req_user) if member_visible else {})
        if label:
            item["from_name"] = label
        # Erasure says so; every other reason shares one neutral label, and the
        # shared label is what the row carries so nothing downstream re-derives it.
        item["counterpart_unavailable"] = bool(label and not erased)
        if item["counterpart_unavailable"]:
            # The note is the member's own words to someone who never answered it.
            item["note"] = ""
            item["note_en"] = ""
        # Only a live pending row invites an accept; a closed row must not print a
        # string that asks for an action it no longer offers.
        if i.get("contact_shared") and member_visible:
            item["requester_phone"] = mask_phone((req_user or {}).get("phone", ""))
        elif i.get("status") == "pending" and member_visible:
            item["requester_phone"] = "🔒 accept చెయ్యండి"
        else:
            item["requester_phone"] = "🔒"
        item["actions"] = ["accept", "decline"] if i.get("status") == "pending" and member_visible else []
        out.append(item)
    return {
        "tsap_id": me,
        "pending": len([x for x in out if x["status"] == "pending"]),
        "accepted": len([x for x in out if x["status"] == "accepted"]),
        "declined": len([x for x in out if x["status"] == "declined"]),
        "expired": len([x for x in out if x["status"] == "expired"]),
        "received": out,
    }


def sent_for(user: Dict, users: List[Dict], interests: List[Dict],
             member_visible_fn=None) -> Dict:
    me = user["tsap_id"]
    sent = [i for i in interests if i["from_id"] == me]
    sent.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    out = []
    for i in sent:
        to_user = next((u for u in users if u["tsap_id"] == i["to_id"]), None)
        hidden = _profile_deactivated(to_user)
        item = member_request_view(i, hide_recipient=hidden)
        # Do not surface legacy score labels or unreviewed generated reasons.
        # Factual observations on newly-created requests are neutral and explicit.
        for key in ("score", "match_score", "compatibility_score", "trust_score", "grade", "reasons"):
            item.pop(key, None)
        member_visible = (bool(member_visible_fn(to_user)) if member_visible_fn
                          else not _profile_deactivated(to_user))
        erased = _profile_erased(to_user)
        label = _counterpart_label(to_user, member_visible)
        item["profile"] = ({"full_name": REMOVED_MEMBER} if erased
                           else safe_user(to_user) if member_visible else {})
        if label:
            item["to_name"] = label
        item["counterpart_unavailable"] = bool(label and not erased)
        if item["counterpart_unavailable"]:
            item["note"] = ""
            item["note_en"] = ""
        item["contact"] = (mask_phone((to_user or {}).get("phone", ""))
                           if i.get("status") == "accepted" and member_visible
                           else "🔒 accept అయ్యాక")
        out.append(item)
    return {
        "tsap_id": me,
        "pending": len([x for x in out if x["status"] == "pending"]),
        "accepted": len([x for x in out if x["status"] == "accepted"]),
        "sent": out,
    }

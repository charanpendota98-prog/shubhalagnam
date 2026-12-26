"""
TSAP Matrimony — DB Models + Pydantic Schemas
Pin-to-Pin Perfect Advanced
"""
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum
import re
import unicodedata


_NEVER_MARRIED_ALIASES = {
    "pelli kaledu", "pelli kaaledu", "pelli kaledu / first marriage",
    "never married", "never married / first marriage", "never married first marriage",
    "unmarried", "not married", "single", "first marriage",
    "పెళ్లి కాలేదు", "పెళ్లికాలేదు",
}


def is_never_married_status(value: object) -> bool:
    """Recognize first-marriage labels consistently across registration and profile views."""
    normalized = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    normalized = re.sub(r"[_\u2010-\u2015-]+", " ", normalized)
    normalized = re.sub(r"\s*/\s*", " / ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return (
        normalized in _NEVER_MARRIED_ALIASES
        or ("pelli" in normalized and "kaledu" in normalized)
        or "కాలేదు" in normalized
        or ("never" in normalized and "married" in normalized)
    )

# Marital-status labels the site writes in more than one vocabulary: registration
# stores "Pelli Kaledu" (and Telugu), the partner-preference form stores
# "Never Married"/"Divorced"/"Widowed", and older records carry "Widower",
# "Awaiting Divorce" or "Separated". Matching on the raw text silently drops
# profiles, so both sides are compared by the state they mean.
_MARITAL_CLASS_MARKERS = (
    # "awaiting divorce" also contains "divorc", so it is tested first.
    ("awaiting_divorce", ("awaiting divorce", "await divorce", "awaiting", "ఎదురుచూ")),
    ("divorced", ("divorc", "విడాకు")),
    ("separated", ("separat", "విడిగా")),
    ("widowed", ("widow", "వితంతు", "విధురు")),
)


def marital_status_class(value: object) -> str:
    """The marital state a label means, or "" when the label is not one we know."""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    if not text:
        return ""
    if is_never_married_status(text):
        return "never_married"
    for name, markers in _MARITAL_CLASS_MARKERS:
        if any(marker in text for marker in markers):
            return name
    return ""


# ---------------------------------------------------------------- vocabulary
# The site writes the same fact in more than one vocabulary: the preference form
# says "Software / IT Professional" and a profile says "Software Engineer", a
# qualification is "B.Tech / B.E." on one screen and "B.Tech" on another, and a
# state is "TS" in one place and "Telangana" in another. Comparing those as raw
# strings is how a filter silently stops matching, so every comparison that
# decides "does this profile match what the member asked for" goes through a
# function here instead of through ==.

_STATE_ALIASES = {
    "TS": {"ts", "telangana", "telengana", "telangana state", "తెలంగాణ"},
    "AP": {"ap", "andhra", "andhra pradesh", "ఆంధ్రప్రదేశ్", "ఆంధ్ర"},
}


def _vocab_text(value: object) -> str:
    """Lower-cased, unpunctuated, single-spaced text for vocabulary lookup."""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = re.sub(r"[.,/\\()\[\]{}\-_]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def state_code(value: object) -> str:
    """The state a label means ("TS", "AP"), or "" when it is not one we know."""
    text = _vocab_text(value)
    if not text:
        return ""
    for code, aliases in _STATE_ALIASES.items():
        if text in aliases:
            return code
    return ""


def states_match(candidate_value: object, wanted: object) -> bool:
    """True when the candidate's state means one of the member's chosen states."""
    choices = [wanted] if isinstance(wanted, str) else list(wanted or [])
    mine = state_code(candidate_value)
    if not mine:
        return False
    return any(state_code(choice) == mine for choice in choices)


_RELIGION_MARKERS = (
    ("hindu", ("hindu", "hindhu", "హిందూ")),
    ("muslim", ("muslim", "islam", "ఇస్లాం", "ముస్లిం", "ముస్లిమ్")),
    ("christian", ("christian", "catholic", "protestant", "క్రైస్తవ", "క్రిస్టియన్")),
)


def religion_class(value: object) -> str:
    """The religion a label means ("hindu" / "muslim" / "christian"), or ""."""
    text = _vocab_text(value)
    if not text:
        return ""
    for name, markers in _RELIGION_MARKERS:
        if any(marker in text for marker in markers):
            return name
    return ""


# Education ladder, lowest first. A higher qualification meets a lower
# preference ("M.Tech / M.E." satisfies "B.Tech / B.E."), which is how a member
# reads "graduate" on a preference form: the level they chose and above.
_EDUCATION_TIERS = (
    (1, ("10th", "12th", "intermediate", "ssc", "high school", "పదో తరగతి", "ఇంటర్")),
    (2, ("diploma", "polytechnic", "iti", "డిప్లొమా", "పాలిటెక్నిక్")),
    (3, ("b tech", "b e", "be", "b sc", "bsc", "bca", "b com", "bcom", "ba", "bba",
         "b pharm", "bpharm", "mbbs", "bds", "bpt", "bams", "bhms", "llb", "bachelor",
         "degree", "graduate", "బి టెక్", "బి.టెక్", "బి.ఇ", "డిగ్రీ")),
    (4, ("m tech", "m e", "me", "m sc", "msc", "mca", "m com", "mcom", "ma", "mba",
         "m pharm", "mpharm", "md", "ms in usa", "ms abroad", "mds", "mpt", "llm",
         "master", "post graduate", "postgraduate", "ఎం టెక్", "ఎం.టెక్", "ఎం.ఎస్",
         "ఎం.సి.ఎ", "పి.జి", "పీజీ")),
    (5, ("dm", "m ch", "mch", "ph d", "phd", "doctorate", "super specialist", "సూపర్ స్పెషలిస్ట్")),
)
_EDUCATION_TIERS_NORM = tuple(
    (tier, tuple(_vocab_text(marker) for marker in markers)) for tier, markers in _EDUCATION_TIERS
)


def education_level(value: object) -> int:
    """Ladder position of a qualification label (0 when we cannot tell)."""
    text = _vocab_text(value)
    if not text:
        return 0
    # "Degree / Post Graduate" is one option meaning a degree and above, not a
    # post-graduate qualification: the category label starts at the degree rung.
    if "degree" in text and "post graduate" in text:
        return 3
    padded = f" {text} "
    tiers = set()
    for tier, markers in _EDUCATION_TIERS_NORM:
        for marker in markers:
            if marker and (text == marker or f" {marker} " in padded):
                tiers.add(tier)
    # One option may name two rungs ("BPT / MPT", "Degree / Post Graduate").
    # What a member selects there is the lower one: the option is the floor they
    # will accept, not the ceiling.
    return min(tiers) if tiers else 0


def educations_match(candidate_value: object, wanted: object, allow_higher: bool = True) -> str:
    """"met" / "differs" / "unknown" for a qualification preference.

    A label we cannot place is unknown, never differs: not recognising a degree
    must never cost a member a match. allow_higher keeps the ladder reading a
    member expects, where a post-graduate satisfies "graduate".
    """
    choices = [wanted] if isinstance(wanted, str) else list(wanted or [])
    wanted_levels = [education_level(choice) for choice in choices]
    wanted_levels = [level for level in wanted_levels if level]
    if not wanted_levels:
        return "unknown"
    mine = education_level(candidate_value)
    if not mine:
        return "unknown"
    if allow_higher:
        return "met" if mine >= min(wanted_levels) else "differs"
    return "met" if mine in wanted_levels else "differs"


# ---------------------------------------------------------------- jobs
# The occupation lists never agreed: the profile list says "Software Engineer"
# while the preference list says "Software / IT Professional", so a correct
# match read as a miss. Every job label the site ships maps to an internal
# family identifier and the comparison is between families. Identifiers are the
# vocabulary; labels are aliases into it, so a copy pass may rewrite a label
# without changing a match.

JOB_FAMILIES = frozenset({
    "software", "data", "engineering_management", "medicine", "nursing",
    "government", "civil_services", "banking", "finance", "accounting",
    "teaching", "academia", "legal", "defence", "business", "self_employed",
    "core_engineering", "design", "hr_sales", "support_ops", "agriculture",
    "logistics", "homemaker", "student", "not_working",
})

# Preference labels that select nothing in particular. They are not families,
# and a wildcard is never a reason to exclude anybody.
_JOB_WILDCARDS = frozenset({
    "any working professional", "any working or homemaker", "any working",
    "nri working abroad", "nri working abroad usa uk canada gulf",
})

# "Private Firm" is the one default that means the whole private sector.
_PRIVATE_SECTOR = frozenset({
    "software", "data", "engineering_management", "banking", "finance",
    "accounting", "design", "hr_sales", "support_ops", "teaching", "academia",
    "core_engineering", "legal",
})

_JOB_LABELS = {
    # profile occupation list
    "software engineer": ("software",),
    "software architect lead": ("software",),
    "engineering manager": ("engineering_management",),
    "data scientist ai engineer": ("data",),
    "doctor physician": ("medicine",),
    "surgeon medical specialist": ("medicine",),
    "dentist": ("medicine",),
    "pharmacist": ("medicine",),
    "staff nurse healthcare": ("nursing",),
    "govt employee central state": ("government",),
    "ias ips group 1 officer": ("civil_services",),
    "bank officer po manager": ("banking",),
    "teacher school faculty": ("teaching",),
    "lecturer assistant professor": ("academia",),
    "professor dean": ("academia",),
    "chartered accountant ca": ("accounting",),
    "financial analyst auditor": ("finance",),
    "business owner entrepreneur": ("business",),
    "civil engineer builder": ("core_engineering",),
    "mechanical electrical engineer": ("core_engineering",),
    "lawyer legal advisor": ("legal",),
    "police officer defence army": ("defence",),
    "architect interior designer": ("design",),
    "graphic ui ux designer": ("design",),
    "hr marketing sales manager": ("hr_sales",),
    "customer support operations": ("support_ops",),
    "farmer farm owner": ("agriculture",),
    "driver logistics": ("logistics",),
    "self employed freelancer": ("self_employed",),
    "housewife homemaker": ("homemaker",),
    "not working student": ("student", "not_working"),
    # preference labels, bride list
    "not working looking for job": ("not_working",),
    "software it professional": ("software", "data"),
    "govt employee psu bank": ("government", "civil_services", "banking"),
    "doctor medical healthcare": ("medicine",),
    "teacher lecturer professor": ("teaching", "academia"),
    "banking financial analyst": ("banking", "finance"),
    "hr admin corporate": ("hr_sales", "support_ops"),
    "business entrepreneur": ("business", "self_employed"),
    "student higher studies": ("student",),
    # preference labels, groom list
    "govt employee psu central state": ("government", "civil_services"),
    "doctor surgeon medical specialist": ("medicine",),
    "ias ips civil services group 1": ("civil_services",),
    "chartered accountant ca finance": ("accounting", "finance"),
    "business owner industrialist builder": ("business",),
    "core engineer civil mech electrical": ("core_engineering",),
    "professor lecturer scientist": ("academia",),
    "lawyer legal professional": ("legal",),
    "defence police army officer": ("defence",),
    # defaults the preference builder writes
    "govt employee psu": ("government", "civil_services"),
    "doctor medical": ("medicine",),
    "banking finance": ("banking", "finance"),
    "business self employed": ("business", "self_employed"),
    "private firm": tuple(sorted(_PRIVATE_SECTOR)),
}

_JOB_LABELS_NORM = {_vocab_text(label): frozenset(families) for label, families in _JOB_LABELS.items()}


def job_families(value: object) -> frozenset:
    """The job families a label means; empty when we do not recognise it."""
    text = _vocab_text(value)
    if not text:
        return frozenset()
    return _JOB_LABELS_NORM.get(text, frozenset())


def jobs_match(candidate_value: object, wanted: object) -> str:
    """"met" / "differs" / "unknown" for a job preference, or "" when it cannot
    be counted at all.

    A title we do not recognise is unknown, never differs: not recognising a job
    must never cost a member a match. Wildcards and preference labels we do not
    recognise select nothing, so they are skipped rather than treated as a
    reason to exclude; if every choice was one of those, the preference is not
    counted.
    """
    choices = [wanted] if isinstance(wanted, str) else list(wanted or [])
    wanted_families = set()
    for choice in choices:
        text = _vocab_text(choice)
        if not text or text in _JOB_WILDCARDS:
            continue
        wanted_families |= _JOB_LABELS_NORM.get(text, frozenset())
    if not wanted_families:
        return ""
    mine = job_families(candidate_value)
    if not mine:
        return "unknown"
    return "met" if (mine & wanted_families) else "differs"


def marital_status_matches(candidate_value: object, wanted: object) -> bool:
    """True when the candidate's own label means one of the member's chosen labels.

    Labels the site does not recognise fall back to plain text overlap, so an
    unusual value is compared literally instead of being rejected outright.
    """
    if isinstance(wanted, str):
        choices = [wanted]
    elif isinstance(wanted, (list, tuple, set)):
        choices = list(wanted)
    else:
        choices = []
    wanted_classes = {marital_status_class(choice) for choice in choices}
    wanted_classes.discard("")
    cls = marital_status_class(candidate_value)
    if cls and wanted_classes:
        return cls in wanted_classes
    candidate_text = str(candidate_value or "").strip().casefold()
    if not candidate_text:
        return False
    for choice in choices:
        choice_text = str(choice or "").strip().casefold()
        if choice_text and (choice_text == candidate_text
                            or choice_text in candidate_text
                            or candidate_text in choice_text):
            return True
    return False


class Gender(str, Enum):
    Bride = "Bride"
    Groom = "Groom"

class MaritalStatus(str, Enum):
    never_married = "Pelli Kaledu"
    divorced = "Vidakuulu"
    widow = "Widow/Widower"
    handicapped = "Handicapped"

class State(str, Enum):
    TS = "TS"
    AP = "AP"

# Request: Register
class RegisterRequest(BaseModel):
    # Advanced Full Form - All matrimony typical
    full_name: Optional[str] = ""
    gender: Gender
    dob: Optional[str] = ""  # YYYY-MM-DD
    dob_correct: Optional[bool] = False  # Correct DOB tick
    birth_time: Optional[str] = ""  # HH:MM
    age: int = Field(..., ge=18, le=60)
    height: str
    weight: Optional[str] = ""
    blood_group: Optional[str] = ""
    marital_status: MaritalStatus
    physical_status: Optional[str] = "Normal"
    mother_tongue: Optional[str] = "Telugu"
    body_type: Optional[str] = "Average"
    complexion: Optional[str] = ""
    # Family
    father_name: Optional[str] = ""
    father_occupation: Optional[str] = ""
    mother_name: Optional[str] = ""
    mother_occupation: Optional[str] = ""
    family_type: Optional[str] = "Nuclear"
    family_values: Optional[str] = "Traditional"
    family_status: Optional[str] = "Middle Class"
    brothers: Optional[str] = "0"
    brothers_married: Optional[str] = "0"
    sisters: Optional[str] = "0"
    sisters_married: Optional[str] = "0"
    native_place: Optional[str] = ""
    about_family: Optional[str] = ""
    # Astro Caste
    caste: str
    sub_caste: Optional[str] = ""
    gothram: Optional[str] = ""
    star: Optional[str] = ""
    rasi: Optional[str] = ""
    dosham: Optional[str] = "No"
    moola_nakshatram: Optional[str] = "No"
    # Edu Career
    education: str
    education_detail: Optional[str] = ""
    college: Optional[str] = ""
    job: str
    company: Optional[str] = ""
    salary: str
    work_location: Optional[str] = ""
    about_myself: Optional[str] = ""
    # Location Contact
    state: State
    district: str
    mandal: Optional[str] = ""
    current_city: Optional[str] = ""
    pincode: Optional[str] = ""
    phone: str = Field(..., min_length=10, max_length=15)
    email: Optional[str] = ""
    referral_code: Optional[str] = ""
    photo_private: bool = False
    expectations: Optional[str] = ""
    # Expectations Builder JSON
    exp_age_min: Optional[str] = ""
    exp_age_max: Optional[str] = ""
    exp_height_min: Optional[str] = ""
    exp_height_max: Optional[str] = ""
    exp_caste: Optional[str] = ""
    exp_job: Optional[str] = ""
    exp_location: Optional[str] = ""

class UserDB(BaseModel):
    id: int
    tsap_id: str  # TSAP-M-2025-1042
    gender: Gender
    age: int
    height: str
    marital_status: MaritalStatus
    caste: str
    sub_caste: str
    gothram: str
    star: str
    education: str
    job: str
    salary: str
    state: State
    district: str
    mandal: str
    phone_masked: str = "🔒 •••••"
    contact_locked: bool = True
    referral_code: str
    referred_by: Optional[str] = ""  # who referred this user
    photo_urls: List[str]
    card_url: str
    is_verified: bool = False
    is_approved: bool = False
    privacy_mode: str = "public"  # public / private
    credits: int = 3
    plan: str = "FREE"  # FREE, S_99, S_199, S_299, S_499, BUREAU_999, BUREAU_2999
    plan_expiry: Optional[datetime] = None
    source_channel: Optional[str] = ""  # deep link source
    created_at: datetime = Field(default_factory=datetime.utcnow)
    score_boost: int = 0  # premium gets boost

class MatchResult(BaseModel):
    matched_user_id: str
    observations: List[str] = Field(default_factory=list)
    is_paid_unlock: bool = False
    is_sent: bool = False

class CreditTransaction(BaseModel):
    user_id: str
    change: int  # +10, -1
    reason: str  # "PAY_99", "VIEW_NUMBER", "REFERRAL_BONUS", "ADMIN_GIFT"
    created_at: datetime = Field(default_factory=datetime.utcnow)

class ReferralCommission(BaseModel):
    referrer_code: str  # TSAP-REF-1042 or BROKER-xxx
    referred_user_id: str
    amount: int  # 20 or 30
    type: str  # USER, BROKER, BUREAU
    status: str = "PENDING"  # PENDING, PAID
    created_at: datetime = Field(default_factory=datetime.utcnow)

class PaymentDB(BaseModel):
    id: str
    user_id: str
    amount: int
    razorpay_order_id: str
    razorpay_payment_id: Optional[str] = ""
    status: str  # CREATED, PAID, FAILED
    credits_added: int
    verified_at: Optional[datetime] = None

class ChannelPost(BaseModel):
    id: int
    user_tsap_id: str
    channel_username: str  # Exact configured Telegram username, when supplied
    telegram_message_id: Optional[int] = None
    posted_at: datetime = Field(default_factory=datetime.utcnow)
    post_type: str = "NEW"  # NEW, BOOST, TOP_OF_DAY

# For API responses
class RegisterResponse(BaseModel):
    tsap_id: str
    card_url: str
    credits: int
    message_telugu: str
    # 🔐 WAVE 9 — auth token (private API IDOR fix) + privacy/clarity fields
    auth_token: str = ""
    phone_masked: str = ""
    phone_verified: bool = False
    # Whether this deployment can verify a phone at all. The result screen shows the
    # unverified chip only where the member could act on it, and asking a second endpoint
    # for that answer left a window where a flaky call hid a true fact. Same expression as
    # /api/auth/capabilities (main.py), so the two cannot disagree.
    phone_otp: bool = False
    is_approved: bool = False
    duplicate_phone: bool = False
    quality: Optional[Dict[str, Any]] = None
    # The review gate's own view of this profile: N of 8 core fields, what is
    # missing, and the labels the success screen shows. One list, two readers.
    review: Optional[Dict[str, Any]] = None
    message_plan_telugu: str = ""
    next_steps: List[str]
    auto_post_queue: List[str]
    top_3_matches: List[MatchResult]
    # Candidate destinations and approval-gated publish queue status; queue does not confirm delivery.
    publish_queued: bool = False
    publish_targets: List[str] = []
    publish_reason: str = "awaiting_profile_approval"
    namaste_queued: bool = False
    welcome_status: Optional[Dict[str, Any]] = None
    share_kit: Optional[Dict[str, Any]] = None
    share_text: str = ""
    # 🤝 Referral 2.0 — mee sontha code/link + friend code nunchi vachina bonus
    referral: Optional[Dict[str, Any]] = None
    # 🎁 WAVE 10 — register avvagane WhatsApp ki velle "3 profiles + caste channel links" pack
    welcome_pack: Optional[Dict[str, Any]] = None
    # 📧 WAVE 22 — email verification status (code eppatiki client ki raadu; status matrame)
    email_verify: Optional[Dict[str, Any]] = None

class SearchResponse(BaseModel):
    profile: UserDB
    can_view_number: bool
    credits_needed: int
    observations: List[str] = Field(default_factory=list)
    differences: List[str] = Field(default_factory=list)
    preference_checks: List[Dict[str, Any]] = Field(default_factory=list)
    is_photo_blur: bool

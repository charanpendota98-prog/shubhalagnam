"""Optional filtering helpers for explicit age rules and NRI data.

These helpers do not infer compatibility from profession categories. Ranking of
profiles must use saved member preferences and actual recency only.
"""
from __future__ import annotations

from datetime import date
from hardening import is_explicit_true
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# 1. AGE RULE
# ---------------------------------------------------------------------------

def parse_dob(dob: str) -> Optional[date]:
    """'YYYY-MM-DD' → date · junk → None (crash ledu)."""
    try:
        y, m, d = str(dob or "").strip().split("-")
        return date(int(y), int(m), int(d))
    except Exception:
        return None


def _roles(a: Dict, b: Dict) -> Tuple[Optional[Dict], Optional[Dict]]:
    """(bride, groom) — same gender/unknown → (None, None)."""
    ga, gb = (a or {}).get("gender"), (b or {}).get("gender")
    if ga == "Bride" and gb == "Groom":
        return a, b
    if ga == "Groom" and gb == "Bride":
        return b, a
    return None, None


def age_rule_check(a: Dict, b: Dict) -> Dict:
    """Report available age facts only; never exclude or rank a pair by gendered age rules."""
    bride, groom = _roles(a, b)
    if not bride:
        return {"applicable": False, "blocked": False, "reason": "roles_unknown",
                "note_telugu": "వయస్సు పోలికకు Bride/Groom వివరాలు రెండూ అందుబాటులో లేవు."}
    bd, gd = parse_dob(bride.get("dob", "")), parse_dob(groom.get("dob", ""))
    if bd and gd:
        gap = (bd - gd).days
        return {"applicable": True, "blocked": False, "reason": "age_details_available",
                "gap_days": gap, "via": "dob",
                "note_telugu": f"సభ్యులు నమోదు చేసిన పుట్టిన తేదీల మధ్య {abs(gap)} రోజుల తేడా ఉంది; తేదీలను స్వతంత్రంగా నిర్ధారించండి."}
    try:
        ba, ga = int(bride.get("age") or 0), int(groom.get("age") or 0)
    except (TypeError, ValueError, OverflowError):
        ba, ga = 0, 0
    if 18 <= ba <= 100 and 18 <= ga <= 100:
        gap = abs(ba - ga)
        return {"applicable": True, "blocked": False, "reason": "age_details_available",
                "gap_years": gap, "via": "age_years",
                "note_telugu": f"సభ్యులు నమోదు చేసిన వయస్సుల మధ్య {gap} సంవత్సరాల తేడా ఉంది; పుట్టిన తేదీలను స్వతంత్రంగా నిర్ధారించండి."}
    return {"applicable": True, "blocked": False, "reason": "age_unknown", "via": "unknown",
            "note_telugu": "వయస్సు వివరాలు అందుబాటులో లేవు; ఎలాంటి age-based exclusion చేయలేదు."}


def age_priority_key(me: Dict, other: Dict) -> Tuple[int, int]:
    """Neutral compatibility helper; ages do not affect ranking."""
    return (0, 0)


def filter_age_ok(me: Dict, pool: list) -> Dict:
    """Legacy name: return candidates unchanged; age suitability is member-led."""
    return {"kept": list(pool or []), "skipped_ids": [], "skipped_count": 0}


# ---------------------------------------------------------------------------
# 2. PROFESSION AFFINITY (job-first ranking)
# ---------------------------------------------------------------------------
# group → keywords (job + company + education_detail text lo match)
JOB_GROUPS: Dict[str, List[str]] = {
    "doctor": ["doctor", "mbbs", "md ", " ms ", "surgeon", "physician", "ayurveda", "homeopathy",
               "dentist", "pharma", "nurse", "hospital", "apollo", "kims", "yashoda", "medical"],
    "software": ["software", "developer", "engineer - software", " it ", "programmer", "data scientist",
                 "data analyst", "tcs", "infosys", "wipro", "google", "amazon", "microsoft", "startup"],
    "govt": ["government", "govt", "ias", "ips", "upsc", "group-", "group ", "teacher-govt", "rtc",
             "railway", "bank po", "sbi ", "police constable", "army", "navy", "defence"],
    "teacher": ["teacher", "lecturer", "professor", "tutor", "school", "college faculty", "principal"],
    "engineer": ["engineer", "civil", "mechanical", "electrical", "site engineer", "contractor"],
    "police": ["police", "constable", "sub-inspector", "si ", "circle inspector"],
    "business": ["business", "shop", "trader", "dealer", "distributor", "own business", "entrepreneur",
                 "boutique", "hotel owner", "real estate"],
    "accounts": ["accountant", "accounts", "ca ", "auditor", "bank clerk", "finance"],
    "farmer": ["farmer", "agriculture", "rythu", "vyavasayam"],
    "private": ["private", "company", "executive", "manager", "sales", "marketing", "hr ", "clerk",
                "technician", "driver", "operator"],
}
GROUP_TE = {"doctor": "🩺 Doctor/Medical", "software": "💻 Software/IT", "govt": "🏛️ Govt job",
            "teacher": "📚 Teacher", "engineer": "🏗️ Engineer", "police": "🚔 Police/Defence",
            "business": "🏪 Business", "accounts": "🧾 Accounts/Bank", "farmer": "🌾 Farmer",
            "private": "🏢 Private job", "other": "💼 Other"}


def job_group(profile: Dict) -> str:
    """Profile → 1 group (first keyword hit; order = priority)."""
    hay = " ".join(str((profile or {}).get(k, "")) for k in ("job", "company", "education_detail", "education")).lower()
    hay = f" {hay} "
    for grp, kws in JOB_GROUPS.items():
        for kw in kws:
            if kw.strip() and kw.strip() in hay:
                return grp
    return "other"


def profession_affinity(a: Dict, b: Dict) -> Dict:
    """Describe an exact same-job entry only; job categories do not affect ranking."""
    job_a = str((a or {}).get("job") or "").strip()
    job_b = str((b or {}).get("job") or "").strip()
    same = bool(job_a and job_b and job_a.casefold() == job_b.casefold())
    return {"a_group": job_group(a), "b_group": job_group(b), "same_group": same,
            "both_known": bool(job_a and job_b), "boost": 0,
            "reason_telugu": f"రెండు profiles‌లోనూ వృత్తిగా {job_a} నమోదు చేశారు." if same else ""}


def rerank_profession(me: Dict, rows: List[Dict]) -> List[Dict]:
    """Legacy no-op: profession or education categories never alter candidate order."""
    return list(rows or [])

# ---------------------------------------------------------------------------
# 3. NRI
# ---------------------------------------------------------------------------
ABROAD_WORDS = ["usa", "america", "united states", "uk", "london", "canada", "toronto",
                "australia", "sydney", "melbourne", "dubai", "uae", "sharjah", "qatar", "doha",
                "kuwait", "saudi", "muscat", "oman", "singapore", "malaysia", "germany",
                "france", "netherlands", "ireland", "new zealand", "japan", "abroad", "nri",
                "gulf", "bahrain"]


def detect_nri(country: str = "", work_location: str = "", current_city: str = "",
               state: str = "") -> Dict:
    """Use an explicit country or member-entered location; leave unknown country blank."""
    c = str(country or "").strip()
    hay = f" {work_location or ''} {current_city or ''} ".casefold()
    if c and c.casefold() not in ("india", "bharat", "bharath"):
        return {"is_nri": True, "country": c, "via": "country"}
    if c:
        return {"is_nri": False, "country": c, "via": "country"}
    hit = next((w for w in ABROAD_WORDS if w in hay), "")
    if hit:
        return {"is_nri": True, "country": "", "via": f"member_location:{hit}"}
    return {"is_nri": False, "country": "", "via": "unknown"}


def profile_is_nri(profile: Dict) -> bool:
    """One residency classifier for stored flags and existing location evidence."""
    u = profile or {}
    return is_explicit_true(u.get("is_nri")) or bool(detect_nri(
        str(u.get("country") or ""), str(u.get("work_location") or ""),
        str(u.get("current_city") or ""), str(u.get("state") or ""),
    ).get("is_nri"))


# ---------------------------------------------------------------------------
# 4. RELIGION → CASTES (alphabetical)
# ---------------------------------------------------------------------------
# Every Hindu community the registration form offers must appear here too —
# backend/test_catalog_ordering.py keeps the two lists identical.
HINDU_CASTES = [
    "Adi Andhra", "Agnikula Kshatriya", "Are Katika", "Arya Vysya", "Balija", "Bengali", "Bestha",
    "Bhatraju", "Bondili", "Boya", "Brahmin", "Dasari", "Devanga", "Gandla", "Gavara", "Gond",
    "Goud", "Gujarati", "Intercaste", "Jalari", "Jangam", "Jogi", "Kalinga", "Kamma", "Kapu",
    "Koppula Velama", "Koya", "Kshatriya", "Kummara", "Kuruba", "Lambada", "Lingayat", "Madiga",
    "Mala", "Mangali", "Marathi", "Marwari", "Medari", "Meru", "Mudiraj", "Munnuru Kapu", "Nadar",
    "Nair", "Nayee Brahmin", "Odia", "Other / self-described", "Padmashali", "Perika", "Punjabi",
    "Rajaka", "Raju", "Reddy", "SC Others", "Srisayana", "ST Others", "Telaga", "Togata", "Uppara",
    "Vadabalija", "Vaddera", "Valmiki", "Velama", "Viswabrahmin", "Viswakarma", "Vokkaliga",
    "Vysya", "Yadav", "Yadava",
]
# Telugu Muslim communities, sourced 2026-12-16 from the Telangana/AP BC-E schedule
# (indiacode.nic.in, Act 26 of 2007) and from what Telugu Muslim families list on
# Telugu matrimony profiles (telugumatrimony.com/muslim-matrimony,
# telugushaadi.com). The previous list was a generic Indian-Muslim taxonomy
# (Ansari, Bohra, Khoja, Memons, Mapila, Labab) that Telugu families do not use;
# those labels stay accepted for older profiles via MUSLIM_LEGACY_GROUPS.
# Deliberately NOT offered: Mehtar and "Jamat" (see community_catalog.json →
# held_back for the reason and the source).
MUSLIM_GROUPS = ["Caste No Bar", "Chaush", "Dudekula", "Labbai", "Mughal",
                 "Other Muslim", "Other / self-described", "Pathan", "Qureshi",
                 "Sheikh", "Siddi", "Syed"]

# Telugu Christian community is asked as caste background (the equivalent of
# Reddy/Kamma for Hindu families); the denomination is the second question and
# lives in CHRISTIAN_DENOMINATIONS. Sourced from Telugu Christian matrimony
# sites that use exactly these labels (gtcmatrimony.com, matchfinder.in,
# kiranmaimarriagelinks.com) and from en.wikipedia.org/wiki/Telugu_Christians.
# Kamma is not offered: Converted Christian, Mala, Madiga and Reddy are each
# attested as a label Telugu Christian families state, Kamma is not (the Kamma
# profiles on the matrimony sites are on the general, Hindu side). See the same
# note in frontend/src/lib/telugu-data.ts for the source per label.
CHRISTIAN_GROUPS = ["Caste No Bar", "Converted Christian", "Madiga",
                    "Mala", "Other Christian", "Other / self-described", "Reddy"]

# Christian denominations Telugu families name as their own (Holyweds filters,
# TeluguMatrimony church values, Wikipedia Telugu Christians). Kerala churches
# (Marthoma, Orthodox) were removed; they stay accepted for older profiles.
CHRISTIAN_DENOMINATIONS = ["Baptist", "Born Again", "Brethren", "Church of God", "CSI",
                           "Lutheran (AELC)", "Methodist", "Other denomination", "Pentecostal",
                           "Roman Catholic", "Salvation Army", "Seventh-day Adventist"]

# Labels older profiles may already hold. Accepted on save, never offered.
# These are the labels this site itself offered before the Telugu recut, so a
# profile that holds one is a real member's real answer, not a typo. The
# Christian list carries the whole pre-split denomination set: those labels were
# the community answer until the split, so a profile created before it holds
# caste="CSI" or "Roman Catholic" and must still be able to save.
MUSLIM_LEGACY_GROUPS = ["Ansari", "Bohra", "Khoja", "Labab", "Mapila", "Memons",
                        # Retired from the offered list on 25 December 2026 as a second
                        # spelling of a label that is still offered (Moghal/Mughal,
                        # Shaik/Sheikh, Sayyad/Syed, Labbi/Labbai) or as a second name for
                        # one (Noorbasha/Dudekula). The mapping and the sources live in
                        # community_catalog.RETIRED_SPELLINGS. Kept here so a profile that
                        # holds one can still save; the guard fails if the two drift.
                        "Moghal", "Shaik", "Sayyad", "Labbi", "Noorbasha"]
CHRISTIAN_LEGACY_GROUPS = ["Baptist", "CSI", "Lutheran", "Marthoma", "Methodist",
                           "Orthodox", "Pentecostal", "Roman Catholic",
                           "Seventh-day Adventist",
                           # Withdrawn from the offered list on 24 December 2026 for want
                           # of a source. A profile that holds it keeps it: the answer is
                           # the member's, and the creation routes re-validate, so a
                           # retired label that is not here is a 400 for that member.
                           "Kamma"]
LEGACY_GROUPS: Dict[str, List[str]] = {"Muslim": MUSLIM_LEGACY_GROUPS,
                                       "Christian": CHRISTIAN_LEGACY_GROUPS}
SIKH_GROUPS = ["Jat", "Khatri", "Ramgarhia", "Other Sikh", "Other / self-described"]
JAIN_GROUPS = ["Digambara", "Shwetambara", "Other Jain", "Other / self-described"]
OTHER_GROUPS = ["Inter-caste", "No caste", "Other", "Other / self-described"]

def _alpha_unique(values: List[str]) -> List[str]:
    return sorted(set(values), key=lambda value: (value.casefold(), value))


RELIGION_CASTES: Dict[str, List[str]] = {
    "Hindu": _alpha_unique(HINDU_CASTES),
    "Muslim": _alpha_unique(MUSLIM_GROUPS),
    "Christian": _alpha_unique(CHRISTIAN_GROUPS),
    "Sikh": _alpha_unique(SIKH_GROUPS),
    "Jain": _alpha_unique(JAIN_GROUPS),
    "Buddhist": _alpha_unique(OTHER_GROUPS),
    "Other": _alpha_unique(OTHER_GROUPS),
}
# New registrations and offered website choices only. Legacy stored records are
# not migrated, relabeled or removed by this supported-service scope.
RELIGIONS = ["Hindu", "Muslim", "Christian"]


def legacy_communities(religion: str) -> List[str]:
    """Community labels still accepted from older profiles but no longer offered."""
    return list(LEGACY_GROUPS.get(str(religion or "").strip().capitalize(), []))


def castes_for(religion: str) -> Dict:
    """Supported religion → alpha-sorted caste/community list."""
    r = str(religion or "Hindu").strip().capitalize()
    r = {"Hindhu": "Hindu", "Islam": "Muslim", "Muslims": "Muslim",
         "Christians": "Christian"}.get(r, r)
    if r not in RELIGIONS:
        return {"religion": r, "castes": [], "supported": False,
                "note_telugu": "ఈ మతానికి కొత్త నమోదు ప్రస్తుతం అందుబాటులో లేదు."}
    return {"religion": r, "castes": list(RELIGION_CASTES[r]),
            "note_telugu": f"✅ {r} — {len(RELIGION_CASTES[r])} groups (A–Z order)"}

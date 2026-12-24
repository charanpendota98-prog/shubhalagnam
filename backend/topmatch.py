"""Factual profile comparison and preference-aware candidate ordering.

No compatibility percentage, match grade, mutual-likelihood score, or inferred
"trust" bonus is calculated here. Results describe overlapping member-entered
details and, when a member supplied explicit preferences, whether the available
candidate data meets those preferences. Missing data is left unknown.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple

import match_fit as MATCH_FIT
import profile_grants as PROFILE_GRANTS
from interest import sanitize_public_payload
from quality import _height_cm, diet_preference_match, income_range_comparison, ranking_completeness_percent


# Values shown as profile facts only. Similarity is not a compatibility claim.
PROFILE_FIELDS: Tuple[Tuple[str, str, str], ...] = (
    ("caste", "Community", "సమాజం"),
    ("sub_caste", "Sub-community", "ఉప-సమాజం"),
    ("district", "District", "జిల్లా"),
    ("state", "State", "రాష్ట్రం"),
    ("education", "Education", "విద్య"),
    ("job", "Profession", "వృత్తి"),
    ("marital_status", "Marital status", "వైవాహిక స్థితి"),
    ("religion", "Religion", "మతం"),
    ("mother_tongue", "Mother tongue", "మాతృభాష"),
    ("family_type", "Family type", "కుటుంబ విధానం"),
    ("star", "Birth star (optional)", "నక్షత్రం (ఐచ్ఛికం)"),
)

_MISSING = {"", "—", "-", "none", "null", "unknown", "not specified", "n/a", "na"}

# The keys a member can keep to named viewers. The public serializer (interest.safe_user
# through profile_grants.view_public_profile) strips exactly this birth bundle, and the
# prose built here quotes member records, so it has to obey the same decision. Listed in
# one place so the gate and the withheld row cannot disagree about what was hidden.
def _gated_keys() -> Tuple[str, ...]:
    """The keys the public serializer strips, read from the module that strips them.

    This used to be a second literal list here. Two lists drift silently: a birth key
    added to profile_grants would be stripped by the serializer and never named by the
    prose, so the row would vanish instead of saying the field is not shown - the defect
    this whole file exists to prevent, in a new place. Read at call time so the two
    cannot disagree even if one is extended while the process is running.
    """
    return tuple(PROFILE_GRANTS.BIRTH_DETAIL_KEYS)

# The engine's preference keys that compare one of the gated fields. A preference row
# built from a value this viewer may not see is the same disclosure in another shape.
_GATED_PREFERENCE_KEYS: Dict[str, str] = {"stars": "star", "rasis": "rasi",
                                          "gothram_exclude": "gothram", "dosham": "dosham"}

# The site already names this choice "Only people I choose" on the privacy screen, and
# the wording here reuses it: a withheld value is the member's decision, not a blank.
# One sentence for two different facts: the member keeps this field to chosen viewers, and
# the member never filled it in. They must read the same, because a sentence that only
# appears when a value exists on file is itself the disclosure - it tells the reader that
# this member has a horoscope and has chosen to hide it, which is exactly what the member
# asked not to share. So the row says the field is not listed, which is true in both.
NOT_LISTED_STATUS = "not_listed"
NOT_LISTED_NOTE_EN = "{label} is not listed in this profile."
NOT_LISTED_NOTE_TE = "ఈ ప్రొఫైల్‌లో {label} వివరాలు ఇవ్వలేదు."


def _gate_for_viewer(record: Dict[str, Any], viewer: Dict[str, Any]) -> Tuple[Dict[str, Any], Tuple[str, ...]]:
    """The candidate record as this viewer may be shown it, plus the keys withheld.

    The profile object every route sends beside the prose is built through
    ``interest.safe_user``, which strips a per-viewer member's birth bundle. The prose
    here was built from the stored record, so the same member was quoted back to every
    signed-in viewer in a sentence while the field that holds the value was empty. Gating
    at this one function is what stops a caller inheriting that: there is no second place
    that has to remember, and the eighth caller is covered the day it is written.

    The viewer comes from the request scope main.py binds (the authenticated member),
    falling back to the record passed as ``user`` so a background job or a test that
    calls this directly still gates for the member it names. A record with no member id
    has no stored setting to consult and is returned untouched; an exception while the
    gate runs strips the gated keys rather than handing the record to prose, because a
    record that reaches prose is a disclosure.
    """
    if not isinstance(record, dict) or not record:
        return record, ()
    owner = str(record.get("tsap_id") or "").strip().upper()
    if not owner:
        return record, ()
    viewer_id = PROFILE_GRANTS.current_viewer() or (
        str(viewer.get("tsap_id") or "").strip().upper() if isinstance(viewer, dict) else "")
    if viewer_id and viewer_id == owner:
        return record, ()
    try:
        gated = PROFILE_GRANTS.view_public_profile(owner, viewer_id, record, surface="topmatch_prose")
    except Exception:
        gated = None
    if not isinstance(gated, dict):
        gated = {key: value for key, value in record.items() if key not in _gated_keys()}
    withheld = tuple(key for key in _gated_keys()
                     if _text(record.get(key)) and not _text(gated.get(key)))
    return gated, withheld


def _text(value: Any) -> str:
    if value is None or isinstance(value, (dict, list, tuple, set)):
        return ""
    raw = str(value).strip()
    return "" if raw.casefold() in _MISSING else raw


def _key(value: Any) -> str:
    return " ".join(_text(value).casefold().split())


def _age(value: Any) -> Optional[int]:
    try:
        n = int(float(str(value).strip()))
        return n if 18 <= n <= 100 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _preference_comparisons(user: Dict[str, Any], candidate: Dict[str, Any]) -> List[Dict[str, str]]:
    """Evaluate only explicit, non-empty saved preferences against supplied data."""
    raw = user.get("exp_filters")
    prefs = raw if isinstance(raw, dict) else {}
    rows: List[Dict[str, str]] = []

    lo_raw = prefs.get("ageMin", prefs.get("age_min", user.get("exp_age_min")))
    hi_raw = prefs.get("ageMax", prefs.get("age_max", user.get("exp_age_max")))
    try:
        parsed_lo = int(lo_raw) if _text(lo_raw) else None
        parsed_hi = int(hi_raw) if _text(hi_raw) else None
        lo = parsed_lo if parsed_lo is not None and 18 <= parsed_lo <= 70 else None
        hi = parsed_hi if parsed_hi is not None and 18 <= parsed_hi <= 70 else None
    except (TypeError, ValueError, OverflowError):
        lo = hi = None
    age = _age(candidate.get("age"))
    if age is not None and (lo is not None or hi is not None):
        met = (lo is None or age >= lo) and (hi is None or age <= hi)
        bound = f"{lo if lo is not None else 'any'}–{hi if hi is not None else 'any'}"
        rows.append({
            "key": "age", "label": "Age range", "status": "met" if met else "not_met",
            "note": f"Candidate age {age} is {'within' if met else 'outside'} the saved range ({bound}).",
            "note_te": f"అభ్యర్థి వయస్సు {age} సేవ్ చేసిన పరిధి ({bound}) {'లోపల' if met else 'వెలుపల'} ఉంది.",
        })

    requested_caste = _text(prefs.get("caste", user.get("exp_caste")))
    norm_caste = _key(requested_caste)
    candidate_caste = _key(candidate.get("caste"))
    own_caste = _key(user.get("caste"))
    if norm_caste in {"same", "same caste", "same community"}:
        if candidate_caste and own_caste:
            met = candidate_caste == own_caste
            rows.append({
                "key": "caste", "label": "Community preference", "status": "met" if met else "not_met",
                "note": "Candidate community matches the saved same-community preference." if met
                        else "Candidate community differs from the saved same-community preference.",
                "note_te": "అభ్యర్థి కులం సేవ్ చేసిన అదే-కులం ప్రాధాన్యతకు సరిపోతుంది." if met
                        else "అభ్యర్థి కులం సేవ్ చేసిన అదే-కులం ప్రాధాన్యత నుండి భిన్నంగా ఉంది.",
            })
    elif norm_caste and norm_caste not in {"any", "no bar", "no preference"} and candidate_caste:
        met = candidate_caste == norm_caste
        rows.append({
            "key": "caste", "label": "Community preference", "status": "met" if met else "not_met",
            "note": "Candidate community matches the saved preference." if met
                    else "Candidate community differs from the saved preference.",
        })

    requested_job = _key(prefs.get("job", user.get("exp_job")))
    candidate_job = _key(candidate.get("job"))
    if requested_job and candidate_job:
        met = requested_job in candidate_job
        rows.append({
            "key": "job", "label": "Profession preference", "status": "met" if met else "not_met",
            "note": "Candidate profession matches the saved preference." if met
                    else "Candidate profession differs from the saved preference.",
        })

    requested_location = _key(prefs.get("location", user.get("exp_location")))
    candidate_locations = [_key(candidate.get(k)) for k in ("district", "state", "work_location", "current_city")]
    candidate_locations = [value for value in candidate_locations if value]
    if requested_location and candidate_locations:
        met = any(requested_location in value or value in requested_location for value in candidate_locations)
        rows.append({
            "key": "location", "label": "Location preference", "status": "met" if met else "not_met",
            "note": "Candidate's listed location matches the saved preference." if met
                    else "Candidate's listed location differs from the saved preference.",
        })

    requested_diet = _key(prefs.get("diet"))
    candidate_diet_raw = _text(candidate.get("diet"))
    if requested_diet and requested_diet not in {"any"} and candidate_diet_raw:
        verdict = diet_preference_match(prefs.get("diet"), candidate_diet_raw)
        met = verdict == "met"
        rows.append({
            "key": "diet", "label": "Diet preference",
            "status": "unknown" if verdict == "unknown" else ("met" if met else "not_met"),
            "note": ("Candidate's listed diet matches the saved preference." if met
                     else "Candidate's listed diet differs from the saved preference.")
                    if verdict != "unknown"
                    else f"Candidate lists {candidate_diet_raw}; it cannot be compared definitely with the saved preference.",
            "note_te": ("అభ్యర్థి ఆహారపు అలవాటు సేవ్ చేసిన ప్రాధాన్యతకు సరిపోతుంది." if met
                        else "అభ్యర్థి ఆహారపు అలవాటు సేవ్ చేసిన ప్రాధాన్యత నుండి భిన్నంగా ఉంది.")
                    if verdict != "unknown"
                    else f"అభ్యర్థి ఆహారపు అలవాటు {candidate_diet_raw}; దానిని సేవ్ చేసిన ప్రాధాన్యతతో ఖచ్చితంగా పోల్చలేము.",
        })

    # Height range: informational comparison against the candidate's own listed
    # height; an unset candidate height stays unknown and earns no row.
    height_lo_raw = _text(prefs.get("heightMin"))
    height_hi_raw = _text(prefs.get("heightMax"))
    candidate_height_cm = _height_cm(candidate.get("height"))
    if (height_lo_raw or height_hi_raw) and candidate_height_cm:
        lo_cm = _height_cm(height_lo_raw) if height_lo_raw else 0
        hi_cm = _height_cm(height_hi_raw) if height_hi_raw else 0
        met = (not lo_cm or candidate_height_cm >= lo_cm) and (not hi_cm or candidate_height_cm <= hi_cm)
        listed = _text(candidate.get("height"))
        bound = f"{height_lo_raw or 'any'}–{height_hi_raw or 'any'}"
        rows.append({
            "key": "height", "label": "Height preference", "status": "met" if met else "not_met",
            "note": f"Candidate lists height {listed}; it is {'within' if met else 'outside'} the saved range ({bound}).",
            "note_te": f"అభ్యర్థి ఎత్తు {listed}; సేవ్ చేసిన పరిధి ({bound}) {'లోపల' if met else 'వెలుపల'} ఉంది.",
        })

    # Minimum income: intervals compared conservatively — definitely meets only
    # when the entire listed range meets the minimum, definitely below only when
    # the entire range is below it; a crossing range cannot be determined from
    # the listed range. Unknown/Any/not-disclosed earns no row.
    salary_pref = _text(prefs.get("minSalary"))
    candidate_salary = _text(candidate.get("salary"))
    verdict = income_range_comparison(candidate_salary, salary_pref)
    if verdict == "met":
        rows.append({
            "key": "min_salary", "label": "Income preference", "status": "met",
            "note": f"Candidate lists {candidate_salary}; the listed range meets the selected minimum income ({salary_pref}).",
            "note_te": f"అభ్యర్థి ఆదాయ వివరం {candidate_salary}; జాబితా పరిధి ఎంచుకున్న కనిష్ఠ ఆదాయానికి ({salary_pref}) సరిపోతుంది.",
        })
    elif verdict == "below":
        rows.append({
            "key": "min_salary", "label": "Income preference", "status": "not_met",
            "note": f"Candidate lists {candidate_salary}; the entire listed range is below the selected minimum income ({salary_pref}).",
            "note_te": f"అభ్యర్థి ఆదాయ వివరం {candidate_salary}; జాబితా పరిధి మొత్తం ఎంచుకున్న కనిష్ఠ ఆదాయం ({salary_pref}) కంటే తక్కువ.",
        })
    elif verdict == "unclear":
        rows.append({
            "key": "min_salary", "label": "Income preference", "status": "unknown",
            "note": f"Candidate lists {candidate_salary}; the listed range crosses the selected minimum income ({salary_pref}), so it cannot be determined from the listed range.",
            "note_te": f"అభ్యర్థి ఆదాయ వివరం {candidate_salary}; జాబితా పరిధి ఎంచుకున్న కనిష్ఠ ఆదాయం ({salary_pref}) వద్ద దాటుతుంది, కాబట్టి జాబితా పరిధి నుండి నిర్ణయించలేము.",
        })

    # States compare only when the member explicitly selected them; a stored
    # default is not a member choice and earns no row.
    requested_states = prefs.get("states")
    if isinstance(requested_states, (list, tuple)):
        state_terms = [_key(s) for s in requested_states if _key(s)]
        candidate_state = _key(candidate.get("state"))
        if state_terms and candidate_state:
            met = candidate_state in state_terms
            rows.append({
                "key": "states", "label": "State preference", "status": "met" if met else "not_met",
                "note": "Candidate's listed state matches the saved preference." if met
                        else "Candidate's listed state differs from the saved preference.",
                "note_te": "అభ్యర్థి రాష్ట్రం సేవ్ చేసిన ప్రాధాన్యతకు సరిపోతుంది." if met
                        else "అభ్యర్థి రాష్ట్రం సేవ్ చేసిన ప్రాధాన్యత నుండి భిన్నంగా ఉంది.",
            })
    return rows


# What each engine choice is called on the card, and what it compared. Kept
# beside the engine's keys so a new key shows up as a named row rather than a
# raw identifier. Telugu is a draft: NEEDS_TELUGU_REVIEW.
# The card's own key names, kept because components already read them
# (ProfileCompareStudio keys on "caste"). The engine's key travels beside it.
_ENGINE_CARD_KEYS = {
    "castes": "caste", "districts": "location", "educations": "education",
    "jobs": "job", "sub_castes": "sub_caste", "mother_tongues": "mother_tongue",
    "family_types": "family_type", "marital_statuses": "marital_status",
}

_ENGINE_LABELS: Dict[str, Tuple[str, str]] = {
    "sub_castes": ("Sub-community", "ఉప-సమాజం"),
    "educations": ("Education", "విద్య"),
    "jobs": ("Profession", "వృత్తి"),
    "districts": ("District", "జిల్లా"),
    "states": ("State", "రాష్ట్రం"),
    "diet": ("Diet", "ఆహారపు అలవాటు"),
    "mother_tongues": ("Mother tongue", "మాతృభాష"),
    "family_types": ("Family type", "కుటుంబ విధానం"),
    "height": ("Height", "ఎత్తు"),
    "min_salary": ("Income", "ఆదాయం"),
    "stars": ("Birth star", "నక్షత్రం"),
    "rasis": ("Moon sign", "రాశి"),
    "gothram_exclude": ("Gothram", "గోత్రం"),
    "dosham": ("Dosham", "దోషం"),
    "sects": ("Sect", "శాఖ"),
}


def _engine_preference_rows(user: Dict[str, Any], match: Dict[str, Any]) -> List[Dict[str, str]]:
    """One row per counted choice, saying what was compared with what.

    The engine decides met / differs / unknown; this only puts it in words, so a
    member can see which of their choices moved a profile instead of guessing.
    """
    prefs = user.get("partner_preferences")
    if not isinstance(prefs, dict):
        return []
    confirmed = prefs.get("confirmed") if isinstance(prefs.get("confirmed"), list) else ()
    rows: List[Dict[str, str]] = []
    for check in MATCH_FIT.choice_rows(prefs, match, viewer_religion=user.get("religion"),
                                       viewer=user, confirmed=confirmed):
        key = check["key"]
        label, label_te = _ENGINE_LABELS.get(key, (key, key))
        chose = ", ".join(str(v) for v in check.get("chose") or [] if str(v).strip())
        listed = str(check.get("listed") or "")
        status = {"met": "met", "differs": "not_met"}.get(check["status"], "unknown")
        if status == "unknown":
            note = f"Candidate has not listed {label.lower()}; it cannot be compared with your choice ({chose})."
            note_te = f"అభ్యర్థి {label_te} వివరం ఇవ్వలేదు; మీ ఎంపిక ({chose}) తో పోల్చలేము."
        elif status == "met":
            note = f"Candidate lists {listed}, which is one of your {label.lower()} choices ({chose})."
            note_te = f"అభ్యర్థి {label_te} వివరం {listed}; ఇది మీ ఎంపికల్లో ({chose}) ఒకటి."
        else:
            note = f"Candidate lists {listed}; your {label.lower()} choices are {chose}."
            note_te = f"అభ్యర్థి {label_te} వివరం {listed}; మీ ఎంపికలు {chose}."
        rows.append({"key": _ENGINE_CARD_KEYS.get(key, key), "engine_key": key, "label": label,
                     "status": status, "note": note, "note_te": note_te,
                     "counted": bool(check.get("counted"))})
    return rows


def score_match_v2(user: Dict[str, Any], match: Dict[str, Any], include_mutual: bool = False) -> Dict[str, Any]:
    """Legacy name retained for callers; returns facts and never returns a score.

    ``include_mutual`` is intentionally ignored: profile fields cannot establish
    whether another member likes or would accept someone.
    """
    user = user if isinstance(user, dict) else {}
    # The record the prose is built from is the record this viewer may be shown, not
    # the stored one: a sentence is a disclosure in its own right.
    match, withheld = _gate_for_viewer(match if isinstance(match, dict) else {}, user)
    observations: List[str] = []
    observations_te: List[str] = []
    differences: List[str] = []
    differences_te: List[str] = []
    breakdown: List[Dict[str, str]] = []

    for key, label, te_label in PROFILE_FIELDS:
        a, b = _text(user.get(key)), _text(match.get(key))
        if not a or not b:
            continue
        same = _key(a) == _key(b)
        if same:
            note = f"Both profiles list {a} for {label.lower()}."
            note_te = f"రెండు ప్రొఫైళ్లు {te_label} విషయంలో {a} అని పేర్కొన్నాయి."
            observations.append(note)
            observations_te.append(note_te)
        else:
            note = f"Profiles list different {label.lower()} values: {a} and {b}."
            note_te = f"ప్రొఫైళ్లు వేర్వేరు {te_label} విలువలు పేర్కొన్నాయి: {a} మరియు {b}."
            differences.append(note)
            differences_te.append(note_te)
        breakdown.append({
            "key": key, "label": label, "telugu": te_label,
            "status": "same" if same else "different", "note": note, "note_te": note_te,
        })

    # A gated field gets a row, and so does a field this member never filled in, and the
    # two rows are identical: same status, same sentence, same languages. Dropping the
    # row for a withheld field would have been a signal too (a missing row where every
    # other field has one), and naming the member's choice in the sentence would have been
    # a louder one, so both states say the field is not listed and nothing else.
    gated_keys = _gated_keys()
    for key, label, te_label in PROFILE_FIELDS:
        if key not in gated_keys:
            continue
        if _text(match.get(key)) and key not in withheld:
            continue   # visible with a value: the comparison row above already carries it
        note = NOT_LISTED_NOTE_EN.format(label=label)
        note_te = NOT_LISTED_NOTE_TE.format(label=te_label)
        breakdown.append({
            "key": key, "label": label, "telugu": te_label,
            "status": NOT_LISTED_STATUS, "note": note, "note_te": note_te,
        })

    age_a, age_b = _age(user.get("age")), _age(match.get("age"))
    if age_a is not None and age_b is not None:
        gap = abs(age_a - age_b)
        note = f"Member-entered ages are {age_a} and {age_b}; the difference is {gap} year(s). Verify dates independently."
        note_te = f"సభ్యులు నమోదు చేసిన వయస్సులు {age_a} మరియు {age_b}; తేడా {gap} సంవత్సరం(లు). తేదీలను స్వతంత్రంగా వెరిఫై చేయండి."
        observations.append(note)
        observations_te.append(note_te)
        breakdown.append({"key": "age", "label": "Age", "telugu": "వయస్సు", "status": "listed", "note": note, "note_te": note_te})

    # With the engine on, the counted choices come from the engine itself, so the
    # card and the ordering can never disagree about what the member asked for.
    if MATCH_FIT.engine_enabled():
        preferences = _engine_preference_rows(user, match)
    else:
        preferences = _preference_comparisons(user, match)
    # A preference row that compares a gated value is the same disclosure in another
    # shape, and "not listed" would tell this viewer the member never filled it in.
    if withheld:
        hidden_pref_keys = {_GATED_PREFERENCE_KEYS[key] for key in withheld if key in _GATED_PREFERENCE_KEYS}
        for row in preferences:
            engine_key = str(row.get("engine_key") or "")
            if _GATED_PREFERENCE_KEYS.get(engine_key) not in hidden_pref_keys:
                continue
            label, label_te = _ENGINE_LABELS.get(engine_key, (str(row.get("label") or ""), ""))
            row["status"] = NOT_LISTED_STATUS
            row["note"] = NOT_LISTED_NOTE_EN.format(label=label)
            row["note_te"] = NOT_LISTED_NOTE_TE.format(label=label_te or label)
            row["counted"] = False
    preference_notes = [row["note"] for row in preferences]
    return sanitize_public_payload({
        "notice": "Member-entered profile details and explicit preference comparisons only; not a compatibility or identity verdict.",
        "notice_telugu": "సభ్యులు నమోదు చేసిన వివరాలు, మీరు స్పష్టంగా సేవ్ చేసిన preferences పోలిక మాత్రమే; compatibility లేదా identity verdict కాదు.",
        "breakdown": breakdown,
        "observations": observations,
        "observations_te": observations_te,
        "differences": differences,
        "differences_te": differences_te,
        "preferences": preferences,
        "preference_notes": preference_notes,
        "mutual": {},
    })


def audience_profiles(user: Dict[str, Any], profiles: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The profiles this member may be shown at all, in the order given.

    Opposite gender, approved, active, not banned, not the member. This is the
    one place the audience rule lives, so a second ranker (the compatibility
    score) cannot drift from this one about who is even allowed on the page.
    Blocks and the request's own search filters are the route's business and run
    before this.
    """
    user = user if isinstance(user, dict) else {}
    gender = _key(user.get("gender"))
    if gender in {"groom", "male", "man"}:
        opposite = {"bride", "female", "woman"}
    elif gender in {"bride", "female", "woman"}:
        opposite = {"groom", "male", "man"}
    else:
        return []
    out: List[Dict[str, Any]] = []
    for profile in profiles or []:
        if not isinstance(profile, dict) or _key(profile.get("gender")) not in opposite:
            continue
        if profile.get("is_approved") is False or profile.get("is_banned"):
            continue
        if profile.get("is_active") is False or profile.get("deleted_at") or profile.get("married_fixed"):
            continue
        if profile.get("tsap_id") and profile.get("tsap_id") == user.get("tsap_id"):
            continue
        out.append(profile)
    return out


def find_top_matches_v2(
    user: Dict[str, Any], profiles: Iterable[Dict[str, Any]], limit: int = 10,
    min_score: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Return opposite-gender approved profiles, newest first, with factual comparisons.

    ``min_score`` is accepted for backwards compatibility and ignored because no
    compatibility score or preference-count rank is produced.
    """
    user = user if isinstance(user, dict) else {}
    try:
        max_rows = max(0, min(100, int(limit)))
    except (TypeError, ValueError, OverflowError):
        max_rows = 10

    # Ordering depends only on (created_at, tsap_id), never on the comparison, so rank first
    # and build the (expensive) factual comparison for the returned rows only.
    ranked: List[Tuple[str, str, Dict[str, Any]]] = []
    for profile in audience_profiles(user, profiles):
        ranked.append((_text(profile.get("created_at")), _text(profile.get("tsap_id")), profile))
    if MATCH_FIT.engine_enabled():
        # Matching v2: one decider. Religion first (the member's own faith unless
        # they asked for everyone), then the member's own confirmed choices, then
        # recency and id. The audience filters above are unchanged: gender, bans,
        # blocks and approval stay the route's business.
        prefs = user.get("partner_preferences") if isinstance(user.get("partner_preferences"), dict) else {}
        prepared = []
        for _created, _profile_id, profile in ranked:
            row = dict(profile)
            row["completeness"] = ranking_completeness_percent(profile)
            prepared.append(row)
        ordered = MATCH_FIT.order_candidates(
            prefs, prepared, viewer_religion=user.get("religion"), viewer=user,
            confirmed=prefs.get("confirmed") if isinstance(prefs.get("confirmed"), list) else (),
            must_have=prefs.get("must_have") if isinstance(prefs.get("must_have"), list) else (),
            best_fit=True,
        )
        ranked = [(item["candidate"].get("created_at") or "", item["candidate"].get("tsap_id") or "",
                   item["candidate"], item["fit"]) for item in ordered["items"]]
    else:
        # No preference tally or compatibility proxy influences ordering.
        ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
        ranked = [(created, ident, profile, None) for created, ident, profile in ranked]
    rows: List[Dict[str, Any]] = []
    for _created, _profile_id, profile, fit in ranked[:max_rows]:
        comparison = score_match_v2(user, profile)
        rows.append({
            "other_religion": bool(fit and fit.get("other_religion")),
            "profile": profile,
            "observations": comparison["observations"],
            "observations_te": comparison["observations_te"],
            "differences": comparison["differences"],
            "differences_te": comparison["differences_te"],
            "preferences": comparison["preferences"],
        })
    return rows


def categorize_matches_v3(
    user: Dict[str, Any],
    profiles: Iterable[Dict[str, Any]],
    saved_searches: Optional[Iterable[Dict[str, Any]]] = None,
    per_category_limit: int = 12,
) -> Dict[str, Any]:
    """Build 6 transparent, explainable match categories without synthetic scores.

    Distinguishes Hard Filters (opposite gender, active, approved, non-blocked)
    from Soft Preferences (saved `exp_filters`, shared location, shared background).
    Never emits forbidden score/grade/percent keys.
    """
    base_rows = find_top_matches_v2(user, profiles, limit=100)
    cap = max(1, min(30, int(per_category_limit or 12)))

    strong_pref: List[Dict[str, Any]] = []
    location_matches: List[Dict[str, Any]] = []
    similar_background: List[Dict[str, Any]] = []
    saved_search_matches: List[Dict[str, Any]] = []

    user_loc_tokens = {
        _key(user.get(k))
        for k in ("district", "state", "current_city", "work_location")
        if _key(user.get(k))
    }

    my_searches = [s for s in (saved_searches or []) if isinstance(s, dict)]

    for item in base_rows:
        cand = item["profile"]
        prefs = item["preferences"]
        met_prefs = [p for p in prefs if p.get("status") == "met"]
        unmet_prefs = [p for p in prefs if p.get("status") == "not_met"]

        if met_prefs and not unmet_prefs:
            strong_pref.append(item)

        cand_locs = {
            _key(cand.get(k))
            for k in ("district", "state", "current_city", "work_location")
            if _key(cand.get(k))
        }
        if user_loc_tokens and (user_loc_tokens & cand_locs):
            location_matches.append(item)

        if len(item["observations"]) >= 2:
            similar_background.append(item)

        for ss in my_searches:
            f = ss.get("filters") if isinstance(ss.get("filters"), dict) else ss
            ss_caste = _key(f.get("caste"))
            ss_dist = _key(f.get("district"))
            if ss_caste and ss_caste not in ("any", "") and _key(cand.get("caste")) != ss_caste:
                continue
            if ss_dist and ss_dist not in ("any", "") and _key(cand.get("district")) != ss_dist:
                continue
            if ss_caste or ss_dist:
                saved_search_matches.append(item)
                break

    return sanitize_public_payload({
        "notice": "Categorized using explicit preferences and member-entered facts only; no synthetic compatibility scores.",
        "notice_telugu": "మీరు సేవ్ చేసిన preferences మరియు సభ్యులు ఇచ్చిన వాస్తవ వివరాల ఆధారంగా మాత్రమే విభజించబడింది; కృత్రిమ స్కోర్లు లేవు.",
        "filter_model": {
            "hard_filters_en": "Opposite gender, approved & active status, not blocked or hidden.",
            "soft_preferences_en": "Saved age, community, profession, and location preferences shown transparently as met or differs.",
        },
        "categories": {
            "strong_preference": {
                "title_en": "Matches Your Saved Preferences",
                "title_te": "మీరు సేవ్ చేసిన ప్రాధాన్యతలకు సరిపోయేవి",
                "count": len(strong_pref[:cap]),
                "items": strong_pref[:cap],
            },
            "recently_joined": {
                "title_en": "Recently Joined Profiles",
                "title_te": "ఇటీవల చేరిన ప్రొఫైల్స్",
                "count": len(base_rows[:cap]),
                "items": base_rows[:cap],
            },
            "location_matches": {
                "title_en": "Same District / State / City",
                "title_te": "మీ జిల్లా / రాష్ట్రం / నగరంలోని ప్రొఫైల్స్",
                "count": len(location_matches[:cap]),
                "items": location_matches[:cap],
            },
            "similar_preferences": {
                "title_en": "Shared Community & Background Details",
                "title_te": "ఒకే సమాజం / నేపథ్య వివరాలు ఉన్నవి",
                "count": len(similar_background[:cap]),
                "items": similar_background[:cap],
            },
            "saved_search_matches": {
                "title_en": "Matching Your Saved Searches",
                "title_te": "మీ సేవ్ చేసిన వెతుకుడు ఫిల్టర్లకు సరిపోయేవి",
                "count": len(saved_search_matches[:cap]),
                "items": saved_search_matches[:cap],
            },
        },
    })

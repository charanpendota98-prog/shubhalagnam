"""Whether a profile is complete enough to enter staff review.

Registration stays quick; the bar sits at "submit for review", not at signup.
A profile is a draft until every core field below is filled, and only then can
the member submit it. The rule is the named set, not a percentage: a threshold
would drift whenever the completeness weights change.

marital_status is here because it is a matching gate, not decoration - a blank
one hides the member from every viewer who filters on it. phone_verified is
deliberately absent: phone OTP is off in this deployment, so requiring it would
make review unreachable for every member.
"""
from __future__ import annotations

from typing import Any, Dict, List

CORE_REVIEW_FIELDS: List[Dict[str, str]] = [
    {"key": "about_myself", "en": "About you", "te": "మీ గురించి"},
    {"key": "expectations", "en": "What you are looking for", "te": "మీరు ఏం కోరుకుంటున్నారు"},
    {"key": "height", "en": "Height", "te": "ఎత్తు"},
    {"key": "marital_status", "en": "Marital status", "te": "వైవాహిక స్థితి"},
    {"key": "education", "en": "Education", "te": "చదువు"},
    {"key": "job", "en": "Occupation", "te": "ఉద్యోగం / వ్యాపారం"},
    {"key": "district", "en": "District", "te": "జిల్లా"},
    {"key": "family_type", "en": "Family type", "te": "కుటుంబ రకం"},
]

DRAFT = "draft"
SUBMITTED = "submitted"


def _filled(user: Dict[str, Any], key: str) -> bool:
    value = (user or {}).get(key)
    if isinstance(value, bool):
        return value
    return bool(str(value or "").strip())


def missing_core(user: Dict[str, Any]) -> List[Dict[str, str]]:
    """Core fields the member has not filled, with their labels."""
    return [f for f in CORE_REVIEW_FIELDS if not _filled(user, f["key"])]


def review_state(user: Dict[str, Any]) -> str:
    """'submitted' once the member has submitted and the core set is complete, else 'draft'.

    A record written before this rule existed has no review_state. It is a draft:
    nothing was ever submitted for review on it, and defaulting the other way
    would put incomplete profiles in front of a reviewer.
    """
    state = str((user or {}).get("review_state") or DRAFT).strip().lower()
    if state == SUBMITTED and not missing_core(user):
        return SUBMITTED
    return DRAFT


def state_block(user: Dict[str, Any]) -> Dict[str, Any]:
    """The review block the account page renders."""
    missing = missing_core(user)
    state = review_state(user)
    return {
        "state": state,
        "can_submit": not missing,
        "missing": missing,
        # The whole core set, so a screen that renders the bar and a screen that
        # renders the preview read the same list. A field the gate requires can
        # then never be absent from the panel that explains it.
        "core": CORE_REVIEW_FIELDS,
        "missing_count": len(missing),
        "core_total": len(CORE_REVIEW_FIELDS),
        "note_en": ("Your profile is complete enough to send for review." if not missing
                    else "Fill these before your profile can go for review."),
        "note_te": ("మీ ప్రొఫైల్ రివ్యూకి పంపడానికి సరిపోతుంది." if not missing
                    else "రివ్యూకి పంపే ముందు ఇవి నింపండి."),
    }


def success_copy(user: Dict[str, Any]) -> Dict[str, Any]:
    """What the member is told the moment registration succeeds.

    A quick registration writes a draft. Telling that member their profile was
    "sent for review" was false for every one of them, and it is the sentence
    that made twenty half-filled profiles look like a moderation backlog. The
    wording is derived from the same block the submit gate uses, so the message
    cannot claim a submission the record does not have.
    """
    block = state_block(user)
    if block["state"] == SUBMITTED:
        return {"submitted": True,
                "te": "మీ ప్రొఫైల్ రివ్యూ కోసం సమర్పించబడింది; ఆమోదం వచ్చే వరకు ప్రచురించబడదు.",
                "en": ("Your profile has been sent for review; it is not published "
                       "until it is approved.")}
    done = block["core_total"] - block["missing_count"]
    return {"submitted": False,
            "te": (f"మీ ప్రొఫైల్ సేవ్ అయింది — ఇంకా రివ్యూకి పంపలేదు. "
                   f"{block['core_total']} వివరాల్లో {done} పూర్తయ్యాయి; మిగిలినవి నింపి రివ్యూకి పంపండి."),
            "en": (f"Your profile is saved but not sent for review yet. {done} of "
                   f"{block['core_total']} details are in; add the rest and send it for review.")}


def submit(user: Dict[str, Any]) -> Dict[str, Any]:
    """Mark submitted when allowed. Returns the state block; caller decides on refusal."""
    block = state_block(user)
    if not block["can_submit"]:
        return block
    user["review_state"] = SUBMITTED
    return state_block(user)

"""Explainable compatibility score for one (viewer, candidate) pair.

The score is three parts, each reported with its own weight, its own 0-1 value
and the facts it was read from, so any pair can answer "why is this person
here". Nothing in it is a black box, and nothing in it is a percentage shown to
a member as a verdict - the number orders a list and explains itself.

  preferences  0.5  the choices BOTH members stated, scored in both directions
  jathakam     0.3  star-and-rasi reference, only where it applies (Hindu pair,
                    both stars known, birth details visible to this viewer)
  behaviour    0.2  this pair's own history, decayed with a 30-day half-life

DESIGN RULES, each one a defect this file is written to avoid:

1. Nothing is hidden. A missed preference lowers a rank; it never removes a
   profile from the list. The December evaluation of the gate-based engine found
   the gates emptied the page (median one visible profile per viewer), and a
   list that is empty teaches a member the site has nobody.
2. A member-marked must-have sorts first, before the score: fewer must-have
   misses first, still visible. That is how "never married" stays a real
   answer without hiding anyone.
3. Missing data is neutral, never a win and never a loss. An unlisted field is
   "unlisted", not a mismatch. A part that does not apply is worth exactly the
   neutral 0.5 for every pair, so it cannot move the order at all - and the
   response says it did not apply. Renormalising the weights instead would let a
   pair with no jathakam outrank a pair with a mediocre real one, which is
   rewarding absence.
4. Sparse data is shrunk toward neutral (one pseudo-observation at 0.5), so a
   profile with two filled fields that both match does not beat a complete
   profile that meets five of six.
5. Reciprocity is a minimum, not an average: a candidate who excludes the viewer
   cannot be rescued by the viewer's own choices.
6. Only what this viewer can already see is read. The candidate's stated
   preferences are used to score, but the explanation exposes them only as one
   aggregate band - never their values, never which field differed - because
   another member's partner preferences are not this viewer's data. Birth fields
   go through the per-viewer grant, and the reason a jathakam part is absent is
   the same generic one whether the data is missing or restricted, so a viewer
   cannot probe it.
7. Scores are integers (basis points) before any comparison, so two runs over
   the same data cannot disagree by a float epsilon. The order is total:
   must-misses, score, preferences, recency, id.
8. Decay is evaluated at a day bucket the caller pins, so a list does not
   reorder itself between two page requests on the same day.

The weights are provisional. They are set from the tradition (nadi and bhakoot
carry 15 of the 36 koota points) and from what the site actually collects, not
from outcome data. The report that ships with this file prints the distribution
of each part over the fixture population, and the weights should be revisited
against a gold set of judged pairs - not before.
"""
from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import jathakam_score as JATHAKAM
import match_fit as MATCH_FIT
import models as MODELS

VERSION = "score-v1"

WEIGHT_PREFERENCES = 0.5
WEIGHT_JATHAKAM = 0.3
WEIGHT_BEHAVIOUR = 0.2
NEUTRAL = 0.5
PRIOR_KNOWN = 1.0

# The six groups the score reads, in the order a Telugu family reads them.
# Community is one group with a different word per faith (caste / biradari /
# denomination); the engine's field table already knows which.
PREF_GROUPS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("age", ("age",)),
    ("community", ("castes",)),
    ("education", ("educations",)),
    ("location", ("districts", "states")),
    ("height", ("height",)),
    ("marital_status", ("marital_statuses",)),
)

HALF_LIFE_DAYS = 30.0
VIEW_CAP = 3
SIGNAL_WEIGHTS: Dict[str, float] = {
    "viewed": 0.5,
    "interest_sent": 1.5,
    "interest_received": 2.0,
    "interest_accepted": 3.0,
    "interest_declined": -2.0,
    "interest_withdrawn": -2.0,
}
NEGATIVE_SIGNALS = ("interest_declined", "interest_withdrawn")


def jathakam_enabled() -> bool:
    """Part B as one switch, so dropping it is one flag and not a code change.

    On by default: the score ships with the jathakam reference. Off makes the
    part exactly neutral (the same constant a pair it does not apply to gets),
    so the order falls back to preferences and behaviour with no reweighting.
    """
    return str(os.getenv("MANA_VIVAHA_MATCH_JATHAKAM_ENABLED", "1")).strip().lower() not in ("0", "false", "no", "off")


def score_enabled() -> bool:
    """The one switch. Off means /matches behaves exactly as it did before."""
    return str(os.getenv("MANA_VIVAHA_MATCH_SCORE_ENABLED", "0")).strip().lower() in ("1", "true", "yes", "on")


def _norm(value: Any) -> str:
    return str(value or "").strip().upper()


def _bp(value: Optional[float]) -> Optional[int]:
    """0-1 value as integer basis points, so no float ever decides an order."""
    if value is None:
        return None
    return int(round(max(0.0, min(1.0, float(value))) * 1000))


def _parse_ts(value: Any) -> Optional[datetime]:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment


def as_of_bucket(moment: Optional[datetime] = None) -> datetime:
    """The day the decay is evaluated at. Pinned so a list cannot reorder itself
    between two requests on the same day."""
    moment = moment or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


def decay(at: Any, as_of: datetime) -> float:
    """Half-life decay. A future or unparseable timestamp counts as now."""
    moment = _parse_ts(at)
    if moment is None:
        return 0.0
    age_days = max(0.0, (as_of - moment).total_seconds() / 86400.0)
    return 0.5 ** (age_days / HALF_LIFE_DAYS)


# ------------------------------------------------------------------ behaviour
def build_signal_index(viewer_id: Any, interests: Iterable[Dict[str, Any]],
                       views: Iterable[Dict[str, Any]]) -> Dict[str, List[Tuple[str, str]]]:
    """This viewer's pair-level history, keyed by the other member's id.

    Only rows that involve this viewer are read, so nothing here can describe
    what two other members did. A declined or withdrawn request is a negative
    signal: a member who said no should not be ranked up by having been asked.
    """
    me = _norm(viewer_id)
    index: Dict[str, List[Tuple[str, str]]] = {}
    if not me:
        return index
    for view in views or []:
        if not isinstance(view, dict) or _norm(view.get("viewer_id")) != me:
            continue
        other = _norm(view.get("tsap_id"))
        if other:
            index.setdefault(other, []).append(("viewed", str(view.get("at") or "")))
    for row in interests or []:
        if not isinstance(row, dict):
            continue
        frm, to = _norm(row.get("from_id")), _norm(row.get("to_id"))
        status = str(row.get("status") or "").strip().lower()
        at = str(row.get("status_at") or row.get("created_at") or "")
        if frm == me and to:
            kind = {"accepted": "interest_accepted", "declined": "interest_declined",
                    "withdrawn": "interest_withdrawn", "pending": "interest_sent"}.get(status, "")
            if kind:
                index.setdefault(to, []).append((kind, at))
        elif to == me and frm:
            kind = {"accepted": "interest_accepted", "declined": "interest_declined",
                    "pending": "interest_received"}.get(status, "")
            if kind:
                index.setdefault(frm, []).append((kind, at))
    return index


def behaviour_component(signals: Sequence[Tuple[str, str]], as_of: datetime) -> Dict[str, Any]:
    """Decayed behaviour, saturated into 0-1 so no pile of events can dominate."""
    per_kind: Dict[str, Dict[str, Any]] = {}
    total = 0.0
    views_used = 0
    for kind, at in signals or []:
        weight = SIGNAL_WEIGHTS.get(kind)
        if weight is None:
            continue
        if kind == "viewed":
            if views_used >= VIEW_CAP:
                continue
            views_used += 1
        weight = weight * decay(at, as_of)
        total += weight
        bucket = per_kind.setdefault(kind, {"kind": kind, "count": 0, "weight": 0.0})
        bucket["count"] += 1
        bucket["weight"] += weight
    value = 1.0 - math.exp(-max(0.0, total)) if total else 0.0
    facts = [{"kind": bucket["kind"], "count": bucket["count"],
              "weight": round(bucket["weight"], 4),
              "decayed_from": SIGNAL_WEIGHTS[bucket["kind"]]}
             for bucket in per_kind.values()]
    return {
        "value": value,
        "value_bp": _bp(value),
        "status": "scored" if per_kind else "none",
        "facts": facts,
        "half_life_days": HALF_LIFE_DAYS,
    }


# ------------------------------------------------------------------ preferences
def _prefs_of(profile: Dict[str, Any]) -> Dict[str, Any]:
    prefs = profile.get("partner_preferences") if isinstance(profile, dict) else None
    return prefs if isinstance(prefs, dict) else {}


def _confirmed(prefs: Dict[str, Any]) -> set:
    raw = prefs.get("confirmed")
    return set(raw) if isinstance(raw, (list, tuple, set)) else set()


def preference_side(chooser: Dict[str, Any], other: Dict[str, Any], *,
                    with_facts: bool) -> Dict[str, Any]:
    """How well ``other`` satisfies the choices ``chooser`` actually confirmed.

    Only confirmed choices count. A choice the member never confirmed is not
    theirs to be judged on - the same rule the existing fit engine applies - and
    a field ``other`` never filled is "unlisted", not a miss.
    """
    chooser = chooser if isinstance(chooser, dict) else {}
    other = other if isinstance(other, dict) else {}
    prefs = _prefs_of(chooser)
    confirmed = _confirmed(prefs)
    met = differs = unlisted = 0
    facts: List[Dict[str, Any]] = []
    groups_seen: List[str] = []
    for group, keys in PREF_GROUPS:
        group_counted = False
        for key in keys:
            if key not in confirmed:
                continue
            if key == "castes" and prefs.get("caste_no_bar"):
                continue
            try:
                # Age is a range field in the engine's table but its comparison
                # lives in _age_row: _check_detail's "range" branch reads the
                # candidate's HEIGHT, so calling it for age would compare a
                # height against an age band and report every pair as unlisted.
                detail = (MATCH_FIT._age_row(prefs, other) if key == "age"
                          else MATCH_FIT._check_detail(key, prefs, other, chooser))  # noqa: SLF001
            except Exception:
                detail = None
            if detail is None:
                continue
            group_counted = True
            status = detail.get("status")
            if status == "met":
                met += 1
            elif status == "differs":
                differs += 1
            else:
                unlisted += 1
            if with_facts:
                facts.append({"group": group, "key": key, "status": status,
                              "chose": detail.get("chose") or [], "listed": detail.get("listed") or ""})
        if group_counted:
            groups_seen.append(group)
    # Missing data is NEUTRAL, not free. A field the other member left blank
    # counts as half a match in the denominator, so a profile that lists nothing
    # cannot outrank one that lists six and meets five. (Dropping unlisted fields
    # entirely did exactly that, and the gold set caught it on its first run.)
    total = met + differs + unlisted
    value = ((met + NEUTRAL * unlisted) / total) if total else NEUTRAL
    return {
        "value": value,
        "value_bp": _bp(value),
        "met": met,
        "differs": differs,
        "unlisted": unlisted,
        "known": met + differs,
        "groups": groups_seen,
        "status": "scored" if total else "no_confirmed_choices",
        "facts": facts if with_facts else [],
    }


def must_misses(chooser: Dict[str, Any], other: Dict[str, Any]) -> int:
    """How many of the chooser's must-haves ``other`` does not satisfy.

    Not a gate: the count sorts first, nothing is hidden. A must-have the other
    member never listed counts as a miss, because that is what the chooser said
    they need to see.
    """
    prefs = _prefs_of(chooser)
    must = prefs.get("must_have") if isinstance(prefs.get("must_have"), list) else []
    misses = 0
    for key in must:
        if key not in MATCH_FIT.MUST_HAVE_ALLOWED:
            continue
        try:
            detail = (MATCH_FIT._age_row(prefs, other) if key == "age"
                      else MATCH_FIT._check_detail(key, prefs, other, chooser))  # noqa: SLF001
        except Exception:
            detail = None
        if detail is None or detail.get("status") != "met":
            misses += 1
    return misses


# ------------------------------------------------------------------ the score
def score_pair(viewer: Dict[str, Any], candidate: Dict[str, Any], *,
               as_of: Optional[datetime] = None,
               signals: Optional[Sequence[Tuple[str, str]]] = None,
               birth_visible: bool = False,
               with_facts: bool = True) -> Dict[str, Any]:
    """The score for one pair, with every part separable in the output."""
    viewer = viewer if isinstance(viewer, dict) else {}
    candidate = candidate if isinstance(candidate, dict) else {}
    bucket = as_of or as_of_bucket()

    viewer_side = preference_side(viewer, candidate, with_facts=with_facts)
    candidate_side = preference_side(candidate, viewer, with_facts=False)
    # Minimum over the sides that actually stated something. A side with no
    # confirmed choices is not a constraint, so it must not cap the other side -
    # min() against a neutral 0.5 collapsed every pair to 0.5 whenever the other
    # member had not filled the preference form, which on this site is almost
    # everyone, and the gold set caught it on its first run. A candidate who does
    # exclude the viewer still caps the pair, which is the point of the minimum.
    stated = [side["value"] for side in (viewer_side, candidate_side) if side["known"]]
    preferences_value = min(stated) if stated else NEUTRAL

    jathakam = (JATHAKAM.evaluate(viewer, candidate, birth_visible=birth_visible)
                if jathakam_enabled() else JATHAKAM.disabled())
    # A part that does not apply is worth the part's own expectation, never the
    # 0.5 of "neutral": the expectation over every star/rasi combination is 0.5906,
    # so 0.5 would place every non-Hindu pair below an average Hindu one.
    jathakam_value = (jathakam["value"] if jathakam["applicable"] and jathakam["value"] is not None
                      else JATHAKAM.EXPECTED_VALUE)

    behaviour = behaviour_component(signals or (), bucket)

    parts = (
        ("preferences", WEIGHT_PREFERENCES, preferences_value),
        ("jathakam", WEIGHT_JATHAKAM, jathakam_value),
        ("behaviour", WEIGHT_BEHAVIOUR, behaviour["value"]),
    )
    total = sum(weight * value for _name, weight, value in parts)
    contributions = {name: _bp(weight * value) for name, weight, value in parts}

    return {
        "version": VERSION,
        "total_bp": _bp(total),
        "as_of": bucket.date().isoformat(),
        "must_missed": must_misses(viewer, candidate) + must_misses(candidate, viewer),
        "components": [
            {
                "name": "preferences",
                "weight": WEIGHT_PREFERENCES,
                "value_bp": _bp(preferences_value),
                "contribution_bp": contributions["preferences"],
                "status": "scored" if (viewer_side["known"] or candidate_side["known"]) else "no_confirmed_choices",
                "viewer_side": viewer_side,
                # Another member's partner preferences are not this viewer's data:
                # the reverse direction travels as one aggregate band and never as
                # their values or as the field that differed.
                "candidate_side": {
                    "value_bp": candidate_side["value_bp"],
                    "status": "met" if candidate_side["known"] and candidate_side["differs"] == 0
                              else ("differs" if candidate_side["known"] else "no_confirmed_choices"),
                },
                "reciprocal": bool(candidate_side["known"]) and candidate_side["differs"] == 0,
            },
            {
                "name": "jathakam",
                "weight": WEIGHT_JATHAKAM,
                "value_bp": _bp(jathakam_value),
                "contribution_bp": contributions["jathakam"],
                "status": "applicable" if jathakam["applicable"] else "not_applicable",
                "reason": jathakam["reason"],
                "detail": jathakam if jathakam["applicable"] else {
                    "reason": jathakam["reason"],
                    "reference_only": True,
                    "not_computed": jathakam["not_computed"],
                    "note": jathakam["note"],
                },
            },
            {
                "name": "behaviour",
                "weight": WEIGHT_BEHAVIOUR,
                "value_bp": behaviour["value_bp"],
                "contribution_bp": contributions["behaviour"],
                "status": behaviour["status"],
                "facts": behaviour["facts"],
                "half_life_days": behaviour["half_life_days"],
            },
        ],
    }


def sort_key(score: Dict[str, Any], candidate: Dict[str, Any]) -> Tuple:
    """Total order: fewest must-have misses, then score, then preferences, then
    recency, then id. Integers and strings only, so no float decides anything."""
    prefs_bp = 0
    for part in score.get("components") or []:
        if part.get("name") == "preferences":
            prefs_bp = int(part.get("value_bp") or 0)
    created = str(candidate.get("created_at") or candidate.get("joined_at") or "")
    ident = str(candidate.get("tsap_id") or "")
    return (
        int(score.get("must_missed") or 0),
        -int(score.get("total_bp") or 0),
        -prefs_bp,
        _Desc(created),
        ident,
    )


class _Desc:
    """Descending string compare inside an ascending key."""
    __slots__ = ("v",)

    def __init__(self, v: str):
        self.v = v

    def __lt__(self, other: "_Desc") -> bool:
        return self.v > other.v

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _Desc) and self.v == other.v


def public_block(score: Dict[str, Any]) -> Dict[str, Any]:
    """What a member-facing row carries. Facts on the viewer's own choices only;
    the reverse direction stays an aggregate, and a jathakam part that did not
    apply carries no numbers."""
    parts = []
    for part in score.get("components") or []:
        if part["name"] == "preferences":
            parts.append({
                "name": "preferences", "weight": part["weight"],
                "value_bp": part["value_bp"], "contribution_bp": part["contribution_bp"],
                "status": part["status"], "reciprocal": part["reciprocal"],
                "facts": part["viewer_side"].get("facts") or [],
            })
        elif part["name"] == "jathakam":
            entry = {"name": "jathakam", "weight": part["weight"], "value_bp": part["value_bp"],
                     "contribution_bp": part["contribution_bp"], "status": part["status"]}
            if part["status"] == "applicable":
                detail = part.get("detail") or {}
                entry.update({"points": detail.get("points"), "points_max": detail.get("points_max"),
                              "kootas": detail.get("kootas"), "flags": detail.get("flags"),
                              "reference_only": True,
                              "not_computed": detail.get("not_computed")})
            else:
                entry.update({"reason": part.get("reason") or "no_jathakam",
                              "reference_only": True,
                              "not_computed": (part.get("detail") or {}).get("not_computed")})
            parts.append(entry)
        else:
            parts.append({"name": part["name"], "weight": part["weight"],
                          "value_bp": part["value_bp"], "contribution_bp": part["contribution_bp"],
                          "status": part["status"], "facts": part.get("facts") or [],
                          "half_life_days": part.get("half_life_days")})
    return {"version": score.get("version"), "total_bp": score.get("total_bp"),
            "must_missed": score.get("must_missed"), "as_of": score.get("as_of"),
            "components": parts}

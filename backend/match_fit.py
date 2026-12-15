"""Matching spec v3 (section 5): the pure fit engine. No I/O, no routes, no
flag reads; nothing imports this yet (flags OFF, wired in a later PR).

What it does, exactly as the spec words it:
  * Eligibility is religion-first: same religion only, and Hindu-only fields
    (gothram, star, rasi, dosham) are never read unless BOTH sides are Hindu.
  * Strict gates: age, community, marital status keep today's rule (a listed
    value that falls outside the choice hides the profile; an unlisted value
    passes). Only a "must have" field (age, community, marital status) also
    hides a profile that has not listed it, and reports it so the screen can
    say "N hidden because they have not listed this".
  * Nice-to-have choices count only when CONFIRMED by the member. Starting
    values never count. "Any" clears a choice. Each counted choice is
    matches / differs / unknown; must-have gates are not points.
  * Order: matched count, then percentage, then profile completeness, then
    recency. Count first means hiding details cannot raise rank. Fewer than
    3 confirmed choices: no count, order stays newest.
  * Never ranks by the other person's private preferences, verification or
    payment.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import models as MODELS
import quality as QUALITY

MIN_CONFIRMED_FOR_COUNT = 3
MUST_HAVE_ALLOWED = ("age", "castes", "marital_statuses")
HINDU = "hindu"
HINDU_ONLY_KEYS = ("stars", "rasis", "gothram_exclude", "dosham")
_ANY = {"any", "all", "no preference", "ఏదైనా", "అన్నీ"}

# nice-to-have keys evaluated in order (Hindu-only ones gated by religion)
NICE_KEYS = ("sub_castes", "educations", "jobs", "districts", "states", "diet",
             "mother_tongues", "family_types", "height", "min_salary", "stars", "rasis", "gothram_exclude", "dosham")


def _s(v: Any) -> str:
    return str(v).strip() if v is not None else ""


def _fold(v: Any) -> str:
    return _s(v).casefold()


def _values(prefs: Dict[str, Any], key: str) -> List[str]:
    raw = prefs.get(key)
    if not raw and not isinstance(raw, (list, tuple, set)):
        return []  # None, "", 0, False: no choice (same as main.py values())
    if not isinstance(raw, (list, tuple, set)):
        raw = [raw]
    out = [_s(x) for x in raw if _s(x)]
    # "Any" clears the other choices: no preference, not counted.
    if any(_fold(x) in _ANY for x in out):
        return []
    return out


def _in(listed: Any, wanted: Sequence[str]) -> bool:
    want = {_fold(w) for w in wanted}
    tokens = {_fold(t) for t in _s(listed).split(",") if _s(t)}
    return bool(tokens & want) or _fold(listed) in want


def _is_hindu(religion: Any) -> bool:
    return _fold(religion) == HINDU


def _int(v: Any) -> int:
    try:
        return int(v)
    except (TypeError, ValueError, OverflowError):
        return 0


def _gate(prefs: Dict[str, Any], cand: Dict[str, Any], must: Iterable[str]
          ) -> Tuple[bool, List[str]]:
    """Strict gates. Returns (passes, [must-have keys the candidate left empty]).
    A profile that also fails a hard gate is NOT reported as hidden-because-
    not-listed: including unlisted profiles would not show it, so counting it
    would promise profiles the "include them" switch cannot deliver."""
    must = set(must) & set(MUST_HAVE_ALLOWED)
    missing: List[str] = []
    # age
    cage = _int(cand.get("age"))
    lo, hi = _int(prefs.get("age_min")) or 18, _int(prefs.get("age_max")) or 70
    if cage:
        if not lo <= cage <= hi:
            return False, []
    elif "age" in must:
        missing.append("age")
    # community (the no-bar switch keeps today's meaning)
    pc = _values(prefs, "castes")
    cc = _s(cand.get("caste"))
    if pc and not bool(prefs.get("caste_no_bar")):
        if cc:
            if not _in(cc, pc):
                return False, []
        elif "castes" in must:
            missing.append("castes")
    # marital status (compared by meaning: "Pelli Kaledu" is "Never Married")
    pm = _values(prefs, "marital_statuses")
    cm = _s(cand.get("marital_status"))
    if pm:
        if cm:
            if not MODELS.marital_status_matches(cm, pm):
                return False, []
        elif "marital_statuses" in must:
            missing.append("marital_statuses")
    return (not missing), missing


def _gothram_exclude_on(prefs: Dict[str, Any]) -> bool:
    v = prefs.get("gothram_exclude")
    if isinstance(v, str):
        return bool(v.strip()) and _fold(v) not in _ANY and _fold(v) not in ("false", "no", "0")
    return bool(v)


def _check(key: str, prefs: Dict[str, Any], cand: Dict[str, Any]) -> Optional[str]:
    """'met' / 'differs' / 'unknown' for one nice-to-have key, or None when the
    member has no usable choice for it (not counted)."""
    if key in ("sub_castes", "educations", "jobs", "districts", "states", "stars", "rasis",
               "mother_tongues", "family_types"):
        want = _values(prefs, key)
        if not want:
            return None
        field = {"sub_castes": "sub_caste", "educations": "education", "jobs": "job",
                 "districts": "district", "states": "state", "stars": "star",
                 "rasis": "rasi", "mother_tongues": "mother_tongue",
                 "family_types": "family_type"}[key]
        listed = _s(cand.get(field))
        if not listed:
            return "unknown"
        if key == "jobs":
            return MODELS.jobs_match(listed, want) or None
        if key == "educations":
            return MODELS.educations_match(listed, want) or None
        if key == "states":
            return "met" if MODELS.states_match(listed, want) else "differs"
        return "met" if _in(listed, want) else "differs"
    if key == "diet":
        want = _s(prefs.get("diet"))
        if not want or _fold(want) in _ANY:
            return None
        r = QUALITY.diet_preference_match(want, cand.get("diet"))
        return {"met": "met", "not_met": "differs"}.get(r, "unknown")
    if key == "height":
        lo, hi = _s(prefs.get("height_min")), _s(prefs.get("height_max"))
        if not (lo or hi):
            return None
        cm = QUALITY._height_cm(cand.get("height"))
        if not cm:
            return "unknown"
        lo_cm = QUALITY._height_cm(lo) if lo else 0
        hi_cm = QUALITY._height_cm(hi) if hi else 0
        ok = (not lo_cm or cm >= lo_cm) and (not hi_cm or cm <= hi_cm)
        return "met" if ok else "differs"
    if key == "min_salary":
        want = _s(prefs.get("min_salary"))
        if not want or _fold(want) in _ANY:
            return None
        r = QUALITY.income_range_comparison(_s(cand.get("salary")), want)
        return {"met": "met", "below": "differs"}.get(r, "unknown")
    if key == "gothram_exclude":
        if not _gothram_exclude_on(prefs):
            return None
        mine, theirs = _fold(prefs.get("own_gothram")), _fold(cand.get("gothram"))
        if not mine or not theirs:
            return "unknown"
        return "differs" if mine == theirs else "met"
    if key == "dosham":
        want = _s(prefs.get("dosham"))
        if not want or _fold(want) in _ANY:
            return None
        listed = _s(cand.get("dosham"))
        if not listed:
            return "unknown"
        return "met" if _fold(listed) == _fold(want) else "differs"
    return None


def evaluate_fit(prefs: Dict[str, Any], candidate: Dict[str, Any], *,
                 viewer_religion: Any, confirmed: Iterable[str] = (),
                 must_have: Iterable[str] = ()) -> Dict[str, Any]:
    """Fit of one candidate against one viewer's CONFIRMED choices."""
    prefs = prefs if isinstance(prefs, dict) else {}
    candidate = candidate if isinstance(candidate, dict) else {}
    out: Dict[str, Any] = {"eligible": False, "hidden_not_listed": [], "checks": [],
                           "matched": 0, "differs": 0, "unknown": 0, "checked": 0,
                           "pct": None, "show_count": False}
    # religion first: same religion only, both sides stated
    viewer_class = MODELS.religion_class(viewer_religion)
    if not viewer_class or viewer_class != MODELS.religion_class(candidate.get("religion")):
        return out
    passes, missing = _gate(prefs, candidate, must_have)
    if not passes:
        out["hidden_not_listed"] = missing
        return out
    out["eligible"] = True
    both_hindu = _is_hindu(viewer_religion) and _is_hindu(candidate.get("religion"))
    conf = set(confirmed)
    counted_choices = 0
    for key in NICE_KEYS:
        if key in HINDU_ONLY_KEYS and not both_hindu:
            continue           # never read, never shown
        if key not in conf:
            continue           # starting values do not count
        status = _check(key, prefs, candidate)
        if status is None:
            continue
        counted_choices += 1
        out["checks"].append({"key": key, "status": status})
        out["checked"] += 1
        if status == "met":
            out["matched"] += 1
        elif status == "differs":
            out["differs"] += 1
        else:
            out["unknown"] += 1
    out["confirmed_choices"] = _confirmed_choice_count(prefs, conf, both_hindu)
    out["show_count"] = out["confirmed_choices"] >= MIN_CONFIRMED_FOR_COUNT
    if out["checked"]:
        out["pct"] = (100 * out["matched"]) // out["checked"]
    return out


def _confirmed_choice_count(prefs: Dict[str, Any], conf: set, both_hindu: bool) -> int:
    """How many confirmed choices the MEMBER has (independent of the candidate),
    so the count rule cannot flip per profile."""
    n = 0
    for key in NICE_KEYS:
        if key in HINDU_ONLY_KEYS and not both_hindu:
            continue
        if key in conf and _has_choice(key, prefs):
            n += 1
    return n


def _has_choice(key: str, prefs: Dict[str, Any]) -> bool:
    if key == "height":
        return bool(_s(prefs.get("height_min")) or _s(prefs.get("height_max")))
    if key in ("diet", "min_salary", "dosham"):
        v = _s(prefs.get(key))
        return bool(v) and _fold(v) not in _ANY
    if key == "gothram_exclude":
        return _gothram_exclude_on(prefs)
    return bool(_values(prefs, key))


def rank_key(result: Dict[str, Any], candidate: Dict[str, Any]) -> Tuple:
    """Sort key (ascending). Count first, then percentage, then completeness,
    then recency; with fewer than 3 confirmed choices, newest only."""
    joined = _s(candidate.get("created_at") or candidate.get("joined_at"))
    # larger timestamp string = newer; negate by sorting on a reversed tuple
    if not result.get("show_count"):
        return (0, 0, 0, _Rev(joined))
    return (-result["matched"], -(result["pct"] or 0),
            -_int(candidate.get("completeness")), _Rev(joined))


class _Rev:
    """Descending string compare inside an ascending sort key."""
    __slots__ = ("v",)

    def __init__(self, v: str):
        self.v = v

    def __lt__(self, other: "_Rev") -> bool:
        return self.v > other.v

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _Rev) and self.v == other.v


def order_candidates(prefs: Dict[str, Any], candidates: Sequence[Dict[str, Any]], *,
                     viewer_religion: Any, confirmed: Iterable[str] = (),
                     must_have: Iterable[str] = (), best_fit: bool = False,
                     include_hidden: bool = False) -> Dict[str, Any]:
    """Eligible candidates in order, plus the hidden-because-not-listed counts.
    best_fit False (the launch default) keeps newest-first, so nothing changes
    for existing members; best_fit True applies the fit order."""
    rows: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    unlisted_rows: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    hidden: Dict[str, int] = {}
    conf = list(confirmed)
    for c in candidates:
        r = evaluate_fit(prefs, c, viewer_religion=viewer_religion,
                         confirmed=conf, must_have=must_have)
        if r["eligible"]:
            rows.append((r, c))
        elif r["hidden_not_listed"]:
            unlisted_rows.append((r, c))
        for k in r["hidden_not_listed"]:
            hidden[k] = hidden.get(k, 0) + 1
    if best_fit:
        rows.sort(key=lambda rc: rank_key(rc[0], rc[1]))
    else:
        rows.sort(key=lambda rc: _Rev(_s(rc[1].get("created_at") or rc[1].get("joined_at"))))
    items = [{"candidate": c, "fit": r, "unlisted": False} for r, c in rows]
    if include_hidden:
        # The "include them" switch: profiles that passed every hard gate but
        # left a must-have field empty. They never outrank an eligible profile,
        # carry no fit count, and are marked so the UI can say why they show.
        unlisted_rows.sort(key=lambda rc: _Rev(_s(rc[1].get("created_at") or rc[1].get("joined_at"))))
        items += [{"candidate": c, "fit": r, "unlisted": True} for r, c in unlisted_rows]
    return {"items": items, "hidden_not_listed": hidden}

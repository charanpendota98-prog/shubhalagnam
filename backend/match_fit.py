"""Matching spec v3 (section 5): the pure fit engine. No I/O, no routes, no
flag reads.

What it does, exactly as the spec words it:
  * Eligibility is religion-first: same religion only, and a field that belongs
    to one faith (Hindu gothram/star/rasi/dosham/sub-caste, Muslim sect) is
    never read, shown or scored for a member of another faith.
  * Strict gates: age, community, marital status keep today's rule (a listed
    value that falls outside the choice hides the profile; an unlisted value
    passes). Only a "must have" field (age, community, marital status) also
    hides a profile that has not listed it, and reports it so the screen can
    say "N hidden because they have not listed this".
  * Nice-to-have choices count only when CONFIRMED by the member. Starting
    values never count. "Any" clears a choice. Each counted choice is
    matches / differs / unknown; must-have gates are not points.
  * Order: own faith first, then matched count, then recency, then profile id.
    No percentage and no completeness - a profile must not outrank another for
    being longer - and the last two make the order total, so the same inputs
    give the same order however the candidate list is arranged.
  * Never ranks by the other person's private preferences, verification or
    payment.

v4 (this file): the field table below is the single declaration of what a
preference is, which faiths it belongs to and what it reads. The engine, the
save route's validation and the shadow report all read it, so a new field is
added in one place instead of three.

Community is one key with a different meaning per faith: caste for a Hindu
member, biradari for a Muslim member, denomination for a Christian member. The
lists come from matchpro.RELIGION_CASTES, which is also what registration
offers, so the engine and the form can never disagree about what a member's
own faith contains. A community choice that belongs to another faith's list is
reported (``stale_community_choices``) and left out of the gate: it can never
match anyone of this member's faith, and honouring it would empty the page.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import models as MODELS
import quality as QUALITY

MIN_CONFIRMED_FOR_COUNT = 3
HINDU = "hindu"
MUSLIM = "muslim"
CHRISTIAN = "christian"
ALL_FAITHS = (HINDU, MUSLIM, CHRISTIAN)
_ANY = {"any", "all", "no preference", "ఏదైనా", "అన్నీ"}


@dataclass(frozen=True)
class Field:
    """One partner-preference field.

    key      the preference key the member's saved preferences carry
    profile  the candidate profile field the choice is compared with
    kind     "list" (many values), "single", "range" (min/max) or "bool"
    faiths   the religions this field belongs to; empty means every faith
    gate     a hard filter: a listed value outside the choice hides the profile
    must_have  the member may also require the field to be listed
    community  the faith's primary community field (label differs per faith)
    """
    key: str
    profile: str
    kind: str
    faiths: Tuple[str, ...] = ALL_FAITHS
    gate: bool = False
    must_have: bool = False
    community: bool = False


# Order matters: it is the order the checks are reported in, and the order the
# confirm panel lists them. Gates come last because they are not points.
FIELDS: Tuple[Field, ...] = (
    Field("sub_castes", "sub_caste", "list", faiths=(HINDU,)),
    Field("educations", "education", "list"),
    Field("jobs", "job", "list"),
    Field("districts", "district", "list"),
    Field("states", "state", "list"),
    Field("diet", "diet", "single"),
    Field("mother_tongues", "mother_tongue", "list"),
    Field("family_types", "family_type", "list"),
    Field("height", "height", "range"),
    Field("min_salary", "salary", "single"),
    Field("stars", "star", "list", faiths=(HINDU,)),
    Field("rasis", "rasi", "list", faiths=(HINDU,)),
    Field("gothram_exclude", "gothram", "bool", faiths=(HINDU,)),
    Field("dosham", "dosham", "single", faiths=(HINDU,)),
    Field("sects", "sect", "list", faiths=(MUSLIM,)),
    Field("age", "age", "range", gate=True, must_have=True),
    Field("castes", "caste", "list", gate=True, must_have=True, community=True),
    Field("marital_statuses", "marital_status", "list", gate=True, must_have=True),
)

BY_KEY: Dict[str, Field] = {field.key: field for field in FIELDS}

# Compatibility names the routes and the confirm panel already import.
NICE_KEYS = tuple(field.key for field in FIELDS if not field.gate)
# Every field, gates included. A label answers every choice the member confirmed;
# eligibility stays the gate's separate answer.
ALL_KEYS = tuple(field.key for field in FIELDS)
HINDU_ONLY_KEYS = tuple(field.key for field in FIELDS if field.faiths == (HINDU,))
MUST_HAVE_ALLOWED = tuple(field.key for field in FIELDS if field.must_have)

# What the community field is called for each faith. The engine never shows
# another faith's word: a Christian member is asked about denomination, not caste.
COMMUNITY_LABELS = {HINDU: "caste", MUSLIM: "biradari", CHRISTIAN: "denomination"}

_VOCAB_CACHE: Optional[Dict[str, set]] = None


def engine_enabled() -> bool:
    """The one switch. Off means the site behaves exactly as it did before v2."""
    return str(os.getenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "0")).strip().lower() in ("1", "true", "yes", "on")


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


def _norm_community(value: Any) -> str:
    return " ".join(str(value or "").casefold().replace("_", " ").split())


def _community_tokens(value: str) -> List[str]:
    return [t for t in _norm_community(value).split(" ") if t]


def _edit_distance(a: str, b: str, cap: int = 3) -> int:
    """Levenshtein, capped: only ever asked whether two names are one typo apart."""
    if a == b:
        return 0
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def community_overlap(candidate_value: Any, pref_list: Any) -> bool:
    """Is the candidate's community one of the communities the member chose?

    THE RULE, in one place, because the gate and the why-sheet disagreed about it.

    Matching is by OVERLAP over a list: saved preferences carry `castes`, plural. A
    member who chose two communities must match a candidate in either of them, and the
    explanation must say the same thing the gate decided.

    A spelling variant is the same community (Yadav / Yadava). A SUBSET is not: "Arya
    Vysya" is narrower than "Vysya", and treating a narrower community as a variant of a
    wider one widens who a member sees without her saying so - the same ruling that lets
    Yadav match Yadava and refuses to let Arya Vysya match Vysya.

    Nothing stated is not a refusal: an empty list, an empty candidate value, or "any"
    is a match, because a value that was never stated is unknown rather than refused.
    """
    entries = pref_list if isinstance(pref_list, (list, tuple, set)) else [pref_list]
    entries = [e for e in entries if str(e or "").strip()]
    candidate = _norm_community(candidate_value)
    if not entries:
        return True
    if not candidate:
        return True
    for entry in entries:
        # One entry may hold several spellings ("Reddy/Kamma"); each part is a choice.
        parts = [part for part in str(entry).replace("/", "|").replace(",", "|")
                 .replace("+", "|").replace("&", "|").replace("(", "|").replace(")", "|").split("|")]
        for part in parts:
            wanted = _norm_community(part)
            if not wanted:
                continue
            if wanted in {"any", "all", "anni", "castenobar", "no bar", "no preference", "no caste bar"}:
                return True
            if wanted == candidate:
                return True
            wanted_tokens, candidate_tokens = set(_community_tokens(wanted)), set(_community_tokens(candidate))
            if wanted_tokens and candidate_tokens and (
                wanted_tokens < candidate_tokens or candidate_tokens < wanted_tokens
            ):
                # One name is a narrower form of the other. Different communities.
                continue
            if _edit_distance(wanted, candidate) <= (1 if min(len(wanted), len(candidate)) <= 6 else 2):
                return True
    return False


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


def faith_of(religion: Any) -> str:
    """The faith class a stored religion label means, or "" when unstated."""
    return MODELS.religion_class(religion)


def field_applies(key: str, faith: str) -> bool:
    """True when a field may be read for this faith. Unknown faith: only the
    faith-neutral fields, so an unstated religion can never borrow a rule that
    belongs to one faith."""
    field = BY_KEY.get(key)
    if not field:
        return False
    if not faith:
        return field.faiths == ALL_FAITHS
    return faith in field.faiths


def keys_for(religion: Any) -> Tuple[str, ...]:
    """Every preference key this member's faith may set, in field order."""
    faith = faith_of(religion)
    return tuple(field.key for field in FIELDS if field_applies(field.key, faith))


def community_label(religion: Any) -> str:
    return COMMUNITY_LABELS.get(faith_of(religion), "community")


def community_vocab(religion: Any) -> List[str]:
    """The community labels this member's own faith offers, A-Z.

    Same source as registration (matchpro.RELIGION_CASTES), so the engine can
    never offer or accept a label the form does not."""
    import matchpro as _MP
    try:
        return list(_MP.castes_for(_s(religion) or "Hindu").get("castes") or [])
    except Exception:
        return []


def _vocab_by_faith() -> Dict[str, set]:
    global _VOCAB_CACHE
    if _VOCAB_CACHE is None:
        import matchpro as _MP
        built: Dict[str, set] = {}
        for name, values in getattr(_MP, "RELIGION_CASTES", {}).items():
            faith = faith_of(name)
            if faith:
                built[faith] = {_fold(value) for value in values}
        _VOCAB_CACHE = built
    return _VOCAB_CACHE


def foreign_community_choices(prefs: Dict[str, Any], religion: Any) -> List[str]:
    """Community choices that belong to ANOTHER faith's list.

    A Hindu label in a Muslim member's preferences can never match anyone of
    their own faith. The engine reports it instead of silently emptying the
    page, and leaves it out of the gate (see ``_gate``). A label that is in no
    list at all is a self-description and is never treated as foreign.
    """
    faith = faith_of(religion)
    if not faith:
        return []
    mine = {_fold(value) for value in community_vocab(religion)}
    vocab = _vocab_by_faith()
    out: List[str] = []
    for value in _values(prefs, "castes"):
        folded = _fold(value)
        if folded in mine:
            continue
        if any(folded in values for other, values in vocab.items() if other != faith):
            out.append(value)
    return out


def _gate(prefs: Dict[str, Any], cand: Dict[str, Any], must: Iterable[str]
          ) -> Tuple[bool, List[str], str]:
    """Strict gates. Returns (passes, [must-have keys the candidate left empty],
    reason) where reason names the gate that failed ("" when it passed).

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
            return False, [], "age"
    elif "age" in must:
        missing.append("age")
    # community (the no-bar switch keeps today's meaning)
    pc = _values(prefs, "castes")
    if pc:
        faith = faith_of(cand.get("religion"))
        foreign = {_fold(value) for value in _values(prefs, "castes")
                   if _is_foreign(value, faith)}
        pc = [value for value in pc if _fold(value) not in foreign]
    cc = _s(cand.get("caste"))
    if pc and not bool(prefs.get("caste_no_bar")):
        if cc:
            if not _in(cc, pc):
                return False, [], "castes"
        elif "castes" in must:
            missing.append("castes")
    # marital status (compared by meaning: "Pelli Kaledu" is "Never Married")
    pm = _values(prefs, "marital_statuses")
    cm = _s(cand.get("marital_status"))
    if pm:
        if cm:
            if not MODELS.marital_status_matches(cm, pm):
                return False, [], "marital_statuses"
        elif "marital_statuses" in must:
            missing.append("marital_statuses")
    return (not missing), missing, ("" if not missing else missing[0])


def _is_foreign(value: Any, faith: str) -> bool:
    """True when a community label belongs to a faith other than ``faith``."""
    folded = _fold(value)
    if not folded or not faith:
        return False
    vocab = _vocab_by_faith()
    if folded in vocab.get(faith, set()):
        return False
    return any(folded in values for other, values in vocab.items() if other != faith)


def _gothram_exclude_on(prefs: Dict[str, Any]) -> bool:
    v = prefs.get("gothram_exclude")
    if isinstance(v, str):
        return bool(v.strip()) and _fold(v) not in _ANY and _fold(v) not in ("false", "no", "0")
    return bool(v)


def _check_detail(key: str, prefs: Dict[str, Any], cand: Dict[str, Any],
                  viewer: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """One counted choice: {"key", "status", "chose", "listed"} or None when the
    member has no usable choice for it (not counted).

    ``chose`` and ``listed`` are the two values the verdict was read from, so
    the screen can say why in the member's own words instead of re-deriving the
    comparison in JavaScript (which is how the two used to drift apart)."""
    field = BY_KEY.get(key)
    if field is None:
        return None
    listed = _s(cand.get(field.profile))
    if field.kind == "list":
        want = _values(prefs, key)
        if not want:
            return None
        if not listed:
            return {"key": key, "status": "unknown", "chose": want, "listed": ""}
        if key == "jobs":
            status = MODELS.jobs_match(listed, want) or ""
            return {"key": key, "status": status, "chose": want, "listed": listed} if status else None
        if key == "educations":
            status = MODELS.educations_match(listed, want) or ""
            return {"key": key, "status": status, "chose": want, "listed": listed} if status else None
        if key == "states":
            return {"key": key, "status": "met" if MODELS.states_match(listed, want) else "differs",
                    "chose": want, "listed": listed}
        if key == "castes":
            want = [value for value in want if not _is_foreign(value, faith_of(cand.get("religion")))]
            if not want:
                return None
        return {"key": key, "status": "met" if _in(listed, want) else "differs",
                "chose": want, "listed": listed}
    if field.kind == "single":
        want = _s(prefs.get(key))
        if not want or _fold(want) in _ANY:
            return None
        if not listed:
            return {"key": key, "status": "unknown", "chose": [want], "listed": ""}
        if key == "diet":
            result = QUALITY.diet_preference_match(want, cand.get("diet"))
            status = {"met": "met", "not_met": "differs"}.get(result, "unknown")
        elif key == "min_salary":
            result = QUALITY.income_range_comparison(listed, want)
            status = {"met": "met", "below": "differs"}.get(result, "unknown")
        else:
            status = "met" if _fold(listed) == _fold(want) else "differs"
        return {"key": key, "status": status, "chose": [want], "listed": listed}
    if field.kind == "range":
        lo, hi = _s(prefs.get(key + "_min")), _s(prefs.get(key + "_max"))
        if not (lo or hi):
            return None
        cm = QUALITY._height_cm(cand.get("height"))
        if not cm:
            return {"key": key, "status": "unknown", "chose": [lo, hi], "listed": ""}
        lo_cm = QUALITY._height_cm(lo) if lo else 0
        hi_cm = QUALITY._height_cm(hi) if hi else 0
        ok = (not lo_cm or cm >= lo_cm) and (not hi_cm or cm <= hi_cm)
        return {"key": key, "status": "met" if ok else "differs", "chose": [lo, hi], "listed": listed}
    if field.kind == "bool":          # gothram_exclude: my gothram, not the candidate's
        if not _gothram_exclude_on(prefs):
            return None
        mine = _fold((viewer or {}).get("gothram") or prefs.get("own_gothram"))
        if not mine or not listed:
            return {"key": key, "status": "unknown", "chose": [mine], "listed": listed}
        return {"key": key, "status": "differs" if mine == _fold(listed) else "met",
                "chose": [mine], "listed": listed}
    return None


def _check(key: str, prefs: Dict[str, Any], cand: Dict[str, Any]) -> Optional[str]:
    """Status only ('met' / 'differs' / 'unknown'), or None when not counted."""
    detail = _check_detail(key, prefs, cand)
    return detail["status"] if detail else None


def evaluate_fit(prefs: Dict[str, Any], candidate: Dict[str, Any], *,
                 viewer_religion: Any, viewer: Optional[Dict[str, Any]] = None,
                 confirmed: Iterable[str] = (), must_have: Iterable[str] = (),
                 allow_other_religions: Optional[bool] = None,
                 report_gates: bool = False) -> Dict[str, Any]:
    """Fit of one candidate against one viewer's CONFIRMED choices.

    Religion first: both sides must state it, and only the member's own faith is
    shown unless the member has explicitly asked to see others
    (``show_other_religions``). A cross-faith pair is marked
    ``other_religion`` so the screen can put it in its own labelled section, and
    only the faith-neutral choices are counted for it: one faith's fields are
    never scored against a member of another faith.

    ``report_gates`` is for a label, not for eligibility. With it False (every
    existing caller) a candidate that fails a gate returns before the checks are
    counted, which is right when the answer decides who may be shown. A label needs
    the opposite: "outside your age band" is a difference to print, not a blank, and
    a card that showed nothing for a gated profile would look unassessed. So with it
    True the checks are counted anyway and ``eligible`` still says False. It never
    changes who is eligible - that is the gate's answer either way.
    """
    prefs = prefs if isinstance(prefs, dict) else {}
    candidate = candidate if isinstance(candidate, dict) else {}
    if allow_other_religions is None:
        # One source of truth for the member's religion rule: what they stored.
        allow_other_religions = bool(prefs.get("show_other_religions"))
    out: Dict[str, Any] = {"eligible": False, "reason": "", "hidden_not_listed": [],
                           "stale_community_choices": [], "other_religion": False, "checks": [],
                           "matched": 0, "differs": 0, "unknown": 0, "checked": 0,
                           "pct": None, "show_count": False}
    viewer_class = MODELS.religion_class(viewer_religion)
    candidate_class = MODELS.religion_class(candidate.get("religion"))
    if not viewer_class:
        out["reason"] = "religion"
        return out
    same_faith = viewer_class == candidate_class
    if not same_faith and not (allow_other_religions and candidate_class):
        out["reason"] = "religion"
        return out
    out["other_religion"] = not same_faith
    passes, missing, reason = _gate(prefs, candidate, must_have)
    out["stale_community_choices"] = foreign_community_choices(prefs, viewer_religion)
    # A cross-faith pair is scored on the fields both faiths share, and on
    # nothing else: an unstated faith borrows no faith's rule.
    scoring_faith = viewer_class if same_faith else ""
    conf = set(confirmed)
    if not passes:
        out["hidden_not_listed"] = missing
        out["reason"] = reason
        if report_gates:
            # A label counts every choice the member confirmed, gates included: the
            # member asked three questions and the card should answer three. This
            # decides nothing about eligibility - that answer is already "no" here.
            _count_checks(out, prefs, candidate, viewer, conf, scoring_faith,
                          keys=ALL_KEYS, label=True)
        return out
    out["eligible"] = True
    # A label answers every confirmed choice, gates included, in both directions:
    # a card that counted only the non-gate keys would say "1 of 1" to a member who
    # asked three questions. Eligibility itself is already decided above.
    _count_checks(out, prefs, candidate, viewer, conf, scoring_faith,
                  keys=ALL_KEYS if report_gates else NICE_KEYS, label=report_gates)
    return out


def _label_detail(key: str, prefs: Dict[str, Any], cand: Dict[str, Any],
                  viewer: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """One confirmed choice as a label row.

    ``_check_detail`` reads a range field's candidate value as a height, which is
    right for height and wrong for age, so age is built here from the same band the
    gate uses. Every other key goes through the one comparison function.
    """
    if key == "age":
        lo = _int(prefs.get("age_min")) or 18
        hi = _int(prefs.get("age_max")) or 70
        age = _int(cand.get("age"))
        if not age:
            return {"key": "age", "status": "unknown", "chose": [lo, hi], "listed": ""}
        return {"key": "age", "status": "met" if lo <= age <= hi else "differs",
                "chose": [lo, hi], "listed": str(age)}
    return _check_detail(key, prefs, cand, viewer)


def _count_checks(out: Dict[str, Any], prefs: Dict[str, Any], candidate: Dict[str, Any],
                  viewer: Optional[Dict[str, Any]], conf: set, scoring_faith: str,
                  keys: Tuple[str, ...] = NICE_KEYS, label: bool = False) -> None:
    """Fill ``out`` with the counted checks and the count fields. One loop, so the
    eligible path and the label path cannot count differently."""
    for key in keys:
        if not field_applies(key, scoring_faith):
            continue           # never read, never shown
        if key not in conf:
            continue           # starting values do not count
        detail = _label_detail(key, prefs, candidate, viewer) if label else _check_detail(key, prefs, candidate, viewer)
        if detail is None:
            continue
        out["checks"].append(detail)
        out["checked"] += 1
        if detail["status"] == "met":
            out["matched"] += 1
        elif detail["status"] == "differs":
            out["differs"] += 1
        else:
            out["unknown"] += 1
    # The count the card shows must answer the same questions the card counted:
    # in label mode that includes the gates, so "2 of 3" cannot mean three choices
    # of which only one was answered. The panel path is unchanged.
    out["confirmed_choices"] = _confirmed_choice_count(prefs, conf, scoring_faith, keys=keys)
    out["show_count"] = out["confirmed_choices"] >= MIN_CONFIRMED_FOR_COUNT
    if out["checked"]:
        out["pct"] = (100 * out["matched"]) // out["checked"]


def verdict(user: Dict[str, Any], prefs: Dict[str, Any], candidate: Dict[str, Any]) -> Dict[str, Any]:
    """Eligibility for one member/candidate pair, read from the stored shapes.

    This is the single decision the matches routes ask for, so a route can
    never disagree with Best fit about who is eligible. Gender, bans and blocks
    are not decided here: they are audience rules that belong to the route."""
    user = user if isinstance(user, dict) else {}
    prefs = prefs if isinstance(prefs, dict) else {}
    return evaluate_fit(
        prefs, candidate,
        viewer_religion=user.get("religion"), viewer=user,
        confirmed=prefs.get("confirmed") if isinstance(prefs.get("confirmed"), list) else (),
        must_have=prefs.get("must_have") if isinstance(prefs.get("must_have"), list) else (),
        allow_other_religions=bool(prefs.get("show_other_religions")),
    )


def _confirmed_choice_count(prefs: Dict[str, Any], conf: set, faith: str,
                            keys: Tuple[str, ...] = NICE_KEYS) -> int:
    """How many confirmed choices the MEMBER has (independent of the candidate),
    so the count rule cannot flip per profile."""
    n = 0
    for key in keys:
        if not field_applies(key, faith):
            continue
        if key in conf and _has_choice(key, prefs):
            n += 1
    return n


def has_choice(key: str, prefs: Dict[str, Any]) -> bool:
    """Public name for "does the member have a usable value for this choice".

    Used by the routes that have to tell a saved choice from a stored default: the
    question is the same one the count and the gate already ask, so it is asked in
    one place rather than re-derived per caller.
    """
    return _has_choice(key, prefs)


def _has_choice(key: str, prefs: Dict[str, Any]) -> bool:
    field = BY_KEY.get(key)
    if field is None:
        return False
    if field.kind == "range":
        return bool(_s(prefs.get(key + "_min")) or _s(prefs.get(key + "_max")))
    if field.kind == "single":
        v = _s(prefs.get(key))
        return bool(v) and _fold(v) not in _ANY
    if field.kind == "bool":
        return _gothram_exclude_on(prefs)
    return bool(_values(prefs, key))


def _age_row(prefs: Dict[str, Any], cand: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not (prefs.get("age_min") or prefs.get("age_max")):
        return None
    lo = _int(prefs.get("age_min")) or 18
    hi = _int(prefs.get("age_max")) or 70
    age = _int(cand.get("age"))
    if not age:
        return {"key": "age", "status": "unknown", "chose": [str(lo), str(hi)], "listed": ""}
    return {"key": "age", "status": "met" if lo <= age <= hi else "differs",
            "chose": [str(lo), str(hi)], "listed": str(age)}


def choice_rows(prefs: Dict[str, Any], candidate: Dict[str, Any], *,
                viewer_religion: Any, viewer: Optional[Dict[str, Any]] = None,
                confirmed: Iterable[str] = ()) -> List[Dict[str, Any]]:
    """Every preference the member has actually set, and what it compared with.

    This is the card's explanation, not the score. A member who set a choice must
    see what it compared even when they have not confirmed it (an unconfirmed
    choice is still a saved choice); ``counted`` says whether it moved the rank.
    Gates come first, because community and age are what a Telugu family reads
    first, and a blank value is "not listed", never "does not match".
    """
    prefs = prefs if isinstance(prefs, dict) else {}
    candidate = candidate if isinstance(candidate, dict) else {}
    faith = MODELS.religion_class(viewer_religion)
    conf = set(confirmed)
    rows: List[Dict[str, Any]] = []
    age_row = _age_row(prefs, candidate)
    if age_row:
        rows.append(dict(age_row, counted=False))
    for key in ("castes", "marital_statuses"):
        if not field_applies(key, faith):
            continue
        detail = _check_detail(key, prefs, candidate, viewer)
        if detail:
            rows.append(dict(detail, counted=False))
    for key in NICE_KEYS:
        if not field_applies(key, faith):
            continue
        detail = _check_detail(key, prefs, candidate, viewer)
        if detail:
            rows.append(dict(detail, counted=key in conf))
    return rows


def rank_key(result: Dict[str, Any], candidate: Dict[str, Any]) -> Tuple:
    """Sort key (ascending): own faith first, then matched count, then recency,
    then profile id; with fewer than 3 confirmed choices, newest only. No
    percentage and no completeness. The id is the final tiebreak so the order is
    total: two runs over the same profiles cannot depend on the order the store
    happened to hold them in."""
    joined = _s(candidate.get("created_at") or candidate.get("joined_at"))
    ident = _s(candidate.get("tsap_id"))
    # Own faith first, always: another faith's profile never outranks one of the
    # member's own, however well it scores. That is the section boundary the
    # screen draws, and it is decided here so two clients cannot disagree.
    section = 1 if result.get("other_religion") else 0
    if not result.get("show_count"):
        return (section, 0, _Rev(joined), _Rev(ident))
    # Matched count, then newest, then profile id. No percentage and no
    # completeness: a profile must not outrank another for being longer, and the
    # count already says how many of the member's own choices it met. Below the
    # count threshold nothing is ranked at all - a member who has confirmed
    # fewer than three choices sees newest first rather than a partial judgement.
    # Faith section first: another faith's profile never outranks one of the
    # member's own, however well it matches.
    return (section, -_int(result.get("matched")), _Rev(joined), _Rev(ident))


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
                     viewer_religion: Any, viewer: Optional[Dict[str, Any]] = None,
                     confirmed: Iterable[str] = (), must_have: Iterable[str] = (),
                     best_fit: bool = False, include_hidden: bool = False,
                     allow_other_religions: Optional[bool] = None) -> Dict[str, Any]:
    """Eligible candidates in order, plus the hidden-because-not-listed counts.
    best_fit False (the launch default) keeps newest-first, so nothing changes
    for existing members; best_fit True applies the fit order."""
    rows: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    unlisted_rows: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    hidden: Dict[str, int] = {}
    stale: List[str] = []
    conf = list(confirmed)
    if allow_other_religions is None:
        allow_other_religions = bool(prefs.get("show_other_religions"))
    for c in candidates:
        r = evaluate_fit(prefs, c, viewer_religion=viewer_religion, viewer=viewer,
                         confirmed=conf, must_have=must_have,
                         allow_other_religions=allow_other_religions)
        if r["stale_community_choices"] and not stale:
            stale = list(r["stale_community_choices"])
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
    return {"items": items, "hidden_not_listed": hidden, "stale_community_choices": stale}

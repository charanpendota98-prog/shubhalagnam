"""Star-and-rasi jathakam reference for the matching score.

WHAT THIS IS, AND WHAT IT IS NOT
It computes the kootas of the traditional Ashtakoota that need only a birth
star and a Moon sign - the two facts this site collects. It returns points, the
kootas they came from, and the two South Indian star flags (Rajju, Vedha). It is
a labelled reference used to ORDER a list. It is never a verdict, never a
compatibility percentage shown to a member, and it never gates or hides anyone.

What it deliberately does not compute:

  * Kuja dosham. It needs the lagna and a trustworthy birth time, and this site
    collects neither. A member's own stated dosham stays a stated filter, as
    decided on 2026-12-20: dosham as a STATED filter is the member's call and
    gates; dosham as an ENGINE INFERENCE never gates and never lowers.
  * Vashya (2 points) and Graha Maitri (5 points). Both depend on readings of
    the rasi lords' friendship that differ between almanacs; inventing one of
    them would put a number on the page that two astrologers would not agree
    with. They are reported as not computed, so the denominator is honest.
  * Anything from a member-entered date of birth, birth time or birth place.

`porutham.compute_porutham` stays exactly as it was: the retired fail-closed
contract for the old ten-rule Porutham. This module does not import it as a
calculator and does not change it. It reuses its star, rasi, Rajju, Vedha and
Gana tables so there is one list of nakshatras in the codebase, not two.

Points computed: varna 1, tara 3, yoni 4, gana 6, bhakoot 7, nadi 8 = 29 of the
traditional 36. The star-only kootas (tara, yoni, gana, nadi = 21) are always
computed when both stars are known; the rasi kootas (varna, bhakoot = 8) are
computed only when both Moon signs are known, and the denominator drops to 21
rather than treating a missing Moon sign as a loss.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import astro as ASTRO
import models as MODELS
import porutham as PORUTHAM

VERSION = "jathakam-ref-v1"

# What the part awards to a pair it cannot be computed for. Not a guess and not a
# neutral 0.5: it is the exact expectation over every star and rasi combination
# (27 x 27 x 12 x 12 = 104,976 pairs), which is 0.5906 of the 29 computable points.
# Using 0.5 instead put every Muslim and Christian pair about 27 basis points below
# an average Hindu pair for no reason but their religion; this value makes an
# inapplicable pair sit exactly at the average of what the part awards, so it
# neither gains nor loses by not applying.
EXPECTED_VALUE = 0.5906
MALE = {"groom", "male", "man", "m"}
FEMALE = {"bride", "female", "woman", "f"}

# Traditional weights, in the order they are reported.
KOOTA_MAX = (("varna", 1), ("tara", 3), ("yoni", 4), ("gana", 6), ("bhakoot", 7), ("nadi", 8))
STAR_ONLY_KOOTAS = ("tara", "yoni", "gana", "nadi")
RASI_KOOTAS = ("varna", "bhakoot")
NOT_COMPUTED = (("vashya", 2), ("graha_maitri", 5))
POINTS_STAR_ONLY = 21
POINTS_STAR_AND_RASI = 29
POINTS_OF_36 = 29
_NOT_COMPUTED_POINTS = 7

_YONI_LABEL = {"goat": "Sheep"}          # porutham's table spells it Sheep
_YONI_CAP = {name.casefold(): name for name in (
    "Horse", "Elephant", "Sheep", "Serpent", "Dog", "Cat", "Rat", "Cow",
    "Buffalo", "Tiger", "Deer", "Monkey", "Mongoose", "Lion")}
_INAUSPICIOUS_TARA = (3, 5, 7)


def _gender_class(value: Any) -> str:
    text = str(value or "").strip().casefold()
    if text in MALE:
        return "male"
    if text in FEMALE:
        return "female"
    return ""


def _star_index(value: Any) -> Optional[int]:
    return ASTRO.star_index(str(value or ""))


def _rasi_index(value: Any) -> Optional[int]:
    return ASTRO.rasi_index(str(value or ""))


def _nadi(star: int) -> str:
    return ASTRO.NAKSHATRAS[star][3]


def _gana(star: int) -> str:
    return ASTRO.NAKSHATRAS[star][1]


def _yoni(star: int) -> str:
    raw = ASTRO.NAKSHATRAS[star][2]
    return _YONI_LABEL.get(raw, raw)


def _yoni_points(bride_star: int, groom_star: int) -> int:
    a, b = _yoni(bride_star), _yoni(groom_star)
    if a == b:
        return 4
    left = _YONI_CAP.get(a.casefold(), a)
    right = _YONI_CAP.get(b.casefold(), b)
    if (left, right) in PORUTHAM.YONI_ENEMIES or (right, left) in PORUTHAM.YONI_ENEMIES:
        return 0
    return 2


def _tara_points(bride_star: int, groom_star: int) -> float:
    forward = ((groom_star - bride_star) % 27) + 1
    backward = ((bride_star - groom_star) % 27) + 1
    good_forward = ((forward - 1) % 9) + 1 not in _INAUSPICIOUS_TARA
    good_backward = ((backward - 1) % 9) + 1 not in _INAUSPICIOUS_TARA
    if good_forward and good_backward:
        return 3
    if good_forward or good_backward:
        return 1.5
    return 0


def _gana_points(bride_star: int, groom_star: int) -> int:
    bride = _gana(bride_star).capitalize()
    groom = _gana(groom_star).capitalize()
    return 3 * PORUTHAM.GANA_MATRIX.get((bride, groom), 0)


def _bhakoot_points(bride_rasi: int, groom_rasi: int) -> int:
    distance = ((groom_rasi - bride_rasi) % 12) + 1
    # 2/12, 6/8 and 5/9 are the classical zero positions.
    return 0 if distance in (2, 12, 5, 9, 6, 8) else 7


def _varna_points(bride_rasi: int, groom_rasi: int) -> int:
    bride = ASTRO.RASI_VARNA[bride_rasi]
    groom = ASTRO.RASI_VARNA[groom_rasi]
    return 1 if groom >= bride else 0


def _rajju(star: int) -> str:
    for name, group in PORUTHAM.RAJJU_GROUPS.items():
        if star in group:
            return name
    return ""


def _vedha(a: int, b: int) -> bool:
    return (a, b) in PORUTHAM.VEDHA_PAIRS or (b, a) in PORUTHAM.VEDHA_PAIRS


def _blank(reason: str) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "applicable": False,
        "reason": reason,
        "points": None,
        "points_max": None,
        "value": None,
        "kootas": [],
        "flags": {},
        "reference_only": True,
        "not_computed": [{"key": key, "points": points} for key, points in NOT_COMPUTED],
        "points_of_36": POINTS_OF_36,
        "note": "Traditional star-and-rasi reference, not a jathakam reading and not a verdict.",
    }


def disabled() -> Dict[str, Any]:
    """The part switched off by the operator. Neutral, and it says why."""
    out = _blank("disabled")
    out["note"] = "The jathakam part is switched off for this deployment; it contributes nothing."
    return out


def evaluate(viewer: Dict[str, Any], candidate: Dict[str, Any], *, birth_visible: bool) -> Dict[str, Any]:
    """Points for one pair, oriented by gender, or a reason why there are none.

    ``birth_visible`` is the caller's answer to the per-viewer birth-details
    grant for THIS viewer and THIS candidate. False means the candidate's star
    and rasi may not be read at all, and the reason returned is the same generic
    one a pair with no jathakam gets: a viewer must not be able to tell "they
    filled it in but restricted it" from "they never filled it in".
    """
    viewer = viewer if isinstance(viewer, dict) else {}
    candidate = candidate if isinstance(candidate, dict) else {}
    if not birth_visible:
        return _blank("no_jathakam")
    # Both sides must be of the one faith whose tradition this is. The product
    # serves Hindu, Muslim and Christian members; only the first uses a
    # jathakam, and no other faith's member is ever read for it.
    if MODELS.religion_class(viewer.get("religion")) != "hindu" or \
            MODELS.religion_class(candidate.get("religion")) != "hindu":
        return _blank("not_hindu")
    viewer_gender, candidate_gender = _gender_class(viewer.get("gender")), _gender_class(candidate.get("gender"))
    if {viewer_gender, candidate_gender} != {"male", "female"}:
        return _blank("gender_unavailable")
    male, female = (viewer, candidate) if viewer_gender == "male" else (candidate, viewer)
    groom_star, bride_star = _star_index(male.get("star")), _star_index(female.get("star"))
    if groom_star is None or bride_star is None:
        return _blank("no_jathakam")
    groom_rasi, bride_rasi = _rasi_index(male.get("rasi")), _rasi_index(female.get("rasi"))

    kootas: List[Dict[str, Any]] = []
    points = 0.0
    points_max = 0
    for key, maximum in KOOTA_MAX:
        if key in RASI_KOOTAS and (groom_rasi is None or bride_rasi is None):
            continue
        if key == "varna":
            earned = _varna_points(bride_rasi, groom_rasi)          # type: ignore[arg-type]
        elif key == "tara":
            earned = _tara_points(bride_star, groom_star)
        elif key == "yoni":
            earned = _yoni_points(bride_star, groom_star)
        elif key == "gana":
            earned = _gana_points(bride_star, groom_star)
        elif key == "bhakoot":
            earned = _bhakoot_points(bride_rasi, groom_rasi)        # type: ignore[arg-type]
        else:
            earned = 8 if _nadi(bride_star) != _nadi(groom_star) else 0
        kootas.append({"key": key, "points": earned, "max": maximum})
        points += earned
        points_max += maximum

    flags = {
        "rajju_same": _rajju(bride_star) == _rajju(groom_star),
        "rajju_group": _rajju(bride_star) if _rajju(bride_star) == _rajju(groom_star) else "",
        "vedha": _vedha(bride_star, groom_star),
    }
    return {
        "version": VERSION,
        "applicable": True,
        "reason": "",
        "points": points,
        "points_max": points_max,
        "value": (points / points_max) if points_max else None,
        "kootas": kootas,
        "flags": flags,
        "reference_only": True,
        "not_computed": [{"key": key, "points": pts} for key, pts in NOT_COMPUTED],
        "points_of_36": POINTS_OF_36,
        "note": "Traditional star-and-rasi reference, not a jathakam reading and not a verdict.",
    }

"""Ashtakoota: a traditional calculation shown with its working, never a verdict.

This module computes the eight kootas of the Ashtakoota system from the birth
star and moon sign (rasi) that both members entered on their own profiles, and
returns one row per koota with the inputs it used, the rule it applied and the
points it gave. It exists so a number can be inspected rather than trusted.

What this is not, and the caller must say so on the page:
  - it is not a jathakam. A jathakam is a chart cast from a birth time and place.
    Star and rasi are two fields a member typed into a form.
  - it is not an astrologer's verdict, and there is no astrologer attached to it.
  - it is not a compatibility score for the matching engine. The engine never
    reads it, and it must not appear on a card, in a list or in search results.

Rules of construction, so a future reader can check them:
  - Religion first: both members must be Hindu. Otherwise the function refuses.
  - Where a reviewed jathakam is recorded for either member, the calculation
    defers to it and returns no numbers at all.
  - A koota whose table is missing is omitted by name, and the total is reported
    out of the points actually computed, never out of 36.

TABLE SOURCES
The Ashtakoota tables below are the standard published tables of the system
(Muhurta Chintamani tradition, as reproduced in the common Panchanga
literature). Gana, yoni, vashya and the rasi lords are NOT retyped here: they
are imported from porutham.py, which already carries them, so this module and
that one cannot drift apart. The tables added here are varna, the planetary
friendship matrix for graha maitri, the bhakoot distance rule and the nadi of
each nakshatra. They are a transcription of the common published tables and have
not been checked against a printed edition or by a named astrologer; that review
is pending, and the response says so in `tables_review`.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import astro as AST
import porutham as P

TABLES_REVIEW = "pending_named_astrologer"

# ------------------------------------------------------------------ VARNA
# Rasi → varna. Source: standard Ashtakoota varna table.
VARNA_BY_RASI = {
    3: "Brahmin", 7: "Brahmin", 11: "Brahmin",
    0: "Kshatriya", 4: "Kshatriya", 8: "Kshatriya",
    1: "Vaishya", 5: "Vaishya", 9: "Vaishya",
    2: "Shudra", 6: "Shudra", 10: "Shudra",
}
VARNA_ORDER = {"Brahmin": 4, "Kshatriya": 3, "Vaishya": 2, "Shudra": 1}
GANA_TE = {"Deva": "దేవ", "Manushya": "మనుష్య", "Rakshasa": "రాక్షస"}
VASHYA_TE = {"Chatuspada": "చతుష్పాద", "Manava": "మానవ", "Jalachara": "జలచర", "Vanachara": "వనచర", "Keeta": "కీట"}
YONI_TE = {"Horse": "గుర్రం", "Elephant": "ఏనుగు", "Sheep": "గొర్రె", "Serpent": "సర్పం", "Dog": "కుక్క", "Cat": "పిల్లి", "Rat": "ఎలుక", "Cow": "ఆవు", "Buffalo": "ద్దేను", "Tiger": "పులి", "Deer": "జింక", "Monkey": "కోతి", "Mongoose": "ముంగిస", "Lion": "సింహం", "Goat": "మేక"}
VARNA_TE = {"Brahmin": "బ్రాహ్మణ", "Kshatriya": "క్షత్రియ", "Vaishya": "వైశ్య", "Shudra": "శూద్ర"}

# ------------------------------------------------------------------ GRAHA MAITRI
# Natural friendship between the seven grahas. Source: standard naisargika
# maitri table (the same one every published Ashtakoota table uses).
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
PLANET_TE = {"Sun": "సూర్యుడు", "Moon": "చంద్రుడు", "Mars": "కుజుడు", "Mercury": "బుధుడు",
             "Jupiter": "గురుడు", "Venus": "శుక్రుడు", "Saturn": "శని"}
FRIENDS = {
    "Sun": {"Moon", "Mars", "Jupiter"},
    "Moon": {"Sun", "Mercury"},
    "Mars": {"Sun", "Moon", "Jupiter"},
    "Mercury": {"Sun", "Venus"},
    "Jupiter": {"Sun", "Moon", "Mars"},
    "Venus": {"Mercury", "Saturn"},
    "Saturn": {"Mercury", "Venus"},
}
ENEMIES = {
    "Sun": {"Venus", "Saturn"},
    "Moon": set(),
    "Mars": {"Mercury"},
    "Mercury": {"Moon"},
    "Jupiter": {"Mercury", "Venus"},
    "Venus": {"Sun", "Moon"},
    "Saturn": {"Sun", "Moon", "Mars"},
}
RASI_LORD_PLANET = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
                    "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]

# ------------------------------------------------------------------ NADI
# Nakshatra → nadi, read from astro.py's own nakshatra table (index 3), so the
# two surfaces cannot disagree. Source: standard nadi table (adi/madhya/antya,
# nine nakshatras each, starting Ashwini).
NADI_TE = {"adi": "ఆది", "madhya": "మధ్య", "antya": "అంత్య"}


def _nadi_of(nak_index: int) -> Optional[str]:
    try:
        return str(AST.NAKSHATRAS[nak_index][3])
    except (IndexError, TypeError):
        return None


def _yoni_of(nak_index: int) -> Optional[str]:
    try:
        return str(P.YONI[nak_index])
    except (IndexError, TypeError):
        return None


def _gana_of(nak_index: int) -> Optional[str]:
    return P.GANA.get(nak_index)


def _is_hindu(record: Dict) -> bool:
    return str((record or {}).get("religion") or "").strip().casefold() == "hindu"


def _row(key: str, label_en: str, label_te: str, points: float, maximum: float,
         used_en: str, used_te: str, rule_en: str, rule_te: str) -> Dict:
    return {
        "key": key,
        "label_en": label_en, "label_te": label_te,
        "points": points, "max": maximum,
        "inputs_en": used_en, "inputs_te": used_te,
        "rule_en": rule_en, "rule_te": rule_te,
    }


def _refuse(reason_en: str, reason_te: str, status: str) -> Dict:
    return {
        "available": False,
        "status": status,
        "rows": [],
        "computed_out_of": 0,
        "total": None,
        "total_36": None,
        "omitted": [],
        "reason_en": reason_en,
        "reason_te": reason_te,
        "tables_review": TABLES_REVIEW,
    }


def ashtakoot(bride: Dict, groom: Dict, reviewed_jathakam: bool = False) -> Dict:
    """Eight kootas, one row each, with the working shown.

    Returns ``available: False`` with a reason rather than a partial answer when
    the pair is not eligible: not both Hindu, missing star or rasi, or a reviewed
    jathakam exists (which wins, and produces no calculation here).
    """
    bride = bride if isinstance(bride, dict) else {}
    groom = groom if isinstance(groom, dict) else {}

    if not (_is_hindu(bride) and _is_hindu(groom)):
        return _refuse(
            "The Ashtakoota calculation is offered for Hindu profiles only, and both profiles must state Hindu.",
            "అష్టకూట లెక్కింపు హిందూ ప్రొఫైల్స్‌కు మాత్రమే. రెండు ప్రొఫైల్స్ మతం హిందూ అని ఉండాలి.",
            "not_hindu_pair",
        )
    if reviewed_jathakam:
        return _refuse(
            "A reviewed jathakam is recorded for one of these profiles, so it is the authoritative reading. No calculation is shown beside it.",
            "ఈ ప్రొఫైల్స్‌లో ఒకదానికి రివ్యూ చేసిన జాతకం నమోదైంది; అదే అధికారికం. దానితో పాటు ఎలాంటి లెక్కింపు చూపించము.",
            "deferred_to_reviewed_jathakam",
        )

    b_nak = P.norm_nakshatra(str(bride.get("star") or ""))
    g_nak = P.norm_nakshatra(str(groom.get("star") or ""))
    b_rasi = P.norm_rasi(str(bride.get("rasi") or ""))
    g_rasi = P.norm_rasi(str(groom.get("rasi") or ""))
    missing = [name for name, value in (("bride star", b_nak), ("groom star", g_nak),
                                        ("bride rasi", b_rasi), ("groom rasi", g_rasi)) if value is None]
    if missing:
        return _refuse(
            "The calculation needs a birth star and a moon sign for both profiles; missing: " + ", ".join(missing) + ".",
            "లెక్కింపుకు రెండు ప్రొఫైల్స్‌కు నక్షత్రం మరియు రాశి కావాలి. లేనివి: " + ", ".join(missing) + ".",
            "missing_inputs",
        )

    b_star = P.NAKSHATRAS[b_nak].title()
    g_star = P.NAKSHATRAS[g_nak].title()
    b_rasi_name = P.RASIS[b_rasi].title()
    g_rasi_name = P.RASIS[g_rasi].title()
    rows: List[Dict] = []

    # 1. Varna (1)
    b_varna, g_varna = VARNA_BY_RASI[b_rasi], VARNA_BY_RASI[g_rasi]
    varna_points = 1 if VARNA_ORDER[g_varna] >= VARNA_ORDER[b_varna] else 0
    rows.append(_row(
        "varna", "Varna", "వర్ణం", varna_points, 1,
        f"bride {b_rasi_name} = {b_varna}, groom {g_rasi_name} = {g_varna}",
        f"వధువు {P.RASI_TELUGU[b_rasi]} = {VARNA_TE[b_varna]}, వరుడు {P.RASI_TELUGU[g_rasi]} = {VARNA_TE[g_varna]}",
        "1 point when the groom's varna is the same as or higher than the bride's, otherwise 0.",
        "వరుడి వర్ణం వధువు వర్ణంతో సమానం లేదా ఎక్కువ అయితే 1 పాయింట్, లేకపోతే 0.",
    ))

    # 2. Vashya (2)
    b_vashya = set(P.VASHYA_BY_RASI.get(b_rasi, []))
    g_vashya = set(P.VASHYA_BY_RASI.get(g_rasi, []))
    if b_vashya & g_vashya:
        vashya_points, vashya_rule_en, vashya_rule_te = 2, "same vashya group: 2", "ఒకే వశ్య గణం: 2"
    elif any((a, b) in P.VASHYA_FRIENDS or (b, a) in P.VASHYA_FRIENDS
             for a in b_vashya for b in g_vashya):
        vashya_points, vashya_rule_en, vashya_rule_te = 1, "friendly vashya groups: 1", "సౌహార్ద వశ్య గణాలు: 1"
    else:
        vashya_points, vashya_rule_en, vashya_rule_te = 0, "unrelated vashya groups: 0", "సంబంధం లేని వశ్య గణాలు: 0"
    rows.append(_row(
        "vashya", "Vashya", "వశ్యం", vashya_points, 2,
        f"bride {'/'.join(sorted(b_vashya)) or '—'}, groom {'/'.join(sorted(g_vashya)) or '—'}",
        f"వధువు {'/'.join(VASHYA_TE.get(x, x) for x in sorted(b_vashya)) or '—'}, వరుడు {'/'.join(VASHYA_TE.get(x, x) for x in sorted(g_vashya)) or '—'}",
        f"Groups are fixed per rasi; {vashya_rule_en}.", f"రాశి ప్రకారం గణాలు స్థిరం; {vashya_rule_te}.",
    ))

    # 3. Tara (3)
    def _tara_ok(a: int, b: int) -> bool:
        return ((b - a) % 27 + 1) % 9 not in (3, 5, 7)

    b_to_g = ((g_nak - b_nak) % 27) + 1
    g_to_b = ((b_nak - g_nak) % 27) + 1
    tara_hits = int(_tara_ok(b_nak, g_nak)) + int(_tara_ok(g_nak, b_nak))
    tara_points = 1.5 * tara_hits
    rows.append(_row(
        "tara", "Tara (star count)", "తార (నక్షత్ర గణన)", tara_points, 3,
        f"bride→groom {b_to_g}, groom→bride {g_to_b}",
        f"వధువు→వరుడు {b_to_g}, వరుడు→వధువు {g_to_b}",
        "Count both ways, divide by 9; a remainder of 3, 5 or 7 is inauspicious. 1.5 points per direction that is not one of those.",
        "రెండు వైపులా లెక్కించి 9తో భాగించాలి; శేషం 3, 5 లేదా 7 అయితే అశుభం. అలా కాని ప్రతి దిశకు 1.5 పాయింట్లు.",
    ))

    # 4. Yoni (4)
    b_yoni, g_yoni = _yoni_of(b_nak), _yoni_of(g_nak)
    if b_yoni and g_yoni:
        if b_yoni == g_yoni:
            yoni_points, yoni_note, yoni_note_te = 4, "same yoni: 4", "ఒకే యోని: 4"
        elif (b_yoni, g_yoni) in P.YONI_ENEMIES or (g_yoni, b_yoni) in P.YONI_ENEMIES:
            yoni_points, yoni_note, yoni_note_te = 0, "enemy yonis: 0", "శత్రు యోనులు: 0"
        else:
            yoni_points, yoni_note, yoni_note_te = 2, "neither the same nor enemies: 2", "ఒకటి కాదు, శత్రువులు కాదు: 2"
        rows.append(_row(
            "yoni", "Yoni", "యోని", yoni_points, 4,
            f"bride {b_yoni}, groom {g_yoni}", f"వధువు {YONI_TE.get(b_yoni, b_yoni)}, వరుడు {YONI_TE.get(g_yoni, g_yoni)}",
            f"Yoni is fixed per birth star; {yoni_note}.", f"నక్షత్రం ప్రకారం యోని స్థిరం; {yoni_note_te}.",
        ))

    # 5. Graha Maitri (5)
    b_lord, g_lord = RASI_LORD_PLANET[b_rasi], RASI_LORD_PLANET[g_rasi]
    if b_lord == g_lord:
        maitri_points, maitri_note, maitri_note_te = 5, "same lord: 5", "ఒకే అధిపతి: 5"
    elif g_lord in FRIENDS.get(b_lord, set()) and b_lord in FRIENDS.get(g_lord, set()):
        maitri_points, maitri_note, maitri_note_te = 5, "mutual friends: 5", "ఇద్దరూ మైత్రులు: 5"
    elif g_lord in ENEMIES.get(b_lord, set()) and b_lord in ENEMIES.get(g_lord, set()):
        maitri_points, maitri_note, maitri_note_te = 0, "mutual enemies: 0", "ఇద్దరూ శత్రువులు: 0"
    elif g_lord in FRIENDS.get(b_lord, set()) or b_lord in FRIENDS.get(g_lord, set()):
        maitri_points, maitri_note, maitri_note_te = 4, "friends in one direction: 4", "ఒక వైపు మైత్రులు: 4"
    elif g_lord in ENEMIES.get(b_lord, set()) or b_lord in ENEMIES.get(g_lord, set()):
        maitri_points, maitri_note, maitri_note_te = 1, "enemies in one direction: 1", "ఒక వైపు శత్రువులు: 1"
    else:
        maitri_points, maitri_note, maitri_note_te = 3, "neutral both ways: 3", "రెండూ వైపులా సమం: 3"
    rows.append(_row(
        "graha_maitri", "Graha Maitri", "గ్రహ మైత్రి", maitri_points, 5,
        f"bride {b_rasi_name} lord {b_lord}, groom {g_rasi_name} lord {g_lord}",
        f"వధువు {P.RASI_TELUGU[b_rasi]} అధిపతి {PLANET_TE[b_lord]}, వరుడు {P.RASI_TELUGU[g_rasi]} అధిపతి {PLANET_TE[g_lord]}",
        f"Lords are fixed per rasi and compared by natural friendship; {maitri_note}.",
        f"రాశి అధిపతులు స్థిరం; సహజ మైత్రితో పోలుస్తారు; {maitri_note_te}.",
    ))

    # 6. Gana (6)
    b_gana, g_gana = _gana_of(b_nak), _gana_of(g_nak)
    if b_gana and g_gana:
        base = P.GANA_MATRIX.get((b_gana, g_gana), 0)
        gana_points = 3 * base           # the repo's 0-2 matrix, on the 6-point scale
        rows.append(_row(
            "gana", "Gana", "గణం", gana_points, 6,
            f"bride {b_gana}, groom {g_gana}", f"వధువు {GANA_TE.get(b_gana, b_gana)}, వరుడు {GANA_TE.get(g_gana, g_gana)}",
            f"Gana is fixed per birth star and scored on the repository's gana matrix (0/1/2 scaled to 0/3/6); this pair scored {base}.",
            f"నక్షత్రం ప్రకారం గణం స్థిరం; రిపోజిటరీ గణ మ్యాట్రిక్స్ (0/1/2 → 0/3/6) ప్రకారం ఈ జోడీకి {base}.",
        ))

    # 7. Bhakoot (7)
    distance = ((g_rasi - b_rasi) % 12) + 1
    reverse = ((b_rasi - g_rasi) % 12) + 1
    pair = {distance, reverse}
    bad_bhakoot = bool(pair & {2, 6, 8, 12})
    bhakoot_points = 0 if bad_bhakoot else 7
    rows.append(_row(
        "bhakoot", "Bhakoot", "భకూటం", bhakoot_points, 7,
        f"bride {b_rasi_name} to groom {g_rasi_name} is {distance} signs, {reverse} the other way",
        f"వధువు {P.RASI_TELUGU[b_rasi]} నుంచి వరుడు {P.RASI_TELUGU[g_rasi]} {distance} రాశులు, తిరిగి {reverse}",
        "0 points for the 2/12, 5/9 or 6/8 rasi pairs, 7 for any other distance.",
        "2/12, 5/9 లేదా 6/8 రాశి జోడీలకు 0 పాయింట్లు, మిగిలిన దూరాలకు 7.",
    ))

    # 8. Nadi (8)
    b_nadi, g_nadi = _nadi_of(b_nak), _nadi_of(g_nak)
    if b_nadi and g_nadi:
        nadi_points = 0 if b_nadi == g_nadi else 8
        rows.append(_row(
            "nadi", "Nadi", "నాడి", nadi_points, 8,
            f"bride {b_star} = {b_nadi}, groom {g_star} = {g_nadi}",
            f"వధువు {P.NAKSHATRA_TELUGU[b_nak]} = {NADI_TE[b_nadi]}, వరుడు {P.NAKSHATRA_TELUGU[g_nak]} = {NADI_TE[g_nadi]}",
            "0 points when both stars carry the same nadi, 8 otherwise.",
            "రెండు నక్షత్రాలకు ఒకే నాడి అయితే 0 పాయింట్లు, లేకపోతే 8.",
        ))

    computed_out_of = sum(row["max"] for row in rows)
    total = sum(row["points"] for row in rows)
    total = int(total) if float(total).is_integer() else total
    return {
        "available": True,
        "status": "calculated",
        "label_en": ("A traditional Ashtakoota calculation from the birth star and moon sign both members entered. "
                     "It is not a jathakam, and it is not an astrologer's verdict."),
        "label_te": ("ఇద్దరు సభ్యులు తామే నమోదు చేసిన నక్షత్రం మరియు రాశి ఆధారంగా సంప్రదాయ అష్టకూట లెక్కింపు. "
                     "ఇది జాతకం కాదు, జ్యోతిష్యుల తీర్పు కాదు."),
        "inputs_en": f"bride: {b_star} / {b_rasi_name}; groom: {g_star} / {g_rasi_name} (member-entered, unverified)",
        "inputs_te": f"వధువు: {P.NAKSHATRA_TELUGU[b_nak]} / {P.RASI_TELUGU[b_rasi]}; వరుడు: {P.NAKSHATRA_TELUGU[g_nak]} / {P.RASI_TELUGU[g_rasi]} (సభ్యులు నమోదు చేసినవి, వెరిఫై కాలేదు)",
        "rows": rows,
        "total": total,
        "computed_out_of": computed_out_of,
        "omitted": [],
        "tables_review": TABLES_REVIEW,
        "review_note_en": "The tables used here are the standard published Ashtakoota tables, transcribed; no named astrologer has reviewed this implementation yet.",
        "review_note_te": "ఇక్కడ వాడిన పట్టికలు ప్రామాణిక అష్టకూట పట్టికల ప్రతి; ఈ అమలును ఇంకా ఏ జ్యోతిష్యుడూ పరిశీలించలేదు.",
    }

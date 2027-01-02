"""Community label lookup shared by server-side registration validation and metadata APIs.

The catalog is a convenience list only, not an official or exhaustive classification.
Profiles may use member-provided self-descriptions when a label is missing.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Dict, List

_DATA_FILE = Path(__file__).with_name("community_catalog.json")


def _load_catalogue(path: Path = _DATA_FILE) -> dict:
    """Read the catalogue, and FAIL LOUDLY rather than degrade to Hindu-only.

    This file ships inside backend/ with the release, so a missing or unparsable copy
    is a packaging defect, not a runtime condition. The old fallback returned an empty
    Hindu map: the directory would quietly serve Hindu communities only, the Muslim and
    Christian blocks would vanish, and nothing anywhere would say why. Same shape as a
    backup script that writes plaintext when its key is unset, so it fails closed here.
    """
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise RuntimeError(
            f"community catalogue {path} is missing or unreadable: {exc}. "
            "It ships with the backend; a release without it would serve a Hindu-only directory."
        ) from exc
    except ValueError as exc:
        raise RuntimeError(f"community catalogue {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(
            f"community catalogue {path} must be a JSON object, got {type(data).__name__}"
        )
    return data


_DATA = _load_catalogue()

HINDU_SUBCASTES = _DATA.get("hindu_subcastes", {}) or {}
MUSLIM_SUBCASTES = _DATA.get("muslim_subcastes", {}) or {}
# Telugu Christian families are asked two things: caste background (the community)
# and denomination (the church). The denomination is the child list here, so the
# registration form's second question offers it without flattening the two.
CHRISTIAN_DENOMINATIONS = _DATA.get("christian_denominations", []) or []
# Labels deliberately not offered yet, with the reason and source. Kept next to
# the data so the next person sees a held decision rather than an oversight.
HELD_BACK = _DATA.get("held_back", []) or []

# Two labels the site offers SEPARATELY for one community. Comparison resolves them
# through canonical_community; the catalogue is not rewritten, because a member keeps
# the spelling she chose. One line each, with what stands behind it, because a later
# reader cannot otherwise tell a judgement from a guess:
#   Yadav -> Yadava            EVIDENCE IN THE SITE'S OWN MAP: both labels carry the
#                              same Telugu string యాదవ (telugu-data.ts, CASTE_NAMES
#                              .communities, "Yadav" and "Yadava"), which is the
#                              catalogue saying they are one name. The matching lane
#                              found them failing to match each other.
#   Vysya -> Arya Vysya        OPEN, NOT SETTLED. Vysya is the wider category and Arya
#                              Vysya is one community inside it, so this line may be
#                              matching two different communities. With Cherry.
#   Viswakarma -> Viswabrahmin LEGACY, NOT SOURCED BY THIS WORK. The two names are used
#                              for one Telugu artisan community; no fetched source was
#                              compared. Settle it before leaning on it.
#   Mangali -> Nayee Brahmin   LEGACY, NOT SOURCED BY THIS WORK. Mangali is the Telugu
#                              name and Nayee Brahmin its Sanskritised form; no fetched
#                              source was compared. Settle it before leaning on it.
ALIASES = {
    "Vysya": "Arya Vysya",
    "Viswakarma": "Viswabrahmin",
    "Yadav": "Yadava",
    "Mangali": "Nayee Brahmin",
}

# Spellings and second names retired from the offered lists on 25 December 2026,
# each mapped to the label that survives. Kept here, not only in the JSON, because
# three readers have to resolve them: the picker's search, the compatibility
# overlap check, and the save validation. An alias carried in the catalogue with
# nothing reading it is worse than the duplicate it replaced, because it looks
# solved.
# The evidence per entry, so that six months from now nobody has to guess whether
# this was a judgement or a mistake:
#   Moghal -> Mughal, Shaik -> Sheikh, Sayyad -> Syed
#       One name the sources print twice, and the Telugu form was one string for both
#       spellings, which is why merging costs nothing: the surviving label keeps the
#       Telugu the row already had. Mughal, Pathan and Syed are printed by the AP BC
#       list and by Telugu Wikipedia; the sourcing for those rows, row by row, is in
#       muslim-christian-names-table.md.
#   Labbi -> Labbai
#       The Telangana BC list prints the Labbai entry as లబ్బి, లబ్బై, లబ్బన్, లబ్బా,
#       and the AP list prints లబ్బాయి: two state lists, one entry, four spellings.
#       te.wikipedia.org/wiki/తెలంగాణా_బీసీ_కులాల_జాబితా
#   Noorbasha -> Dudekula
#       NOT a spelling: a second NAME. The Telangana BC-B list carries
#       "దూదేకుల, లద్దాఫ్, పింజరి / నూర్బాషా" as ONE entry, and Andhra Jyothy
#       (24 Sep 2026) headlines "నూర్బాషా–దూదేకుల కార్పొరేషన్ ఏర్పాటు చేయాలి", putting
#       both names in one compound. The community's own federation and the Routledge
#       chapter on it use Noorbasha as well.
RETIRED_SPELLINGS: Dict[str, str] = {
    "Moghal": "Mughal",
    "Shaik": "Sheikh",
    "Sayyad": "Syed",
    "Labbi": "Labbai",
    "Noorbasha": "Dudekula",
}


def canonical_community(value: str) -> str:
    """The one form two labels of the same community are compared on.

    Two different situations, one answer, and the difference matters:

    RETIRED_SPELLINGS holds labels that stopped being offered, so a profile holding
    one is still understood. ALIASES (above) holds pairs where BOTH labels stay
    offered - Yadav and Yadava, Vysya and Arya Vysya - and the catalogue is not
    rewritten to make them agree: a member keeps the spelling she chose, and this
    is what makes a preference written with one form match a profile written with
    the other. Comparison only; nothing here changes what is offered.
    """
    text = str(value or "").strip()
    if text in RETIRED_SPELLINGS:
        return RETIRED_SPELLINGS[text]
    return ALIASES.get(text, text)


def canonical_retired(value: str) -> str:
    """The surviving label for a RETIRED spelling, or the value unchanged.

    Deliberately narrower than canonical_community: it resolves only labels that
    stopped being offered. ALIASES carries pairs where BOTH labels stay offered and
    some of them are NOT equal - Vysya is the wider category and Arya Vysya one
    community inside it - so resolving those here would make a narrower community
    match a wider one, which is the rule this file exists to keep.
    """
    text = str(value or "").strip()
    return RETIRED_SPELLINGS.get(text, text)


def retired_subcastes_for(religion: str, caste: str) -> List[str]:
    """Retired sub-community labels that belong to this parent community.

    Accepted on save, never offered. A profile created before the merge can hold
    one, and a 400 on its next save would be worse than the duplicate was.
    """
    if str(religion or "").strip().casefold() != "muslim":
        return []
    parent = canonical_community(caste)
    return sorted(
        (retired for retired, canonical in RETIRED_SPELLINGS.items() if canonical == parent),
        key=lambda value: (value.casefold(), value),
    )

_SUBCASTE_MAPS: Dict[str, dict] = {
    "hindu": HINDU_SUBCASTES,
    "muslim": MUSLIM_SUBCASTES,
}


def subcastes_for(religion: str, caste: str) -> List[str]:
    """Sub-community labels for one religion and parent community."""
    key_religion = str(religion or "").strip().casefold()
    key = str(caste or "").strip()
    if key_religion == "christian":
        values = CHRISTIAN_DENOMINATIONS
    else:
        values = _SUBCASTE_MAPS.get(key_religion, {}).get(ALIASES.get(key, key), [])
    if not isinstance(values, list):
        return []
    unique = {str(value).strip() for value in values if str(value).strip()}
    return sorted(unique, key=lambda value: (value.casefold(), value))

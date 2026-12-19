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

ALIASES = {
    "Vysya": "Arya Vysya",
    "Viswakarma": "Viswabrahmin",
    "Yadav": "Yadava",
    "Mangali": "Nayee Brahmin",
}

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

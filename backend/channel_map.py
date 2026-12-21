"""Community to Telegram destination map, kept as data rather than code.

``channels_config.CHANNELS`` says which communities and categories exist. This
module says which Telegram channel each one posts into, and what to do when a
community has no channel of its own. It reads one JSON file so that filling in a
chat id, or pointing a community at a fallback channel, is an edit an operator
can make without touching Python.

File: ``backend/community_channels.json``
(override with ``MANA_VIVAHA_COMMUNITY_CHANNEL_MAP_FILE``)

    {
      "version": "community-channels-v1",
      "communities": {
        "c_reddy_bride": {"chat_id": "", "fallback": ""},
        ...
      },
      "defaults": {"fallback": ""}
    }

Rules, all fail-closed:
  * An empty ``chat_id`` means "no channel for this community yet". Nothing is
    posted for it.
  * ``fallback`` names another registry key that receives the post when this
    community has no channel of its own. It is used only when an operator wrote
    it down; a similar-sounding community is never inferred.
  * A malformed chat id is treated as absent. It is never guessed or repaired.
  * ``defaults.fallback`` is the last resort, used only when it is written down
    and only for a community with no channel and no fallback of its own.
"""
from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PATH = os.path.join(BASE_DIR, "community_channels.json")
MAP_VERSION = "community-channels-v1"

_CACHE: Optional[dict] = None
_CACHE_PATH = ""


def path() -> str:
    return os.environ.get("MANA_VIVAHA_COMMUNITY_CHANNEL_MAP_FILE", DEFAULT_PATH)


def _empty() -> dict:
    return {"version": MAP_VERSION, "communities": {}, "defaults": {}}


def load() -> dict:
    """Read the map once per process; a missing or broken file maps nothing."""
    global _CACHE, _CACHE_PATH
    target = path()
    if _CACHE is not None and _CACHE_PATH == target:
        return _CACHE
    payload = _empty()
    try:
        with open(target, encoding="utf-8") as handle:
            raw = json.load(handle) or {}
    except (OSError, ValueError):
        raw = {}
    if isinstance(raw, dict):
        communities = raw.get("communities")
        defaults = raw.get("defaults")
        payload = {
            "version": str(raw.get("version") or MAP_VERSION),
            "communities": communities if isinstance(communities, dict) else {},
            "defaults": defaults if isinstance(defaults, dict) else {},
        }
    _CACHE, _CACHE_PATH = payload, target
    return _CACHE


def reload() -> dict:
    global _CACHE, _CACHE_PATH
    _CACHE, _CACHE_PATH = None, ""
    return load()


def _normalize(value: object) -> str:
    """One validated Telegram username or -100… channel id, or an empty string."""
    try:
        from channels_config import _normalize_telegram_destination
    except Exception:  # pragma: no cover - only reachable if the registry cannot import
        return ""
    return _normalize_telegram_destination(value)


def _row(key: object) -> dict:
    entry = load()["communities"].get(str(key or "").strip())
    return entry if isinstance(entry, dict) else {}


def chat_id_for(key: object) -> str:
    """The chat id the operator wrote for this community, or ''."""
    return _normalize(_row(key).get("chat_id"))


def fallback_for(key: object) -> str:
    """The fallback community key the operator wrote, or '' when none is declared."""
    value = str(_row(key).get("fallback") or "").strip()
    return value


def resolve(key: object) -> dict:
    """Where a post for this community would go, and why.

    ``via`` is "direct" for the community's own channel, "fallback" when the
    operator pointed it at another configured channel, and "none" when nothing
    is configured. "none" never turns into a guessed destination.
    """
    name = str(key or "").strip()
    direct = chat_id_for(name)
    if direct:
        return {"key": name, "destination": direct, "via": "direct", "fallback_key": "", "reason": "configured"}
    chain: List[str] = []
    declared = fallback_for(name)
    if declared:
        chain.append(declared)
    default = str(load()["defaults"].get("fallback") or "").strip()
    if default and default not in chain:
        chain.append(default)
    for candidate in chain:
        destination = chat_id_for(candidate)
        if destination:
            return {"key": name, "destination": destination, "via": "fallback",
                    "fallback_key": candidate, "reason": "declared_fallback"}
    if chain:
        return {"key": name, "destination": "", "via": "none", "fallback_key": chain[0],
                "reason": "fallback_not_configured"}
    return {"key": name, "destination": "", "via": "none", "fallback_key": "",
            "reason": "no_channel_for_community"}


def status() -> Dict[str, object]:
    """Operator view: how much of the map is actually filled in."""
    data = load()
    rows = data["communities"]
    with_chat = [key for key in rows if chat_id_for(key)]
    with_fallback = [key for key in rows if fallback_for(key)]
    return {
        "version": data["version"],
        "communities_listed": len(rows),
        "communities_with_chat_id": len(with_chat),
        "communities_with_fallback": len(with_fallback),
        "default_fallback": str(data["defaults"].get("fallback") or ""),
        "external_status_checked": False,
    }

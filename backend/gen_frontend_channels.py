"""
Registry → frontend/src/lib/channels.ts  (auto-generate, no drift)
Run: python gen_frontend_channels.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from channels_config import CHANNELS, channel_links, is_public_channel, public_channel_stats, SITE  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "frontend", "src", "lib", "channels.ts")

TIER_LABEL = {
    "L0_OFFICIAL": ("Official Hub", "", "Announcements and service information"),
    "L1_REGION": ("Regions", "ప్రాంతాలు", "Telangana, Andhra Pradesh and NRI directory entries"),
    "L2_RELIGION": ("Community", "మతం / సమాజం", "Religion and community directory entries"),
    "L3_CASTE": ("Community-wise", "సమాజాల వారీగా", "Selected community directory entries"),
    "L4_SPECIAL": ("Special", "", "Additional member-submitted profile categories"),
}

# The registry names and descriptions are written for Telegram channel titles and carry emoji.
# The website shows no emoji, so the strip happens here, at the boundary: the registry and the
# Telegram copy keep their glyphs, and any future regeneration of this file stays clean.
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")


def _plain(text: str) -> str:
    return " ".join(_EMOJI.sub("", str(text or "")).split())
TIER_ORDER = ["L0_OFFICIAL", "L1_REGION", "L2_RELIGION", "L3_CASTE", "L4_SPECIAL"]


def main():
    rows = []
    for key, ch in CHANNELS.items():
        if not is_public_channel(key):
            continue
        links = channel_links(key)
        rows.append({
            "key": key,
            "tier": ch["tier"],
            "name": _plain(ch["name"]),
            "username": ("@" + ch["username"]) if ch.get("username") else "",
            "link": str(links.get("telegram", "") or ""),
            # No bot deep-link contract is configured; keep this distinct from the public invite URL.
            "deepLink": "",
            "whatsappLink": str(links.get("whatsapp", "") or ""),
            "desc": _plain(" ".join(ch["desc"].split()).split(" Register FREE:")[0]),
            "hashtags": ch.get("hashtags", []),
            "wave": ch.get("wave", 4),
            "routingEligible": bool(ch.get("live") and ch.get("routing_destination")),
            "externalStatusChecked": False,
        })
    # Hindu-only registration: caste channels plus caste-no-bar/open.
    caste_options = [c.get("route", {}).get("caste") for c in CHANNELS.values()
                     if c["tier"] == "L3_CASTE" and isinstance(c.get("route"), dict)]
    caste_options = [c for c in caste_options if c]
    caste_options = sorted(set(caste_options + ["Open"]), key=lambda value: (value.casefold(), value))

    tiers = [{"key": t, "label": TIER_LABEL[t][0], "label_te": TIER_LABEL[t][1],
              "hint": TIER_LABEL[t][2],
              "count": sum(1 for r in rows if r["tier"] == t)}
             for t in TIER_ORDER if any(r["tier"] == t for r in rows)]
    stats = public_channel_stats()

    ts = "// AUTO-GENERATED from backend/channels_config.py — edit registry, run gen_frontend_channels.py\n"
    ts += "// మన వివాహ | TSAP Matrimony — MASTER CHANNEL REGISTRY\n\n"
    ts += "export type Channel = {\n  key: string;\n  tier: string;\n  name: string;\n  username: string;\n"
    ts += "  link: string;\n  deepLink: string;\n  whatsappLink: string;\n  desc: string;\n  hashtags: string[];\n"
    ts += "  wave: number;\n  routingEligible: boolean;\n  externalStatusChecked: boolean;\n};\n\n"
    public_stats = {
        "total": stats["total"],
        "routing_eligible": stats["routing_eligible"],
        "not_routing_eligible": stats["not_routing_eligible"],
        "by_tier": stats["by_tier"],
        "site": SITE,
        "external_status_checked": False,
    }
    ts += f"export const CHANNEL_STATS = {json.dumps(public_stats, ensure_ascii=False)} as const;\n\n"
    ts += f"export const CHANNEL_TIERS = {json.dumps(tiers, ensure_ascii=False, indent=2)} as const;\n\n"
    ts += "export const ALL_CHANNELS: Channel[] = " + json.dumps(rows, ensure_ascii=False, indent=2) + ";\n\n"
    ts += "// Hindu-only register form dropdown — registry castes + Open\n"
    ts += "export const CASTE_OPTIONS: string[] = " + json.dumps(caste_options, ensure_ascii=False, indent=2) + ";\n"
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(ts)
    print(f"✅ wrote {os.path.relpath(OUT)} — {len(rows)} channels, {len(tiers)} tiers, stats={stats}")


if __name__ == "__main__":
    main()

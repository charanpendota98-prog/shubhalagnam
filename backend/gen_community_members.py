"""
Registry → frontend/src/lib/community-members.ts  (auto-generate, no drift)

The community hub shows which names a cluster covers, because "is my community
here" is the question a visitor arrives with. The names are the registry's own
member aliases: the same strings the backend matches members against, so a page
cannot claim a name the search does not answer to.

Run: python gen_community_members.py
"""
import json
import os

from channels_config import CASTE_CLUSTERS

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "frontend", "src", "lib", "community-members.ts")

HEADER = """// AUTO-GENERATED from backend/channels_config.py — edit the registry, run gen_community_members.py
// Names stay in Latin script on both locales, the same way the channel labels, the
// "Other castes" chips and the district chips do: they are proper nouns, not prose.
"""

def main() -> None:
    rows = {}
    for cluster in CASTE_CLUSTERS:
        seen, names = set(), []
        for member in cluster.get("members", []):
            key = member.strip()
            if not key or key.lower() in seen:
                continue
            seen.add(key.lower())
            names.append(key)
        rows[cluster["key"]] = names
    body = HEADER + "\nexport const COMMUNITY_MEMBERS: Record<string, string[]> = " + \
        json.dumps(rows, ensure_ascii=False, indent=2) + ";\n"
    with open(OUT, "w", encoding="utf-8") as handle:
        handle.write(body)
    print("wrote", OUT, len(rows), "clusters")

if __name__ == "__main__":
    main()

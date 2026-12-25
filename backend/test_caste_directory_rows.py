#!/usr/bin/env python3
"""Guard: the Muslim and Christian directory listings, and the docstring that counts them.

The caste directory is a projection of the channel registry, so a listing exists only
if a channel entry exists. These fourteen were added on 25 December 2026 with no
destination on purpose: the card says "no community channel yet" rather than the page
telling a Muslim or Christian member their community is not here.

What this file pins, and why each one is worth a test:

1. The fourteen keys exist, both genders, with no destination. If someone configures a
   destination later that is fine - but the blank state is the state we shipped, and a
   silent link would change what the card claims.
2. `live` is False and routing is off for every one of them. Adding a destination to the
   registry is a routing decision, not a directory one.
3. The Telugu names are the ones the sources print. A rename has to be deliberate.
4. The four Latin pairs the catalogue offered twice are not rows here. A duplicate
   spelling is not a second community.
5. The docstring's counts match public_channel_stats(). A docstring that disagrees with
   its own generator is how the next reader gets it wrong.
6. The five Telugu strings the generated frontend already carried are in the registry,
   so regenerating channels.ts cannot silently revert them.

Run: python backend/test_caste_directory_rows.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import channels_config as cc  # noqa: E402

FAILS = []
CHECKS = [0]


def check(condition, message):
    CHECKS[0] += 1
    if not condition:
        FAILS.append(message)


MUSLIM = {
    "chaush": ("Chaush", "చౌష్"),
    "dudekula": ("Dudekula", "దూదేకుల"),
    "labbai": ("Labbai", "లబ్బాయి"),
    "mughal": ("Mughal", "మొఘల్"),
    "pathan": ("Pathan", "పఠాన్"),
    "qureshi": ("Qureshi", "ఖురేషి"),
    "sheikh": ("Sheikh", "షేక్"),
    "siddi": ("Siddi", "సిద్ధి"),
    "syed": ("Syed", "సయ్యద్"),
}
CHRISTIAN = {
    "christian_converted": ("Converted Christian", "మతం మారిన క్రైస్తవులు"),
    "christian_kamma": ("Kamma (Christian)", "కమ్మ (క్రైస్తవ)"),
    "christian_madiga": ("Madiga (Christian)", "మాదిగ (క్రైస్తవ)"),
    "christian_mala": ("Mala (Christian)", "మాల (క్రైస్తవ)"),
    "christian_reddy": ("Reddy (Christian)", "రెడ్డి (క్రైస్తవ)"),
}
EXPECTED = dict(MUSLIM, **CHRISTIAN)

# 1 + 2. the rows exist, both genders, with no destination and no routing
for cluster, (english, telugu) in EXPECTED.items():
    for suffix in ("bride", "groom"):
        key = "c_%s_%s" % (cluster, suffix)
        # Every check below runs whether or not the entry exists: a missing row
        # fails its own property checks instead of short-circuiting them, so the
        # number of checks is the same on a tree with the fourteen rows and on a
        # tree without them. Only the failures differ. A count that moves with the
        # data makes two runs incomparable, and that is how a before-number got
        # misquoted once.
        entry = cc.CHANNELS.get(key) or {}
        check(bool(entry), "%s is missing from the registry" % key)
        check(entry.get("tier") == "L3_CASTE", "%s is not in the L3_CASTE tier" % key)
        check(entry.get("cluster_en") == english, "%s carries cluster_en %r, expected %r" % (key, entry.get("cluster_en"), english))
        check(entry.get("cluster_te") == telugu, "%s carries cluster_te %r, expected %r" % (key, entry.get("cluster_te"), telugu))
        check(not str(entry.get("username") or "").strip(), "%s has a username; these rows ship with no destination" % key)
        check(not str(entry.get("routing_destination") or "").strip(), "%s has a routing destination" % key)
        check(entry.get("live") is False, "%s reports live; nothing is configured to route to" % key)
        check(entry.get("category") == "", "%s carries category %r; the reservation vocabulary is unsourced for these rows" % (key, entry.get("category")))

# 3. the directory projection can see them: a channel with a blank link is still a row,
#    and the title the page derives the name from is the community's name.
for cluster, (english, _telugu) in EXPECTED.items():
    key = "c_%s_bride" % cluster
    name = str((cc.CHANNELS.get(key) or {}).get("name") or "")
    plain = re.sub(r"^[^\w]+", "", name)          # the registry title opens with a bride/groom emoji
    check(plain.startswith(english), "%s title %r does not start with %r" % (key, name, english))

# 4. one row per name: the duplicate Latin spellings are not separate listings
for duplicate in ("moghal", "shaik", "sayyad", "labbi", "khan"):
    check("c_%s_bride" % duplicate not in cc.CHANNELS, "%r is offered as its own listing; it is a second spelling of a name that already has one" % duplicate)

# 5. the docstring counts match the generator
stats = cc.public_channel_stats()
source = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "channels_config.py"), encoding="utf-8").read()
doc = source.split('"""')[1]
public = stats["by_tier"]
check("TOTAL             131     113" in doc, "the registry docstring's TOTAL row does not say 131 entries and 113 public listings")
check(len(cc.CHANNELS) == 131, "the registry holds %d entries, the docstring says 131" % len(cc.CHANNELS))
check(stats["total"] == 113, "public listings are %d, the docstring says 113" % stats["total"])
check(public.get("L3_CASTE") == 104, "L3_CASTE public listings are %r, the docstring says 104" % public.get("L3_CASTE"))
check(public.get("L2_RELIGION") == 4, "L2_RELIGION public listings are %r, the docstring says 4" % public.get("L2_RELIGION"))
check("L3 CASTE           76     104" in doc, "the docstring's L3 row does not say 76 registry / 104 public")

# 6. the five Telugu strings the generated frontend already carried
for expected in ("ఆర్య వైశ్య • కోమటి", "ముదిరాజ్ • తెనుగొల్లు", "ఇతర BC సమాజాలు", "ఇతర SC సమాజాలు"):
    check(expected in source, "the registry no longer carries %r, so regenerating channels.ts would revert it" % expected)
check('"te": "గౌడ్"' in source, 'the registry carries గౌడ rather than గౌడ్, so regenerating channels.ts would drop the ్')

# 7. the docstring and the file agree on the community count the page shows
clusters = {c["key"] for c in cc.CASTE_CLUSTERS}
check(len(clusters) == 52, "CASTE_CLUSTERS holds %d keys; the directory should project 52 (38 Hindu + 14)" % len(clusters))

print("%d checks, %d failed" % (CHECKS[0], len(FAILS)))
for failure in FAILS:
    print("  FAIL:", failure)
sys.exit(1 if FAILS else 0)

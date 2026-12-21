"""Lazy comparison building in topmatch.find_top_matches_v2: rows, order and privacy filtering
must equal the previous compare-everything-then-cut algorithm."""
import copy
import os
import random
import sys
from datetime import datetime, timedelta

os.environ.setdefault("WA_TEST_FAST", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import topmatch  # noqa: E402

PASS = []
FAIL = []


def check(name, condition, extra=""):
    (PASS if condition else FAIL).append(name)
    print(("  ✅ " if condition else "  ❌ ") + name + (("  | " + str(extra)) if extra else ""))


def reference_find_top_matches_v2(user, profiles, limit=10):
    """The pre-optimization algorithm: compare every candidate, then sort and cut."""
    user = user if isinstance(user, dict) else {}
    gender = topmatch._key(user.get("gender"))
    if gender in {"groom", "male", "man"}:
        opposite = {"bride", "female", "woman"}
    elif gender in {"bride", "female", "woman"}:
        opposite = {"groom", "male", "man"}
    else:
        return []
    try:
        max_rows = max(0, min(100, int(limit)))
    except (TypeError, ValueError, OverflowError):
        max_rows = 10
    ranked = []
    for profile in profiles or []:
        if not isinstance(profile, dict) or topmatch._key(profile.get("gender")) not in opposite:
            continue
        if profile.get("is_approved") is False or profile.get("is_banned"):
            continue
        if profile.get("is_active") is False or profile.get("deleted_at") or profile.get("married_fixed"):
            continue
        if profile.get("tsap_id") and profile.get("tsap_id") == user.get("tsap_id"):
            continue
        comparison = topmatch.score_match_v2(user, profile)
        ranked.append((topmatch._text(profile.get("created_at")), topmatch._text(profile.get("tsap_id")), {
            "profile": profile,
            "observations": comparison["observations"],
            "observations_te": comparison["observations_te"],
            "differences": comparison["differences"],
            "differences_te": comparison["differences_te"],
            "preferences": comparison["preferences"],
            # The live row carries this flag so a caller can draw the faith
            # section. With the engine off it is always False, and the mirror
            # asserts the flag-off algorithm - the only state the gate runs in.
            # With the engine on the live path also ORDERS by the engine, which
            # this reference does not model; that path is covered by
            # tests/test_matching_v2_contract.py instead.
            "other_religion": False,
        }))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in ranked[:max_rows]]


rng = random.Random(7)
NOW = datetime(2026, 12, 1, 10, 0, 0)
CASTES = ["Kamma", "Reddy", "Kapu", "Velama", "Brahmin"]
RELIGIONS = ["Hindu", "Muslim", "Christian"]


def make_profile(i, gender):
    p = {
        "tsap_id": "TSAP-%s-T-%04d" % (gender[0], i), "gender": gender, "full_name": "P%d call 9876543210" % i,
        "age": 22 + i % 12, "caste": rng.choice(CASTES), "religion": rng.choice(RELIGIONS),
        "education": rng.choice(["BTech", "MBA", "MBBS"]), "district": rng.choice(["Hyderabad", "Guntur"]),
        "is_approved": True, "created_at": (NOW - timedelta(hours=i % 40)).isoformat(),  # many created_at ties
        "about_myself": "mail me a@b.com",
    }
    roll = i % 11
    if roll == 1:
        p["is_approved"] = False
    elif roll == 2:
        p["is_banned"] = True
    elif roll == 3:
        p["is_active"] = False
    elif roll == 4:
        p["married_fixed"] = True
    elif roll == 5:
        p["deleted_at"] = "2026-11-01"
    return p


GROOM = make_profile(9000, "Groom")
GROOM.update({"is_approved": True, "tsap_id": "TSAP-M-T-ME", "religion": "Hindu", "caste": "Reddy"})
PROFILES = [make_profile(i, rng.choice(["Bride", "Groom", "Female", "Male"])) for i in range(400)]
PROFILES.append(copy.deepcopy(GROOM))  # the viewer must never see themselves
PROFILES.append("not a dict")

calls = {"n": 0}
real_score = topmatch.score_match_v2


def counting_score(*args, **kwargs):
    calls["n"] += 1
    return real_score(*args, **kwargs)


for limit in (1, 5, 20, 50, 100, 150, 0, "bad", None):
    ref = reference_find_top_matches_v2(GROOM, PROFILES, limit=limit)
    new = topmatch.find_top_matches_v2(GROOM, PROFILES, limit=limit)
    check("identical rows, order and fields for limit=%r" % (limit,), ref == new, (len(ref), len(new)))

bride_user = make_profile(9001, "Bride")
bride_user.update({"is_approved": True, "tsap_id": "TSAP-F-T-ME"})
check("identical for a bride viewer", reference_find_top_matches_v2(bride_user, PROFILES, 30)
      == topmatch.find_top_matches_v2(bride_user, PROFILES, 30))
check("unknown viewer gender returns nothing", topmatch.find_top_matches_v2({"gender": "x"}, PROFILES, 10) == [])
check("empty candidate list", topmatch.find_top_matches_v2(GROOM, [], 10) == [])

rows = topmatch.find_top_matches_v2(GROOM, PROFILES, limit=100)
ids = [r["profile"]["tsap_id"] for r in rows]
check("viewer excluded", GROOM["tsap_id"] not in ids)
check("same-gender excluded", all(topmatch._key(r["profile"]["gender"]) in {"bride", "female"} for r in rows))
check("unapproved / banned / inactive / married / deleted excluded", all(
    r["profile"].get("is_approved") is not False and not r["profile"].get("is_banned")
    and r["profile"].get("is_active") is not False and not r["profile"].get("married_fixed")
    and not r["profile"].get("deleted_at") for r in rows))
check("newest first with id tie-break", [(r["profile"]["created_at"], r["profile"]["tsap_id"]) for r in rows]
      == sorted([(r["profile"]["created_at"], r["profile"]["tsap_id"]) for r in rows], reverse=True))
check("contact strings still hidden in comparisons", "9876543210" not in repr([r["observations"] for r in rows])
      and "a@b.com" not in repr([r["preferences"] for r in rows]))

topmatch.score_match_v2 = counting_score
try:
    calls["n"] = 0
    topmatch.find_top_matches_v2(GROOM, PROFILES, limit=20)
    check("comparison built only for returned rows", calls["n"] == 20, calls["n"])
finally:
    topmatch.score_match_v2 = real_score

print("\n=== RESULT: %d pass / %d fail ===" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILED:", FAIL)
    sys.exit(1)
print("✅ lazy comparison preserves match rows, order and privacy filtering")

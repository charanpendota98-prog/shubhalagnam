"""Before/after: what the matching engine changes about one member's list.

RUN THIS, ONCE PER MEMBER (counts and the "only in BEFORE" lines are all that
needs to leave the server):

    python3 qa/matching-v2/shadow_report.py \
        --store /home/ubuntu/manavivaha-data/state/data_db.json --viewer <TSAP_ID>

The script clears MANA_VIVAHA_MATCH_FIT_ENABLED itself, so the same command gives
the BEFORE column (today's list) and the AFTER column (the engine) in one run.
Read-only: it never writes the store and never calls the network.

Reads a member store the way the server keeps it (``{"users": [...]}`` from
TSAP_DB_FILE / data_db.json), picks one member, and prints the list twice:

  BEFORE  the older filter, newest first, exactly what the member sees today
  AFTER   the engine (flag on): who is eligible, in what order, and why each
          pair scores what it scores

Read-only. It never writes the store and never calls the network.

Run it on the server against real profiles:

    MANA_VIVAHA_MATCH_FIT_ENABLED=1 python3 qa/matching-v2/shadow_report.py \
        --store /var/lib/manavivaha/data_db.json --viewer <TSAP_ID>

Without --store it runs on a synthetic corpus shaped like a small Telugu site
(three faiths, blanks where members skip a field), so the report is runnable
anywhere. The synthetic run proves the engine; only the --store run proves what
real members would see.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "backend")
sys.path.insert(0, BACKEND)

import match_fit as MF  # noqa: E402


def load_users(store_path):
    with open(store_path, encoding="utf-8") as handle:
        data = json.load(handle)
    users = data.get("users") if isinstance(data, dict) else data
    if not isinstance(users, list):
        raise SystemExit("store has no users list")
    return users


def synthetic():
    """A small corpus with the shapes that decide the outcome: blanks, another
    faith, another community, a missing marital status."""
    return [
        {"tsap_id": "SYN-VIEWER", "gender": "Groom", "religion": "Hindu", "age": 29,
         "caste": "Kamma", "marital_status": "Never Married", "district": "Hyderabad",
         "partner_preferences": {"age_min": 24, "age_max": 32, "castes": ["Kamma", "Kapu"],
                                 "marital_statuses": ["Never Married"],
                                 "districts": ["Hyderabad", "Warangal"],
                                 "educations": ["B.Tech / B.E."], "diet": "Vegetarian",
                                 "confirmed": ["districts", "educations", "diet"]}},
        {"tsap_id": "SYN-A", "gender": "Bride", "religion": "Hindu", "age": 26, "caste": "Kamma",
         "marital_status": "Never Married", "district": "Hyderabad", "education": "B.Tech",
         "diet": "Vegetarian", "created_at": "2026-11-20T00:00:00", "completeness": 90},
        {"tsap_id": "SYN-B", "gender": "Bride", "religion": "Hindu", "age": 27, "caste": "Kapu",
         "marital_status": "Never Married", "district": "Warangal", "education": "MBA",
         "diet": "Non-Vegetarian", "created_at": "2026-12-10T00:00:00", "completeness": 70},
        {"tsap_id": "SYN-C", "gender": "Bride", "religion": "Hindu", "age": 25, "caste": "",
         "marital_status": "Never Married", "district": "Hyderabad", "education": "B.Tech",
         "diet": "", "created_at": "2026-12-12T00:00:00", "completeness": 40},
        {"tsap_id": "SYN-D", "gender": "Bride", "religion": "Muslim", "age": 26, "caste": "",
         "marital_status": "Never Married", "district": "Hyderabad", "created_at": "2026-12-11T00:00:00"},
        {"tsap_id": "SYN-E", "gender": "Bride", "religion": "Hindu", "age": 31, "caste": "Reddy",
         "marital_status": "Divorced", "district": "Hyderabad", "created_at": "2026-12-09T00:00:00"},
    ]


def legacy_verdict(user, prefs, candidate):
    """The older filter, imported from the live route rather than re-implemented."""
    import main as M
    return M._evaluate_partner_preferences_match(user, prefs, candidate)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--store", help="data_db.json (or a users JSON list)")
    parser.add_argument("--viewer", help="TSAP id of the member to report on")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    users = load_users(args.store) if args.store else synthetic()
    # The BEFORE column is what the member sees today, so the flag must be off
    # while it is built: main's older filter asks the engine only when the flag
    # is on. The engine calls below do not read the flag at all.
    os.environ.pop("MANA_VIVAHA_MATCH_FIT_ENABLED", None)
    if args.viewer:
        viewer = next((u for u in users if str(u.get("tsap_id")) == args.viewer), None)
    else:
        viewer = next((u for u in users if u.get("partner_preferences")), None)
    if not viewer:
        raise SystemExit("no viewer found (pass --viewer <TSAP_ID>)")

    prefs = viewer.get("partner_preferences") or {}
    confirmed = prefs.get("confirmed") if isinstance(prefs.get("confirmed"), list) else []
    must = prefs.get("must_have") if isinstance(prefs.get("must_have"), list) else []

    print(f"viewer {viewer.get('tsap_id')}  religion={viewer.get('religion')}  "
          f"confirmed={len(confirmed)} must_have={must or 'none'}")
    print(f"choices: castes={prefs.get('castes')} districts={prefs.get('districts')} "
          f"educations={prefs.get('educations')} diet={prefs.get('diet')}")

    # BEFORE: the older filter, newest first (today's list).
    before = []
    for candidate in users:
        if str(candidate.get("tsap_id")) == str(viewer.get("tsap_id")):
            continue
        shown, _checks = legacy_verdict(viewer, prefs, candidate)
        if shown:
            before.append(candidate)
    before.sort(key=lambda c: str(c.get("created_at") or ""), reverse=True)

    # AFTER: the engine decides eligibility and order.
    pool = []
    for candidate in users:
        if str(candidate.get("tsap_id")) == str(viewer.get("tsap_id")):
            continue
        shown, _checks = legacy_verdict(viewer, dict(prefs, must_have=[]), candidate)
        if not shown:
            continue
        row = dict(candidate)
        row.setdefault("completeness", 0)
        pool.append(row)
    ordered = MF.order_candidates(prefs, pool, viewer_religion=viewer.get("religion"),
                                  viewer=viewer, confirmed=confirmed, must_have=must,
                                  best_fit=True)

    print(f"\nBEFORE (older filter, newest first): {len(before)} profiles")
    for row in before[:args.limit]:
        print(f"  {row.get('tsap_id'):<12} {row.get('religion'):<10} "
              f"{row.get('caste') or '(no community)':<16} {row.get('created_at') or ''}")

    print(f"\nAFTER (engine): {len(ordered['items'])} profiles, "
          f"hidden-because-not-listed={ordered['hidden_not_listed'] or '{}'}, "
          f"stale-community-choices={ordered['stale_community_choices'] or '[]'}")
    for position, item in enumerate(ordered["items"][:args.limit], start=1):
        row, fit = item["candidate"], item["fit"]
        label = (f"{fit['matched']} of {fit['checked']} checked"
                 if fit["show_count"] else "no count (fewer than 3 confirmed choices)")
        print(f"  {position:>2}. {row.get('tsap_id'):<12} {label}")
        for check in fit["checks"]:
            print(f"        {check['key']:<16} {check['status']:<8} "
                  f"you chose {check.get('chose')}  member lists {check.get('listed') or '(blank)'}")

    before_ids = [c.get("tsap_id") for c in before]
    after_ids = [item["candidate"].get("tsap_id") for item in ordered["items"]]
    print("\nDIFF")
    print(f"  only in BEFORE: {[i for i in before_ids if i not in after_ids]}")
    print(f"  only in AFTER:  {[i for i in after_ids if i not in before_ids]}")
    print(f"  same order:     {before_ids == after_ids}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Read-only: would the old duplicate-person rule have refused any real profile?

The registration path used to refuse a second signup when normalized full name and
exact date of birth matched plus one more field (father name, district+caste, or
caste alone). It now flags instead. This script answers one question about the
people already in the store: does that rule collide on any pair of real rows?

It prints, per row, only the five fields the rule used - normalized full name,
date of birth, whether a father name is present, district, caste - and then the
pairs that collide and on which fields. No phone, no email, no photo, no address,
no password material, nothing else.

Guarantees:
  * opens the store read-only and writes nothing anywhere (no temp files, no
    cache, no log);
  * stdlib only, imports nothing from the app, so it cannot trigger a save;
  * prints a sha256 of the store file it read, so the output can be tied to an
    exact file;
  * exit 0 = no collisions, 2 = at least one collision, 1 = could not read.

Usage:
    python scripts/review_duplicate_people.py                    # backend/data_db.json
    python scripts/review_duplicate_people.py --db /path/to/data_db.json
    python scripts/review_duplicate_people.py --json             # machine-readable

The rule is mirrored from main.py (the block that used to raise 409); the test in
tests/test_review_duplicate_people.py asserts this script and the registration
path agree on the same synthetic pair. Names are compared after NFC + case-fold
with every letter, mark and digit kept, so a Telugu-script name is screened
against another Telugu-script name. Cross-script matching (Telugu script against
Latin) is deliberately out of scope.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import unicodedata

DEFAULT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data_db.json")


def _clean(value) -> str:
    """Exactly the registration rule's normalization: NFC, case-fold, keep letters,
    marks and digits in any script. Mirrors main._clean_str; the test asserts the two
    agree. Cross-script matching (Telugu script against Latin) is out of scope."""
    text = unicodedata.normalize("NFC", str(value or "")).casefold()
    return "".join(ch for ch in text if unicodedata.category(ch)[0] in ("L", "M", "N"))


def _row_fields(user: dict) -> dict:
    name_raw = str(user.get("full_name") or "")
    father_raw = str(user.get("father_name") or "")
    return {
        "tsap_id": str(user.get("tsap_id") or ""),
        "name": _clean(name_raw),
        "name_script_ok": bool(_clean(name_raw)),
        "dob": str(user.get("dob") or "").strip()[:10],
        # Compared, never printed: the report says only whether a father name is
        # present, because that is all the collision question needs.
        "father": _clean(father_raw),
        "father_present": bool(_clean(father_raw)),
        "district": str(user.get("district") or "").strip().lower(),
        "caste": str(user.get("caste") or "").strip().lower(),
    }


def _match(a: dict, b: dict):
    """The registration rule, field for field. Returns the matched field list or None."""
    if not (a["name"] and len(a["name"]) >= 3 and a["dob"] and len(a["dob"]) == 10):
        return None
    if a["name"] != b["name"] or a["dob"] != b["dob"]:
        return None
    same_father = bool(a["father"] and b["father"] and a["father"] == b["father"])
    matched = ["name", "dob"]
    same_district_caste = bool(a["district"] and b["district"] and a["district"] == b["district"]
                               and a["caste"] and b["caste"] and a["caste"] == b["caste"])
    same_caste_only = bool(a["caste"] and b["caste"] and a["caste"] == b["caste"]
                           and (not a["father_present"] or not b["father_present"]))
    if same_district_caste:
        matched.extend(["district", "caste"])
    elif same_caste_only:
        matched.append("caste")
    if same_father:
        matched.append("father_name")
    return matched if (same_father or same_district_caste or same_caste_only) else None


def _load_users(path: str) -> list:
    with open(path, encoding="utf-8") as handle:          # read-only handle
        payload = json.load(handle) or {}
    users = payload.get("users") if isinstance(payload, dict) else None
    if not isinstance(users, list):
        raise SystemExit("store has no users list: %s" % path)
    return [u for u in users if isinstance(u, dict)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Read-only duplicate-person review")
    ap.add_argument("--db", default=os.environ.get("TSAP_DB_FILE") or DEFAULT_DB)
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    path = args.db
    if not os.path.exists(path):
        print("store not found: %s" % path, file=sys.stderr)
        return 1
    try:
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        users = _load_users(path)
    except Exception as exc:
        print("could not read %s: %s" % (path, str(exc)[:200]), file=sys.stderr)
        return 1

    rows = [_row_fields(u) for u in users]
    pairs = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            matched = _match(rows[i], rows[j])
            if matched:
                pairs.append({"a": rows[i]["tsap_id"], "b": rows[j]["tsap_id"],
                              "name": rows[i]["name"], "dob": rows[i]["dob"],
                              "matched": matched})

    unscreenable = [r for r in rows if not r["name_script_ok"]]
    no_dob = [r for r in rows if not r["dob"]]

    if args.json:
        print(json.dumps({"store": path, "sha256": digest, "rows": len(rows),
                          "pairs": pairs, "unscreenable": [r["tsap_id"] for r in unscreenable],
                          "missing_dob": [r["tsap_id"] for r in no_dob]}, ensure_ascii=False, indent=2))
        return 2 if pairs else 0

    print("store     : %s" % path)
    print("sha256    : %s" % digest)
    print("rows      : %d" % len(rows))
    print("rule      : normalized name + exact DOB, plus father name / district+caste / caste")
    print("")
    print("%-4s %-16s %-28s %-11s %-8s %-14s %s"
          % ("#", "tsap_id", "normalized name", "dob", "father", "district", "caste"))
    for index, row in enumerate(rows, 1):
        print("%-4d %-16s %-28s %-11s %-8s %-14s %s"
              % (index, row["tsap_id"][:16], (row["name"] or "(not screenable)")[:28],
                 row["dob"] or "(none)", "yes" if row["father_present"] else "no",
                 row["district"][:14] or "-", row["caste"] or "-"))

    print("")
    if pairs:
        print("COLLISIONS: %d pair(s) the old rule would have refused" % len(pairs))
        for pair in pairs:
            print("  %s <-> %s  name=%s dob=%s matched=%s"
                  % (pair["a"], pair["b"], pair["name"], pair["dob"], ",".join(pair["matched"])))
        print("")
        print("A collision is not a duplicate person. Read the pair and decide: two people can")
        print("share a name, a birth date and a caste, which is why the rule no longer refuses.")
    else:
        print("COLLISIONS: none. The old rule would have refused none of these %d rows." % len(rows))

    if unscreenable:
        print("")
        print("Not screenable: %d row(s) whose name normalizes to empty (blank or punctuation only),"
              % len(unscreenable))
        print("so the rule cannot compare them at all:")
        print("  " + ", ".join(r["tsap_id"] for r in unscreenable))
    if no_dob:
        print("Missing DOB (rule cannot fire): " + ", ".join(r["tsap_id"] for r in no_dob))
    return 2 if pairs else 0


if __name__ == "__main__":
    raise SystemExit(main())

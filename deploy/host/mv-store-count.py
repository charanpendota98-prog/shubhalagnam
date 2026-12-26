#!/usr/bin/env python3
"""mv-store-count.py - one named, re-runnable count of the member store.

Why this exists: on 2026-12-21 this lane reported "21 records / 20 pending /
0 approved / 1 deleted" from an ad-hoc one-liner and then could not reproduce
it. Seven startup snapshots, every one read the same way, said 21 / 21 / 0 / 0.
The number was wrong and the data was fine. A count about the live site has to
come from a predicate that is written down and can be run again.

THE PREDICATE, stated once, here:
  records   every element of the top-level "users" list
  pending   a member whose "is_approved" is exactly False AND whose status is not
            "deleted" - a deleted member is not pending review, it is gone
  approved  a member whose "is_approved" is exactly True
  no_flag   a member with no "is_approved" key at all (neither pending nor approved)
  deleted   a member whose "status" is exactly "deleted" (this store expresses
            deletion as status, NOT as an is_deleted flag - reading the wrong
            field is how this lane reported 0 deleted on 2026-12-21 when the
            real answer was 1)
  unique    distinct tsap_id values; duplicates lists any id seen more than once
  doc_hash  sha256 of the whole document with "saved_at" removed, so two stores
            taken at different times can be compared without that field
            confusing the answer

Usage:
  mv-store-count.py                                  # the live store, from the running app's env
  mv-store-count.py --store /path/to/data_db.json    # a specific store file
  mv-store-count.py --snapshot /path/to/startup-*.zip  # a backup39 snapshot (reads data_db.json inside)
  mv-store-count.py --compare A B                    # compare two stores or snapshots field by field
"""
import argparse
import hashlib
import json
import os
import sys
import zipfile


def load(path):
    """A store file, or a backup39 zip containing data_db.json."""
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.endswith("data_db.json")]
            if not names:
                raise SystemExit("%s: no data_db.json inside the zip" % path)
            return json.loads(z.read(names[0]))
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def count(doc):
    users = doc.get("users")
    if not isinstance(users, list):
        raise SystemExit("store has no top-level 'users' list")
    ids = [m.get("tsap_id") for m in users]
    seen = {}
    for i in ids:
        seen[i] = seen.get(i, 0) + 1
    stripped = {k: v for k, v in doc.items() if k != "saved_at"}
    return {
        "records": len(users),
        "pending": sum(1 for m in users
                       if m.get("is_approved") is False
                       and str(m.get("status") or "").strip().lower() != "deleted"),
        "approved": sum(1 for m in users if m.get("is_approved") is True),
        "no_flag": sum(1 for m in users if "is_approved" not in m),
        "deleted": sum(1 for m in users if str(m.get("status") or "").strip().lower() == "deleted"),
        "is_deleted_flag": sum(1 for m in users if m.get("is_deleted")),
        "unique_ids": len(set(ids)),
        "duplicates": sorted(k for k, v in seen.items() if v > 1),
        "doc_hash": hashlib.sha256(
            json.dumps(stripped, sort_keys=True).encode()).hexdigest(),
    }


def live_store():
    """The store the running backend actually writes, from its own environment."""
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as fh:
                cmd = fh.read().replace(b"\0", b" ").decode("utf-8", "ignore")
            if "uvicorn backend.main:app" not in cmd:
                continue
            with open("/proc/%s/environ" % pid, "rb") as fh:
                for item in fh.read().split(b"\0"):
                    if item.startswith(b"TSAP_DB_FILE="):
                        return item.split(b"=", 1)[1].decode()
        except (OSError, IOError):
            continue
    return "/home/ubuntu/manavivaha-data/state/data_db.json"


def show(label, path):
    c = count(load(path))
    print("%s  %s" % (label, path))
    print("  records=%d pending=%d approved=%d no_flag=%d deleted(status)=%d deleted(is_deleted flag)=%d unique_ids=%d"
          % (c["records"], c["pending"], c["approved"], c["no_flag"],
             c["deleted"], c["is_deleted_flag"], c["unique_ids"]))
    if c["duplicates"]:
        print("  DUPLICATE IDS: %s" % c["duplicates"])
    print("  doc_hash=%s" % c["doc_hash"])
    return c


def compare(a, b):
    ca, cb = count(load(a)), count(load(b))
    same = ca["doc_hash"] == cb["doc_hash"]
    print("A %s" % a)
    print("B %s" % b)
    print("  A: records=%d pending=%d approved=%d deleted=%d" % (ca["records"], ca["pending"], ca["approved"], ca["deleted"]))
    print("  B: records=%d pending=%d approved=%d deleted=%d" % (cb["records"], cb["pending"], cb["approved"], cb["deleted"]))
    print("  doc_hash %s" % ("IDENTICAL (saved_at excluded)" if same else "DIFFERS"))
    return 0 if same else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store")
    ap.add_argument("--snapshot")
    ap.add_argument("--compare", nargs=2)
    args = ap.parse_args()
    if args.compare:
        return compare(*args.compare)
    if args.snapshot:
        show("snapshot", args.snapshot)
        return 0
    show("live", args.store or live_store())
    return 0


if __name__ == "__main__":
    sys.exit(main())

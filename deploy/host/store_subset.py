#!/usr/bin/env python3
"""Prove the post-flip store still contains everything the pre-flip store contained.

    store_subset.py <pre.json> <post.json>

Why this exists: saved_at and row counts are the wrong instrument. The shutdown flush calls
DBSTORE.save(force=True), which restamps saved_at at flush time, so a clobbered store is always
the newest-looking file - a check on saved_at is inverted for exactly this failure. Counts catch
an insert disappearing; they miss every in-place update, which is most of what a member does.

Lists (users/interests/payments/views/saves/digest/reports/blocks): every record present before
must be present after with IDENTICAL content, matched by tsap_id when present, else canonical
JSON. Records added later are fine - post must be a SUPERSET. Dicts (otps): every pre key must
still be present. Exit 0 only when post is a superset of pre.
"""
import json, sys

LIST_KEYS = ["users", "interests", "payments", "views", "saves", "digest", "reports", "blocks"]
DICT_KEYS = ["otps"]

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def key_of(rec, idx):
    if isinstance(rec, dict):
        for k in ("tsap_id", "id", "message_id"):
            if rec.get(k):
                return str(rec[k])
    return "#" + str(idx)

def main(pre_path, post_path):
    pre = json.load(open(pre_path, encoding="utf-8"))
    post = json.load(open(post_path, encoding="utf-8"))
    bad = 0
    for coll in LIST_KEYS:
        a = pre.get(coll) or []
        b = post.get(coll) or []
        if not isinstance(a, list) or not isinstance(b, list):
            print("FAIL %s: not a list on one side" % coll); bad += 1; continue
        bmap = {}
        for i, rec in enumerate(b):
            bmap.setdefault(key_of(rec, i), []).append(rec)
        missing, changed = [], []
        for i, rec in enumerate(a):
            k = key_of(rec, i)
            if k not in bmap:
                missing.append(k); continue
            if not any(canon(rec) == canon(x) for x in bmap[k]):
                changed.append(k)
        if missing or changed:
            bad += 1
            print("FAIL %s: %d record(s) MISSING after the flip %s, %d record(s) CHANGED after the flip %s"
                  % (coll, len(missing), missing[:5], len(changed), changed[:5]))
        elif len(b) < len(a):
            bad += 1
            print("FAIL %s: %d before, %d after" % (coll, len(a), len(b)))
        else:
            print("ok   %s: %d before, %d after, every pre record present and unchanged%s"
                  % (coll, len(a), len(b), "" if len(b) == len(a) else " (+%d added)" % (len(b) - len(a))))
    for coll in DICT_KEYS:
        a = pre.get(coll) or {}
        b = post.get(coll) or {}
        if not isinstance(a, dict) or not isinstance(b, dict):
            print("FAIL %s: not a dict on one side" % coll); bad += 1; continue
        gone = [k for k in a if k not in b]
        if gone:
            bad += 1
            print("FAIL %s: %d key(s) missing after the flip %s" % (coll, len(gone), gone[:5]))
        else:
            print("ok   %s: %d keys before, all still present" % (coll, len(a)))
    if bad:
        print("RESULT: the post-flip store is NOT a superset of the pre-flip store")
        return 1
    print("RESULT: the post-flip store is a superset of the pre-flip store")
    return 0

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: store_subset.py <pre.json> <post.json>", file=sys.stderr); sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))

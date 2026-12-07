"""interest.has_expirable pre-check: the expiry path must still expire and refund exactly as before,
and skip the full member-store snapshot when nothing can expire."""
import copy
import os
import random
import sys
from datetime import datetime, timedelta

os.environ.setdefault("WA_TEST_FAST", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import interest  # noqa: E402

PASS = []
FAIL = []


def check(name, condition, extra=""):
    (PASS if condition else FAIL).append(name)
    print(("  ✅ " if condition else "  ❌ ") + name + (("  | " + str(extra)) if extra else ""))


# ---- interest expiry pre-check -------------------------------------------------
old = (datetime.utcnow() - timedelta(days=interest.EXPIRY_DAYS + 3)).isoformat()
fresh = datetime.utcnow().isoformat()


def records(spec):
    return [{"from_id": "A%d" % i, "to_id": "B", "status": s, "created_at": c, **extra}
            for i, (s, c, extra) in enumerate(spec)]


cases = [
    [],
    [("pending", fresh, {})],
    [("accepted", old, {})],
    [("declined", old, {})],
    [("pending", old, {})],
    [("expired", old, {})],
    [("expired", old, {"credit_refunded": True})],
    [("pending", "not-a-date", {})],
    [("pending", old, {"credit_refunded": True})],
    [("pending", fresh, {}), ("expired", old, {"credit_refunded": True}), ("accepted", old, {})],
]
for idx, spec in enumerate(cases):
    recs = records(spec)
    users = [{"tsap_id": "A%d" % i, "credits": 1} for i in range(len(recs))]
    predicted = interest.has_expirable(recs)
    before = copy.deepcopy((recs, users))
    changed = interest.expire_old(recs, users)
    check("has_expirable never misses a change (case %d)" % idx, predicted or (changed == 0 and (recs, users) == before),
          (predicted, changed))
    if not predicted:
        check("no-expirable case mutates nothing (case %d)" % idx, (recs, users) == before)

# main-level behaviour: refunds still happen; the full-store snapshot is skipped when nothing can expire
try:
    import main

    saved = (list(main.DB_USERS), list(main.DB_INTERESTS), main._persist_core_state)
    main._persist_core_state = lambda: True
    try:
        main.DB_USERS[:] = [{"tsap_id": "A0", "credits": 0}, {"tsap_id": "B", "credits": 3}]
        main.DB_INTERESTS[:] = [{"from_id": "A0", "to_id": "B", "status": "pending", "created_at": old, "credit_spent": 1}]
        main._expire_interest_state()
        check("expired request is still marked expired", main.DB_INTERESTS[0]["status"] == "expired")
        check("expired request still refunds the credit", main.DB_USERS[0]["credits"] == 1)
        main._expire_interest_state()
        check("second read is idempotent", main.DB_USERS[0]["credits"] == 1)

        deep = {"n": 0}
        real_deepcopy = main.copy.deepcopy

        def counting_deepcopy(*a, **k):
            deep["n"] += 1
            return real_deepcopy(*a, **k)

        main.copy.deepcopy = counting_deepcopy
        try:
            main.DB_INTERESTS[:] = [{"from_id": "A0", "to_id": "B", "status": "pending", "created_at": fresh}]
            main._expire_interest_state()
        finally:
            main.copy.deepcopy = real_deepcopy
        check("no deep copy of the member store when nothing can expire", deep["n"] == 0, deep["n"])
    finally:
        main.DB_USERS[:] = saved[0]
        main.DB_INTERESTS[:] = saved[1]
        main._persist_core_state = saved[2]
except Exception as exc:  # pragma: no cover
    check("main-level expiry fixture", False, repr(exc))

print("\n=== RESULT: %d pass / %d fail ===" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILED:", FAIL)
    sys.exit(1)
print("✅ expiry pre-check preserves expiry, refunds and idempotence")

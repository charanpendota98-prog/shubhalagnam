"""Four-viewer report on the real 21 rows, using the patched search.

Every number comes from /api/search itself, with the export loaded into DB_USERS.
Blank-rejection counts are computed from the same preference dict and the same
candidate fields the evaluator reads, and are labelled so they cannot be mistaken
for the route's own output.
"""
import json
import os
import sys

os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
sys.path.insert(0, ".")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("real-export")
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from unittest.mock import patch  # noqa: E402

EXPORT = json.load(open("/downloads/member-export-20261223-2b1cbda2.json"))
ROWS = EXPORT["members"]
c = TestClient(M.app)


def load(as_data=True):
    """as_data=True treats all 21 as approved so the four viewers can be measured
    against each other; as_data=False is the site as it is, one approved member."""
    M.DB_USERS[:] = []
    for r in ROWS:
        row = dict(r)
        row["is_approved"] = True if as_data else (r.get("status") == "approved")
        row["status"] = "approved" if as_data else r.get("status")
        row["is_banned"] = False
        row["account_status"] = "active"
        row["full_name"] = r["tsap_id"]
        row["phone"] = "90000" + r["tsap_id"][-4:]
        if not row.get("age"):
            row["age"] = r.get("age_computed") or 0
        row["created_at"] = "2026-12-%02dT09:00:00+00:00" % (int(r["tsap_id"][-2:]) % 28 + 1)
        M.DB_USERS.append(row)


def opposite(gender):
    return {"Groom": "Bride", "Bride": "Groom"}.get(gender, "")


def gate_outcome(prefs, candidate):
    """What each gate did, exactly as the evaluator does it.

    value_fail  the gate applied and the candidate's value was outside the choice
    skipped     the gate could not apply because the candidate left the field blank;
                a blank is not a mismatch (backend/test_preferences_blank_marital.py)
    """
    out = {"value_fail": [], "skipped": []}
    try:
        lo = int(prefs.get("age_min") or 18)
        hi = int(prefs.get("age_max") or 70)
    except (TypeError, ValueError):
        lo, hi = 18, 70
    age = candidate.get("age") or 0
    if not age:
        out["skipped"].append("age")
    elif not (lo <= age <= hi):
        out["value_fail"].append("age")
    castes = [str(x).strip().lower() for x in (prefs.get("castes") or []) if str(x).strip()]
    caste = str(candidate.get("caste") or "").strip()
    if castes and not prefs.get("caste_no_bar"):
        if not caste:
            out["skipped"].append("caste")
        elif not any(c in caste.lower() for c in castes):
            out["value_fail"].append("caste")
    marital = [str(x).strip().lower() for x in (prefs.get("marital_statuses") or []) if str(x).strip()]
    cm = str(candidate.get("marital_status") or "").strip()
    if marital and not any(x in {"any", "all", "అన్నీ"} for x in marital):
        if not cm:
            out["skipped"].append("marital")
        elif not M.marital_status_matches(cm, marital):
            out["value_fail"].append("marital")
    return out


def report(viewer_id):
    load(as_data=True)
    viewer = next(r for r in M.DB_USERS if r["tsap_id"] == viewer_id)
    prefs = viewer.get("partner_preferences") or {}
    with patch.object(M, "token_from_request", lambda request: {"tsap_id": viewer_id}):
        body = c.get("/api/search?limit=50").json()
    ids = [r.get("tsap_id") for r in (body.get("results") or [])]
    prefs_block = body.get("preferences") or {}

    # The strict pass, computed the same way the route computes it, so the blank and
    # value counts describe exactly the candidates pass one rejected.
    pool = [r for r in M.DB_USERS
            if r["tsap_id"] != viewer_id and r.get("gender") == opposite(viewer.get("gender"))]
    strict, values, skipped_only = 0, 0, 0
    skipped_by_field = {"age": 0, "caste": 0, "marital": 0}
    for cand in pool:
        ok, _ = M._evaluate_partner_preferences_match(viewer, prefs, cand)
        outcome = gate_outcome(prefs, cand)
        for key in outcome["skipped"]:
            skipped_by_field[key] += 1
        if ok:
            strict += 1
            continue
        if outcome["value_fail"]:
            values += 1
        else:
            skipped_only += 1
    return {
        "viewer": viewer_id,
        "gender": viewer.get("gender"),
        "pool_opposite": len(pool),
        "strict_pass": strict,
        "widened": prefs_block.get("widened"),
        "relaxed": [s.get("detail") for s in (prefs_block.get("relaxed") or [])],
        "shown": body.get("total"),
        "order_first8": ids[:8],
        "rejected_value_differs": values,
        "rejected_with_no_value_reason": skipped_only,
        "gates_skipped_blank": skipped_by_field,
        "age_band": [prefs.get("age_min"), prefs.get("age_max")],
        "castes": prefs.get("castes"),
        "districts": prefs.get("districts"),
        "marital": prefs.get("marital_statuses"),
    }


with_prefs = [r["tsap_id"] for r in ROWS if r.get("partner_preferences")]
out = {"pool": EXPORT.get("pool"), "viewers": [report(v) for v in with_prefs]}
load(as_data=False)
out["site_pool"] = sum(1 for r in M.DB_USERS if M._is_approved_profile(r))
print(json.dumps(out, indent=1, ensure_ascii=False))

"""The member's caste answer is recorded as an answer, not inferred from a boolean.

caste_no_bar is true whenever castes is empty (the default generator sets it that way),
and the evaluator suppresses the caste check when it is true. So a member who chose
"no caste bar" and a member who never answered the caste question are the same row, and
the second silently gets the permissive behaviour the first asked for. In the live
store that is 3 of 21 rows in a state nobody can audit.

This records which one it was at the moment of the save, and never invents the answer:

  chosen       the member saved at least one community
  no_bar       the member saved no community and asked for no bar
  none_chosen  the member saved no community and did not ask for a bar either
  (no key)     the member has never answered the caste question - absence is unknown,
               and nothing backfills it

The evaluator is NOT changed. caste_no_bar still decides behaviour, exactly as before,
so this file also pins that the new key changes nothing about who matches.

Run: python3 test_preferences_caste_answer.py (from backend/)
"""
import os
import sys
from unittest.mock import patch

os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
# CI runs the backend matrix in the legacy header mode; the write below is a member
# write, so it takes the same mode rather than inventing a CSRF dance for a test.
os.environ["MEMBER_COOKIE_SESSIONS"] = "0"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("prefs-caste-answer")
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

c = TestClient(M.app)
PASS, FAILED = 0, []


def check(name, cond, *extra):
    global PASS
    if cond:
        PASS += 1
        print(f"  ok {name}")
    else:
        FAILED.append(name)
        print(f"  FAIL {name} -> {extra!r}")


def member(tsap, gender="Bride", religion="Hindu"):
    return {"tsap_id": tsap, "full_name": tsap, "phone": "90000" + tsap[-4:], "gender": gender,
            "age": 28, "caste": "Reddy", "religion": religion, "district": "Hyderabad",
            "state": "TS", "marital_status": "Pelli Kaledu", "status": "approved",
            "is_approved": True, "account_status": "active", "created_at": "2026-12-01T09:00:00+00:00"}


M.DB_USERS[:] = [member("OLD1"), member("NEW1"), member("NEW2"), member("NEW3")]


def save(tsap, payload):
    body = dict(payload, tsap_id=tsap)
    response = c.post("/api/profile/preferences", json=body,
                      headers={"X-Tsap-Token": M.sign_token(tsap)})
    return response, (M._find_user(tsap) or {}).get("partner_preferences") or {}


# A row that predates this change: it has preferences but no answer recorded.
M.DB_USERS[0]["partner_preferences"] = {"castes": [], "caste_no_bar": True,
                                        "age_min": 24, "age_max": 30}
status, prefs = save("OLD1", {"age_min": 25, "age_max": 31})
check("A1 a save that does not carry the caste question leaves the answer unknown",
      status.status_code == 200 and "caste_answer" not in prefs, (status.status_code, prefs))
check("A2 and the stored boolean is untouched", prefs.get("caste_no_bar") is True, prefs)

status, prefs = save("NEW1", {"castes": ["Reddy", "Kamma"]})
check("A3 saving communities records the answer as chosen",
      status.status_code == 200 and prefs.get("caste_answer") == "chosen"
      and prefs.get("caste_no_bar") is False, (status.status_code, prefs.get("caste_answer")))

status, prefs = save("NEW2", {"castes": [], "caste_no_bar": True})
check("A4 saving no community with no bar records the answer as no_bar",
      status.status_code == 200 and prefs.get("caste_answer") == "no_bar"
      and prefs.get("caste_no_bar") is True, (status.status_code, prefs.get("caste_answer")))

status, prefs = save("NEW3", {"castes": [], "caste_no_bar": False})
check("A5 saving no community without a bar is a third answer, not no_bar",
      status.status_code == 200 and prefs.get("caste_answer") == "none_chosen"
      and prefs.get("caste_no_bar") is False, (status.status_code, prefs.get("caste_answer")))

# Answering, then changing the answer, must overwrite rather than accumulate.
status, prefs = save("NEW2", {"castes": ["Reddy"]})
check("A6 a later save with communities replaces the recorded answer",
      prefs.get("caste_answer") == "chosen", prefs.get("caste_answer"))

# The evaluator must not have moved: caste_no_bar still suppresses the caste gate, and
# the new key is not consulted at all.
viewer = {"tsap_id": "V1", "gender": "Groom", "religion": "Hindu", "age": 30, "caste": "Reddy"}
candidate = {"tsap_id": "C1", "gender": "Bride", "religion": "Hindu", "age": 28, "caste": "Kamma",
             "marital_status": "Pelli Kaledu"}
for_castes = {"castes": ["Reddy"], "age_min": 24, "age_max": 34}
ok_bar, _ = M._evaluate_partner_preferences_match(viewer, dict(for_castes, caste_no_bar=True), candidate)
ok_strict, _ = M._evaluate_partner_preferences_match(viewer, dict(for_castes, caste_no_bar=False), candidate)
ok_answer_only, _ = M._evaluate_partner_preferences_match(
    viewer, dict(for_castes, caste_no_bar=True, caste_answer="chosen"), candidate)
check("A7 caste_no_bar still decides the gate, exactly as before",
      ok_bar is True and ok_strict is False, (ok_bar, ok_strict))
check("A8 the recorded answer does not change eligibility",
      ok_answer_only is True, ok_answer_only)

print(f"\nCASTE ANSWER: {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

"""A blank marital status is "not stated", and not stated is not a mismatch.

marital_status is one of the three preference gates, and it is empty on 20 of the
21 records in the live store - the rows were created without it. The evaluator's
guard is `if pref_marital and cand_marital:`, so a blank emits no marital check at
all and cannot be counted as missed.

That is correct behaviour and it is currently an accident of a guard clause: a
refactor that drops `and cand_marital`, or that compares a blank against the
preference value, would silently start hiding every member who never stated it.
This file pins the behaviour so that change fails here first.

Run: python3 test_preferences_blank_marital.py (from backend/)
"""
import os
import sys

os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("prefs-blank-marital")
import main as M  # noqa: E402

PASS, FAILED = 0, []


def check(name, cond, *extra):
    global PASS
    if cond:
        PASS += 1
        print(f"  ok {name}")
    else:
        FAILED.append(name)
        print(f"  FAIL {name} -> {extra!r}")


VIEWER = {"tsap_id": "VBLANK1", "gender": "Bride", "age": 30, "caste": "Reddy", "religion": "Hindu",
          "district": "Hyderabad", "state": "TS", "marital_status": "Pelli Kaledu",
          # marital_chosen: the member answered the question. Without it, the stored
          # value is the default the old save route wrote for members who answered
          # nothing, and the gate reads it as unanswered - which is the point of B3's
          # opposite case, so a fixture that means "chose it" has to say so.
          "partner_preferences": {"marital_statuses": ["Never Married"], "marital_chosen": True,
                                  "castes": ["Reddy"], "age_min": 28, "age_max": 36}}
PREFS = VIEWER["partner_preferences"]


def candidate(tsap, marital, caste="Reddy", age=32):
    return {"tsap_id": tsap, "gender": "Groom", "age": age, "dob": "1994-01-01", "caste": caste,
            "religion": "Hindu", "district": "Hyderabad", "state": "TS", "marital_status": marital}


def marital_checks(checks):
    return [c for c in checks if isinstance(c, dict) and c.get("key") == "marital_status"]


blank = candidate("CAND_BLANK", "")
ok_blank, checks_blank = M._evaluate_partner_preferences_match(VIEWER, PREFS, blank)
check("B1 a blank marital status does not exclude the candidate", ok_blank is True, (ok_blank, checks_blank))
check("B2 and no marital check is emitted for it, so it cannot be counted as missed",
      marital_checks(checks_blank) == [], checks_blank)

stated = candidate("CAND_DIVORCED", "Divorced")
ok_stated, checks_stated = M._evaluate_partner_preferences_match(VIEWER, PREFS, stated)
check("B3 a stated status outside the preference still excludes", ok_stated is False,
      (ok_stated, [(c.get("key"), c.get("status")) for c in checks_stated if isinstance(c, dict)]))

canonical = candidate("CAND_PK", "Pelli Kaledu")
ok_canonical, checks_canonical = M._evaluate_partner_preferences_match(VIEWER, PREFS, canonical)
check("B4 the canonical registration value satisfies a 'Never Married' preference", ok_canonical is True,
      (ok_canonical, [(c.get("key"), c.get("status")) for c in checks_canonical if isinstance(c, dict)]))

none_selected = dict(VIEWER, partner_preferences={"castes": ["Reddy"], "age_min": 28, "age_max": 36})
ok_unset, checks_unset = M._evaluate_partner_preferences_match(none_selected, none_selected["partner_preferences"], blank)
check("B5 a member who chose no marital status filters nobody on it",
      ok_unset is True and marital_checks(checks_unset) == [], (ok_unset, checks_unset))

print(f"\nBLANK MARITAL STATUS: {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")

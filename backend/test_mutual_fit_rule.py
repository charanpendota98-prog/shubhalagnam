"""The mutual list's rule, executable: a pair is mutual only when BOTH sides saved a choice.

The list itself is a design, not a route. This file pins the rule it will be built on, so
the build cannot inherit the evaluator's natural answer by accident. That answer is the
trap: `_evaluate_partner_preferences_match` returns True for a side with no saved choices,
because a gate nobody set excludes nobody - which is right for a single-direction check and
wrong for a mutual one. Inherited, it makes a member who saved nothing mutual with the
entire site, and the page tells them a stranger is looking for someone like them.

The first check computes the NAIVE version on purpose and asserts that it includes the
one-sided pair. That is the defect written down rather than hypothesised: it is what the
code does today, and the rest of the file is what must be true instead.
"""
import os
import sys

os.environ.setdefault("APP_ENV", "test")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main as M  # noqa: E402

_passed, _failed = [], []


def check(name, ok, detail=None):
    (_passed if ok else _failed).append(name)
    print(("  ok  " if ok else "  FAIL") + " " + name + ("" if ok else " -> " + repr(detail)))


_viewer = {"tsap_id": "MV8001", "gender": "Male", "caste": "Reddy", "religion": "Hindu",
           "district": "Hyderabad", "age": 30, "marital_status": "Never Married"}
_viewer_prefs = {"castes": ["Kamma"], "age_min": 24, "age_max": 30}
_cand = {"tsap_id": "MV8002", "gender": "Bride", "caste": "Kamma", "religion": "Hindu",
         "district": "Guntur", "age": 26, "marital_status": "Never Married"}
_cand_prefs_empty = {}
_cand_prefs_fit = {"castes": ["Reddy"], "age_min": 28, "age_max": 34}
_cand_prefs_miss = {"castes": ["Balija"]}


def _naive_mutual(a, a_prefs, b, b_prefs):
    """What the code says if the mutual check just calls the evaluator twice."""
    return bool(M._evaluate_partner_preferences_match(a, a_prefs, b)[0]
                and M._evaluate_partner_preferences_match(b, b_prefs, a)[0])


check("the naive two-direction check DOES include a pair whose other side saved nothing",
      _naive_mutual(_viewer, _viewer_prefs, _cand, _cand_prefs_empty) is True,
      "if this ever goes False the evaluator changed and the rule below can be simplified")

check("a pair where one side saved no choices is NOT mutual",
      M._mutual_preference_fit(_viewer, _viewer_prefs, _cand, _cand_prefs_empty) is False,
      getattr(M, "_mutual_preference_fit", "missing"))

check("a pair where both sides fit each other IS mutual",
      M._mutual_preference_fit(_viewer, _viewer_prefs, _cand, _cand_prefs_fit) is True,
      getattr(M, "_mutual_preference_fit", "missing"))

check("a pair where one direction misses is NOT mutual",
      M._mutual_preference_fit(_viewer, _viewer_prefs, _cand, _cand_prefs_miss) is False,
      getattr(M, "_mutual_preference_fit", "missing"))

check("a stored default is not a choice, so a side carrying only defaults is unknown",
      M._mutual_preference_fit(_viewer, _viewer_prefs, _cand,
                               {"marital_statuses": ["Never Married"]}) is False,
      getattr(M, "_mutual_preference_fit", "missing"))

check("a diet of Any is not a choice either",
      M._mutual_preference_fit(_viewer, _viewer_prefs, _cand, {"diet": "Any"}) is False,
      getattr(M, "_mutual_preference_fit", "missing"))

print()
print("MUTUAL FIT RULE: %d passed, %d failed" % (len(_passed), len(_failed)))
if _failed:
    print("FAILED:", _failed)
    sys.exit(1)
print("ALL GREEN")

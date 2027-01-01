"""The completeness percent must not report that a member HAS a withheld birth field.

A member who fills star, rasi and gothram and then withholds them is supposed to be
indistinguishable from a member who never filled them. Every payload obeys that rule; the
completeness score did not, because it was computed from the raw record. GET
/api/matches/{tsap_id} put that percent on a row about ANOTHER member, so a restricted
member's row read 61 where a blank member's read 55 - six points that say "she has them",
which is exactly what the profile payload refuses to say.

GET /api/search/{tsap_id} already passed the viewer. This route did not. The rule is one
rule, stated once in quality.withheld_birth_keys: a field this viewer may not see counts
as not filled.

The last two tests are the control and the pin: the score must still count the fields when
they ARE visible (or equal numbers would only mean the score stopped reading the record),
and the star filter must not match a withheld value (the sibling oracle).
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("TSAP_AUTH_SECRET", "pytest-completeness-" + "s" * 40)
os.environ.setdefault("ADMIN_KEY", "pytest-completeness-" + "a" * 40)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# The grants store resolves to the state directory, so isolation has to happen before the
# modules are imported. Same call, same suite naming as tests/test_birth_hidden_fails_closed.py.
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("completeness-does-not-report-withheld")

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402

CLIENT = TestClient(M.app)

BIRTH = {"star": "Ashwini", "rasi": "Mesha", "gothram": "Kashyapa"}


def _auth(tsap_id):
    return {"x-tsap-token": M.sign_token(tsap_id)}


def bride(tsap_id, **kw):
    base = {"tsap_id": tsap_id, "full_name": "Member " + tsap_id, "gender": "Bride",
            "religion": "Hindu", "age": 27, "caste": "Kamma", "district": "Hyderabad",
            "education": "B.Tech / B.E.", "marital_status": "Never Married",
            "is_approved": True, "is_active": True,
            "created_at": "2026-12-01T10:00:00"}
    base.update(kw)
    return base


def groom(**kw):
    base = {"tsap_id": "ME", "full_name": "Viewer", "gender": "Groom", "religion": "Hindu",
            "age": 29, "caste": "Kamma", "district": "Hyderabad",
            "is_approved": True, "is_active": True,
            "created_at": "2026-11-01T10:00:00"}
    base.update(kw)
    return base


def install(mode=G.MODE_PER_VIEWER):
    """One bride who filled the three keys, one who never did, both on the same setting."""
    M.DB_USERS[:] = [groom(), bride("BR", **BIRTH), bride("BB")]
    M.DB_BLOCKS.clear()
    if hasattr(M, "_reindex_users"):
        M._reindex_users()
    for tid in ("BR", "BB"):
        G.set_setting(tid, G.FIELD_BIRTH, mode)


def matches_rows():
    body = CLIENT.get("/api/matches/ME", headers=_auth("ME")).json()
    return {str(row.get("tsap_id")): row for row in body.get("matches", [])}


def search_ids(payload):
    rows = payload.get("results") or payload.get("profiles") or []
    return [str(row.get("tsap_id")) for row in rows]


def test_the_matches_row_does_not_report_a_withheld_birth_field():
    install()
    rows = matches_rows()
    assert "BR" in rows and "BB" in rows, sorted(rows)
    assert rows["BR"]["quality_percent"] == rows["BB"]["quality_percent"], (
        "a member who withheld her star scored %s and a member who never filled one scored %s"
        % (rows["BR"]["quality_percent"], rows["BB"]["quality_percent"]))


def test_the_profile_route_does_not_report_it_either():
    install()
    seen = CLIENT.get("/api/search/BR", headers=_auth("ME")).json()
    blank = CLIENT.get("/api/search/BB", headers=_auth("ME")).json()
    assert seen["quality"]["percent"] == blank["quality"]["percent"]


def test_the_owner_still_sees_her_own_score_above_the_viewers():
    install()
    own = CLIENT.get("/api/search/BR", headers=_auth("BR")).json()
    seen = CLIENT.get("/api/search/BR", headers=_auth("ME")).json()
    assert own["quality"]["percent"] > seen["quality"]["percent"]


def test_the_score_still_counts_the_fields_when_they_are_visible():
    # The control for the control: with the values public the score must count them, or
    # two equal numbers above would only mean the score stopped reading the record.
    install(mode=G.MODE_PUBLIC)
    rows = matches_rows()
    assert rows["BR"]["quality_percent"] > rows["BB"]["quality_percent"]


def test_the_star_filter_does_not_match_a_withheld_star():
    install()
    params = {"gender": "Bride", "star": "Ashwini", "limit": 50}
    assert "BR" not in search_ids(CLIENT.get("/api/search", params=params, headers=_auth("ME")).json())
    assert "BR" in search_ids(CLIENT.get("/api/search", params=params, headers=_auth("BR")).json())

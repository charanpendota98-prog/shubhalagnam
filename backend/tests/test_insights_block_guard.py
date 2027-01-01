"""A blocked member's comparison must not be readable by the person they blocked.

GET /api/matches/{viewer}/insights/{profile} returned the shared-facts comparison for a
member who had blocked the caller. Every other can-act route refuses in that situation, so
the single 200 was itself the signal that the block existed - and it carried her community,
district and state. The refusal here is the same 404 a missing or unapproved profile gets,
because a different refusal would say "she exists and she blocked you".
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("TSAP_AUTH_SECRET", "pytest-insights-block-" + "s" * 40)
os.environ.setdefault("ADMIN_KEY", "pytest-insights-block-" + "a" * 40)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("insights-block-guard")

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402

CLIENT = TestClient(M.app)


def _auth(tsap_id):
    return {"x-tsap-token": M.sign_token(tsap_id)}


def member(tsap_id, gender, **kw):
    base = {"tsap_id": tsap_id, "full_name": "Member " + tsap_id, "gender": gender,
            "religion": "Hindu", "age": 27, "caste": "Kamma", "district": "Hyderabad",
            "education": "B.Tech / B.E.", "marital_status": "Never Married",
            "is_approved": True, "is_active": True, "status": "approved",
            "created_at": "2026-12-01T10:00:00"}
    base.update(kw)
    return base


def install(blocked=True):
    M.DB_USERS[:] = [member("ME", "Groom"), member("B1", "Bride")]
    M.DB_BLOCKS.clear()
    if blocked:
        M.DB_BLOCKS.append({"owner": "B1", "blocked": "ME", "tsap_id": "B1",
                            "block_id": "ME", "created_at": "2026-12-02T10:00:00"})
    if hasattr(M, "_reindex_users"):
        M._reindex_users()


def test_insights_are_refused_when_the_profile_owner_blocked_the_caller():
    install()
    r = CLIENT.get("/api/matches/ME/insights/B1", headers=_auth("ME"))
    assert r.status_code == 404, (r.status_code, r.text[:300])


def test_insights_still_answer_when_there_is_no_block():
    install(blocked=False)
    r = CLIENT.get("/api/matches/ME/insights/B1", headers=_auth("ME"))
    assert r.status_code == 200, (r.status_code, r.text[:300])

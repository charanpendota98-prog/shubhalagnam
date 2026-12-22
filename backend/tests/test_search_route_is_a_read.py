"""
The search route must not write.

GET /api/v2/search called ESQL.rebuild_search_projection on every request: DELETE FROM
search_projection, then re-INSERT every approved public profile, inside BEGIN IMMEDIATE
under the global lock. That is a write on the endpoint the whole product runs on, so two
members searching at once serialised against each other and a search competed with an
approval - on a single-CPU box.

Measured on the live release 2026-12-21, from one client in one minute: a single anonymous
/api/v2/search answered in 0.764-0.820s against a 0.736s floor (/api/vendors?limit=1), and
two in flight answered in 0.849s and 0.857s. At today's volume - one approved public
profile - the rebuild rewrites one row, so the cost is the transaction and the lock rather
than the data; it grows with the number of approved profiles, which is the number the site
exists to grow.

The projection is maintained where it changes: every mutation funnels through
_persist_core_state, which rebuilds it, and /api/admin/search-v2/rebuild is the manual
override. This test is the thing that notices if the write comes back.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("search-route-is-a-read")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"

from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402
import enterprise_sql as ESQL  # noqa: E402


def _approved(tsap_id: str, phone: str) -> None:
    main.DB_USERS[:] = [u for u in main.DB_USERS if u.get("tsap_id") != tsap_id]
    main.DB_USERS.append({
        "tsap_id": tsap_id,
        "full_name": f"Member {tsap_id}",
        "phone": phone,
        "gender": "Male",
        "age": 29,
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "salary": "₹15 LPA",
        "status": "approved",
        "is_approved": True,
        "account_status": "active",
        "created_at": "2026-12-21T09:00:00+00:00",
    })


def test_a_search_does_not_rebuild_the_projection(monkeypatch):
    """The write must not come back onto the search path."""
    client = TestClient(main.app)
    _approved("PSRCH1", "9000000201")
    main._persist_core_state()          # the write path: this is what keeps the index current

    def _no_write(*args, **kwargs):
        raise AssertionError("a search must not rebuild the projection: it reached a write path")

    monkeypatch.setattr(ESQL, "rebuild_search_projection", _no_write)

    response = client.get("/api/v2/search?limit=5")
    assert response.status_code == 200
    body = response.json()
    assert body.get("success") is True


def test_the_search_still_answers_from_the_projection(monkeypatch):
    """Removing the write must not remove the read: the route still queries the index."""
    client = TestClient(main.app)
    _approved("PSRCH2", "9000000202")
    main._persist_core_state()

    seen = {}
    real = ESQL.query_indexed_search_v2

    def _spy(**kwargs):
        seen.update(kwargs)
        return real(**kwargs)

    monkeypatch.setattr(ESQL, "query_indexed_search_v2", _spy)
    response = client.get("/api/v2/search?limit=5")
    assert response.status_code == 200
    assert seen, "the search route must still query the indexed projection"

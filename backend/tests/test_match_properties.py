"""The four properties that would hurt in production, pinned.

Written because the coverage run reports `backend/matching_engine` at 0%: that
file is a retired compatibility shim (every function returns None), and the
engine a member actually meets is `topmatch` plus `match_fit`. These tests pin
the live path, and each one states a property rather than a shape, so they keep
holding when the engine changes underneath them.

Three properties, in the order they would hurt. A fourth - a hard filter that
excludes everyone returns empty with the engine flag on - belongs to the commit
that puts the engine in the ranker this route calls (topmatch.find_top_matches_v2,
commit bbaf0d85 on the matching branch). It is not true on main and is not
asserted here, because a test that depends on a patch ships with that patch.

  1. A member who has set no preferences gets a defined order, not an error.
  2. A blocked member never appears in anyone's matches.
  3. The same input twice gives the same order, whatever order the pool is in.

The environment is set before `main` is imported, because the app reads its
auth configuration at import. That is the same pattern the rest of this suite
uses, and the gate runs one process per file, so nothing here can leak into
another suite.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("TSAP_AUTH_SECRET", "pytest-match-props-" + "s" * 40)
os.environ.setdefault("ADMIN_KEY", "pytest-match-props-" + "a" * 40)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402
import safety as S  # noqa: E402
import topmatch as TM  # noqa: E402

CLIENT = TestClient(M.app)


def _auth(tsap_id):
    return {"x-tsap-token": M.sign_token(tsap_id)}


def member(tsap_id, **kw):
    base = {"tsap_id": tsap_id, "full_name": "Member " + tsap_id, "gender": "Bride",
            "religion": "Hindu", "age": 27, "caste": "Kamma", "district": "Hyderabad",
            "education": "B.Tech / B.E.", "marital_status": "Never Married",
            "is_approved": True, "is_active": True,
            "created_at": "2026-12-01T10:00:00"}
    base.update(kw)
    return base


def viewer(**kw):
    base = {"tsap_id": "ME", "full_name": "Viewer", "gender": "Groom", "religion": "Hindu",
            "age": 29, "caste": "Kamma", "district": "Hyderabad",
            "is_approved": True, "is_active": True,
            "created_at": "2026-11-01T10:00:00"}
    base.update(kw)
    return base


def _install(users):
    M.DB_USERS[:] = users
    M.DB_BLOCKS.clear()
    if hasattr(M, "_reindex_users"):
        M._reindex_users()


# ---------------------------------------------------------------- property 1

def test_a_member_with_no_preferences_gets_a_defined_order_not_an_error(monkeypatch):
    """Most members have never opened the preferences form. Their list must still
    come back, in an order that is the same for everyone and stable."""
    pool = [member("B1", created_at="2026-12-01T10:00:00"),
            member("B2", created_at="2026-12-03T10:00:00"),
            member("B3", created_at="2026-12-02T10:00:00")]
    for flag in ("0", "1"):
        monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", flag)
        me = viewer()                      # no partner_preferences key at all
        rows = TM.find_top_matches_v2(me, pool, limit=10)
        assert [r["profile"]["tsap_id"] for r in rows] == ["B2", "B3", "B1"], flag
        # And an empty dict is the same thing as absent.
        me_empty = dict(me, partner_preferences={})
        assert ([r["profile"]["tsap_id"] for r in TM.find_top_matches_v2(me_empty, pool, limit=10)]
                == ["B2", "B3", "B1"]), flag


# ---------------------------------------------------------------- property 3

def test_a_blocked_member_never_appears_in_anyones_matches(monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "1")
    _install([viewer(), member("B1"), member("B2")])
    before = CLIENT.get("/api/matches/ME", headers=_auth("ME")).json()
    assert {"B1", "B2"} <= {row["tsap_id"] for row in before["matches"]}

    S.block_user("ME", "B1", "privacy", M.DB_BLOCKS)
    after = CLIENT.get("/api/matches/ME", headers=_auth("ME")).json()
    shown = {row["tsap_id"] for row in after["matches"]}
    assert "B1" not in shown
    assert "B2" in shown          # the block removes one member, not the list


# ---------------------------------------------------------------- property 4

def test_the_same_input_twice_gives_the_same_order(monkeypatch):
    """Order must depend on the data, not on the order the store happens to hold
    rows in. A list that reshuffles between two identical requests is a member
    watching the page change for no reason."""
    pool = [member("B%d" % i, created_at="2026-12-0%dT10:00:00" % (1 + i % 5)) for i in range(1, 8)]
    for flag in ("0", "1"):
        monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", flag)
        first = [r["profile"]["tsap_id"] for r in TM.find_top_matches_v2(viewer(), pool, limit=10)]
        second = [r["profile"]["tsap_id"] for r in TM.find_top_matches_v2(viewer(), pool, limit=10)]
        shuffled = [r["profile"]["tsap_id"]
                    for r in TM.find_top_matches_v2(viewer(), list(reversed(pool)), limit=10)]
        assert first == second, flag
        assert first == shuffled, flag
        assert len(first) == len(pool), flag

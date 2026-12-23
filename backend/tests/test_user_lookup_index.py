"""The exact-ID index is complete at readiness and a miss never scans the store."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("find-user-index")
os.environ.update(APP_ENV="test", TSAP_AUTH_MODE="enforce",
                  TSAP_AUTH_SECRET="synthetic-index-test-secret-" + "x" * 32)
import main as M  # noqa: E402


class IterationProbe(list):
    iterations = 0

    def __iter__(self):
        self.iterations += 1
        return super().__iter__()


def test_missing_id_lookup_never_iterates_the_profile_store(monkeypatch):
    store = IterationProbe([{"tsap_id": "MV900001"}, {"tsap_id": "MV900002"}])
    monkeypatch.setattr(M, "DB_USERS", store)
    monkeypatch.setattr(M, "_USERS_ID_MAP", {})
    monkeypatch.setattr(M, "_ensure_db_initialized", lambda: None)
    assert M._find_user("MV999999") is None
    assert store.iterations == 0, "a lookup miss must not scan DB_USERS"


def test_full_store_rebind_rebuilds_the_id_index(monkeypatch):
    users = [{"tsap_id": "MV910001"}, {"tsap_id": "MV910002"}]
    for name, value in {
        "DB_USERS": [], "DB_INTERESTS": [], "DB_PAYMENTS": [], "DB_OTPS": {},
        "VERIFIED_PHONES": set(), "DB_VIEWS": [], "DB_SAVES": [], "DB_DIGEST": [],
        "DB_REPORTS": [], "DB_BLOCKS": [], "_USERS_ID_MAP": {},
    }.items():
        monkeypatch.setattr(M, name, value)
    monkeypatch.setattr(M.DBSTORE, "load", lambda: {"users": users})

    assert M._rebind_core_from_store() is True
    assert len(M._USERS_ID_MAP) == len(users)
    assert [M._find_user(user["tsap_id"]) for user in users] == users

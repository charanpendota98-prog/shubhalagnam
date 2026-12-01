"""/api/channels cache: same payload as uncached, short TTL, instant invalidation, nothing per-caller."""
import copy
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores("channels-cache")
import chanmap
import main as M
from fastapi.testclient import TestClient

client = TestClient(M.app, raise_server_exceptions=False)


def reset(ttl=60.0):
    M._CHANNELS_CACHE.update(at=0.0, fingerprint=None, payload=None)
    M._CHANNELS_CACHE_TTL_SECONDS = ttl


calls = {"n": 0}
real_build = M._build_channels_directory


def counting_build():
    calls["n"] += 1
    return real_build()


M._build_channels_directory = counting_build
clock = {"t": 1000.0}
M._channels_cache_now = lambda: clock["t"]

# 1. Cached output equals a fresh uncached build, and the build runs once.
reset()
fresh = copy.deepcopy(real_build())
r1 = client.get("/api/channels")
assert r1.status_code == 200
assert r1.json() == fresh, "cached payload must equal an uncached build"
n_after_first = calls["n"]
r2 = client.get("/api/channels")
assert r2.json() == fresh and calls["n"] == n_after_first, "second call must not rebuild"

# 2. Tier filter is derived from the same payload and matches the uncached shape.
tier = next(iter(fresh["channels_by_tier"]))
rt = client.get("/api/channels", params={"tier": tier}).json()
assert rt == {"tier": tier, "channels": fresh["channels_by_tier"][tier],
              "count": len(fresh["channels_by_tier"][tier]), "stats": fresh["stats"]}
assert client.get("/api/channels", params={"tier": "NOPE"}).json() == {
    "tier": "NOPE", "channels": [], "count": 0, "stats": fresh["stats"]}
assert calls["n"] == n_after_first, "tier filters and unknown tiers must not grow or rebuild the cache"

# 3. Nothing per-caller: auth headers and cookies do not change the response.
rc = client.get("/api/channels", headers={"Authorization": "Bearer x", "X-Tsap-Token": "y"},
                cookies={"mv_member_session": "z"})
assert rc.json() == fresh

# 4. TTL: still cached just under the TTL, rebuilt at the TTL.
clock["t"] += 59
client.get("/api/channels")
assert calls["n"] == n_after_first
clock["t"] += 2
client.get("/api/channels")
assert calls["n"] == n_after_first + 1, "must rebuild after the TTL"

# 5. Admin override change shows up immediately, no waiting for the TTL.
key = next(k for k, ch in M.CHANNELS.items() if M.is_public_channel(k))
before = calls["n"]
res = chanmap.set_link(key, telegram_link="https://t.me/cache_test_channel", active=True, note="cache test")
assert res.get("success"), res
body = client.get("/api/channels").json()
assert calls["n"] == before + 1, "override change must invalidate at once"
row = next(c for rows in body["channels_by_tier"].values() for c in rows if c["key"] == key)
assert row["link"] == "https://t.me/cache_test_channel", row["link"]

# 6. TTL 0 disables the cache.
reset(ttl=0)
before = calls["n"]
client.get("/api/channels"); client.get("/api/channels")
assert calls["n"] == before + 2

# 7. A failing build is not cached.
reset()
def boom():
    raise RuntimeError("boom")
M._build_channels_directory = boom
assert client.get("/api/channels").status_code == 500
assert M._CHANNELS_CACHE["payload"] is None
M._build_channels_directory = counting_build
assert client.get("/api/channels").status_code == 200

# 8. TTL env parsing falls back safely.
for raw, want in (("", 60.0), ("30", 30.0), ("0", 0.0), ("abc", 60.0), ("-5", 60.0), ("9999", 60.0)):
    os.environ["CHANNELS_CACHE_TTL_SECONDS"] = raw
    assert M._channels_cache_ttl() == want, (raw, M._channels_cache_ttl())
os.environ.pop("CHANNELS_CACHE_TTL_SECONDS", None)
print("channels cache tests passed")

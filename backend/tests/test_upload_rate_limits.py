"""R10: heavy upload routes need an explicit limiter rule (failing-first for the selfie route)."""
import hardening


def test_register_and_photo_upload_have_explicit_limits():
    assert hardening.RL_RULES.get("POST /api/register") == (12, 3600)
    assert hardening.RL_RULES.get("POST /api/photo/upload") == (20, 3600)


def test_selfie_upload_has_explicit_hourly_limit():
    rule = hardening.RL_RULES.get("POST /api/verify/selfie")
    assert rule is not None, "selfie upload falls back to the default 120/min burst limit"
    assert rule[0] <= 20 and rule[1] >= 3600


def _req(path, ip="203.0.113.7"):
    from starlette.requests import Request
    return Request({"type": "http", "method": "POST", "path": path, "headers": [], "query_string": b"",
                    "client": (ip, 1234), "server": ("test", 80), "scheme": "http"})


def _fresh(monkeypatch):
    monkeypatch.setattr(hardening, "RL_DISABLED", False)
    monkeypatch.setattr(hardening, "dev_mode", lambda: False)
    monkeypatch.setattr(hardening, "_RL_BUCKETS", {})


def test_13th_register_call_from_same_ip_is_limited(monkeypatch):
    _fresh(monkeypatch)
    hits = [hardening.rate_limit_hit(_req("/api/register")) for _ in range(13)]
    assert all(h is None for h in hits[:12])
    assert hits[12] and hits[12]["limit"] == 12


def test_other_ip_not_affected_by_first_ips_limit(monkeypatch):
    _fresh(monkeypatch)
    for _ in range(13):
        hardening.rate_limit_hit(_req("/api/register"))
    assert hardening.rate_limit_hit(_req("/api/register", ip="198.51.100.9")) is None


def test_11th_selfie_upload_is_limited(monkeypatch):
    _fresh(monkeypatch)
    hits = [hardening.rate_limit_hit(_req("/api/verify/selfie")) for _ in range(11)]
    assert all(h is None for h in hits[:10]) and hits[10]

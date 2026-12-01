"""Member session lifetime: 7-day default, env override, expired tokens rejected."""
import os, subprocess, sys, time
from pathlib import Path

HERE = str(Path(__file__).resolve().parent)

CHILD = r"""
import sys, time
sys.path.insert(0, %r)
import hardening as H
print(H.TOKEN_TTL_SECONDS)
tok = H.sign_token("TSAP-TTL-1")
v = H.verify_token(tok)
assert v and v["tsap_id"] == "TSAP-TTL-1"
assert abs(v["exp"] - (int(time.time()) + H.TOKEN_TTL_SECONDS)) <= 5
expired = H.sign_token("TSAP-TTL-1", ttl_seconds=-10)
assert H.verify_token(expired) is None
""" % HERE


def run(value):
    env = dict(os.environ)
    env.pop("TSAP_TOKEN_TTL_HOURS", None)
    if value is not None:
        env["TSAP_TOKEN_TTL_HOURS"] = value
    out = subprocess.run([sys.executable, "-c", CHILD], env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-800:]
    return int(out.stdout.strip().splitlines()[-1])


def test_token_ttl_configuration():
    assert run(None) == 168 * 3600, "default must be 7 days"
    assert run("") == 168 * 3600
    assert run("24") == 24 * 3600, "env override"
    assert run("abc") == 168 * 3600, "garbage falls back"
    assert run("0") == 168 * 3600, "out of range falls back"
    assert run("99999") == 168 * 3600, "above 30 days falls back"
    assert run("1") == 3600, "lower bound valid"
    assert run("720") == 720 * 3600, "upper bound valid"


if __name__ == "__main__":
    test_token_ttl_configuration()
    print("token ttl tests passed")

"""CCAvenue + PhonePe webhook receivers: signature-verified, test mode, flag OFF.
Forged webhooks must be rejected; nothing fulfills. Disposable fixture; main is
imported inside the fixture after store isolation; gateway flags/secrets are
monkeypatched per test so no env leaks between tests."""
from __future__ import annotations

import base64
import hashlib
import copy
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))


@pytest.fixture(scope="module")
def M():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("gateway-webhooks")
    import main
    return main


@pytest.fixture
def api(M, monkeypatch):
    import paypro
    from fastapi.testclient import TestClient
    monkeypatch.setenv("PAY_GATEWAY_WEBHOOKS_ENABLED", "true")
    monkeypatch.setenv("PHONEPE_WEBHOOK_USERNAME", "whuser")
    monkeypatch.setenv("PHONEPE_WEBHOOK_PASSWORD", "whpass")
    monkeypatch.setenv("PHONEPE_SALT_KEY", "test-salt-key")
    monkeypatch.setenv("PHONEPE_SALT_INDEX", "1")
    monkeypatch.setenv("CCAVENUE_WORKING_KEY", "test-working-key-123")
    events_before = list(paypro.PAY_GW_EVENTS)
    orders_before = list(paypro.PAY_ORDERS)
    paypro.PAY_ORDERS.append({"id": "CCA-2", "tsap_id": "TESTUSER2", "final_amount": 499.00,
                              "status": "pending", "purpose": "credits"})
    paypro.PAY_ORDERS.append({"id": "CCA-1", "tsap_id": "TESTUSER1", "final_amount": 499.00,
                              "status": "pending", "purpose": "credits"})
    yield TestClient(M.app)
    paypro.PAY_GW_EVENTS[:] = events_before
    paypro.PAY_ORDERS[:] = orders_before
    paypro.CCAVENUE_STATUS_CHECK = None


def _pp_auth(user="whuser", pw="whpass"):
    return hashlib.sha256(f"{user}:{pw}".encode()).hexdigest()


def _pp_xverify(raw: bytes, salt="test-salt-key", index="1"):
    return hashlib.sha256(base64.b64encode(raw) + salt.encode()).hexdigest() + "###" + index


def _cca_encrypt(plain: str, wk="test-working-key-123") -> str:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    key = hashlib.md5(wk.encode()).digest()
    iv = bytes(range(16))
    pad = 16 - len(plain.encode()) % 16
    data = plain.encode() + bytes([pad]) * pad
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return (enc.update(data) + enc.finalize()).hex()


# --- flag OFF: routes hidden ------------------------------------------------

def test_routes_are_404_while_the_flag_is_off(M, monkeypatch):
    import paypro  # noqa
    from fastapi.testclient import TestClient
    monkeypatch.setenv("PAY_GATEWAY_WEBHOOKS_ENABLED", "")
    c = TestClient(M.app)
    # Deep copies: orders are updated in place (po["status"] = ...), so a shallow
    # list copy would not notice a field write.
    events_before = copy.deepcopy(list(paypro.PAY_GW_EVENTS))
    orders_before = copy.deepcopy(list(paypro.PAY_ORDERS))
    assert c.post("/api/pay/webhook/phonepe", content=b"{}").status_code == 404
    assert c.post("/api/pay/webhook/ccavenue", data={"encResp": "00"}).status_code == 404
    # A hidden route must leave no trace: no event recorded, no order added, removed or changed.
    # (Invariant guard: no webhook path writes these today.)
    assert list(paypro.PAY_GW_EVENTS) == events_before
    assert list(paypro.PAY_ORDERS) == orders_before


# --- PhonePe -----------------------------------------------------------------

def test_phonepe_forged_authorization_is_401(api):
    import json as _j
    body = _j.dumps({"event": "pg.order.completed", "payload": {"state": "COMPLETED", "orderId": "O1"}}).encode()
    r = api.post("/api/pay/webhook/phonepe", content=body,
                 headers={"Authorization": _pp_auth("whuser", "wrongpass")})
    assert r.status_code == 401
    r = api.post("/api/pay/webhook/phonepe", content=body)
    assert r.status_code == 401


def test_phonepe_forged_xverify_is_401(api):
    import json as _j
    body = _j.dumps({"event": "pg.order.completed", "payload": {"state": "COMPLETED"}}).encode()
    forged = _pp_xverify(body, salt="attacker-salt")
    assert api.post("/api/pay/webhook/phonepe", content=body, headers={"X-VERIFY": forged}).status_code == 401
    tampered = _pp_xverify(body) 
    body2 = body.replace(b"COMPLETED", b"FAILED    ")
    assert api.post("/api/pay/webhook/phonepe", content=body2, headers={"X-VERIFY": tampered}).status_code == 401


def test_phonepe_valid_authorization_is_recorded_not_fulfilled(api):
    import json as _j
    import paypro
    body = _j.dumps({"event": "pg.order.completed",
                     "payload": {"state": "COMPLETED", "orderId": "PP-ORDER-1"}}).encode()
    r = api.post("/api/pay/webhook/phonepe", content=body, headers={"Authorization": _pp_auth()})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["success"] and d["recorded"] and d["fulfilled"] is False
    assert d["state"] == "COMPLETED"
    assert any(e["gateway"] == "phonepe" and e["ref"] == "PP-ORDER-1" for e in paypro.PAY_GW_EVENTS)


def test_phonepe_valid_xverify_is_accepted(api):
    import json as _j
    body = _j.dumps({"type": "PAYMENT_SUCCESS", "payload": {"merchantTransactionId": "TX-9"}}).encode()
    r = api.post("/api/pay/webhook/phonepe", content=body, headers={"X-VERIFY": _pp_xverify(body)})
    assert r.status_code == 200, r.text


# --- CCAvenue ----------------------------------------------------------------

def test_ccavenue_forged_encresp_is_401(api):
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": "deadbeef"}).status_code == 401
    good = _cca_encrypt("order_id=A1&order_status=Success&amount=99.00&currency=INR")
    tampered = good[:-2] + ("00" if not good.endswith("00") else "11")
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": tampered}).status_code == 401
    wrong_key = _cca_encrypt("order_id=A1&order_status=Success", wk="attacker-key")
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": wrong_key}).status_code == 401


def test_ccavenue_valid_encresp_is_recorded_not_fulfilled(api):
    import paypro
    enc = _cca_encrypt("order_id=CCA-1&order_status=Success&amount=499.00&currency=INR&tracking_id=110012345678")
    r = api.post("/api/pay/webhook/ccavenue", data={"encResp": enc})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["success"] and d["recorded"] and d["fulfilled"] is False
    assert d["order_id"] == "CCA-1" and d["order_status"] == "Success"
    assert any(e["gateway"] == "ccavenue" and e["ref"] == "CCA-1" for e in paypro.PAY_GW_EVENTS)


def test_ccavenue_empty_order_id_is_400(api):
    enc = _cca_encrypt("order_status=Success&amount=499.00&currency=INR")
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": enc}).status_code == 400


def test_ccavenue_unknown_order_is_ignored_not_recorded(api):
    import paypro
    enc = _cca_encrypt("order_id=NO-SUCH-ORDER&order_status=Success&amount=1.00&currency=INR")
    r = api.post("/api/pay/webhook/ccavenue", data={"encResp": enc})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d.get("ignored") is True and d.get("recorded") is False
    assert not any(e["ref"] == "NO-SUCH-ORDER" for e in paypro.PAY_GW_EVENTS)


def test_ccavenue_cbc_bit_flip_cannot_rewrite_the_amount(api):
    """Arena R314-1 B1: CBC is malleable. Flipping one byte in the ciphertext
    block before the amount block rewrites the decrypted amount; the receiver
    must reject it because it no longer matches the stored order."""
    plain = "order_id=CCA-1&order_status=Success&amount=499.00&currency=INR"
    enc = _cca_encrypt(plain)
    raw = bytearray.fromhex(enc)
    # block layout: "order_id=CCA-1&o" | "rder_status=Succ" | "ess&amount=499.0" | "0&currency=INR"+pad.
    # CBC: flipping a bit in ciphertext block 1 flips the same bit in plaintext
    # block 2. '4' ^ 0x01 = '5', so this rewrites amount 499.00 -> 599.00 while
    # every other byte still decrypts "authentically".
    raw[27] ^= 0x01
    r = api.post("/api/pay/webhook/ccavenue", data={"encResp": raw.hex()})
    assert r.status_code in (400, 401), r.status_code
    import paypro
    assert not any(e["detail"].get("amount") == "599.00" for e in paypro.PAY_GW_EVENTS)


def test_ccavenue_amount_mismatch_is_401(api):
    enc = _cca_encrypt("order_id=CCA-1&order_status=Success&amount=999.00&currency=INR")
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": enc}).status_code == 401


def test_non_ascii_headers_are_401_not_500(api):
    import json as _j
    body = _j.dumps({"event": "pg.order.completed", "payload": {"state": "COMPLETED"}}).encode()
    # raw non-ASCII bytes reach ASGI as latin-1 strs; the compare must not 500
    r = api.post("/api/pay/webhook/phonepe", content=body,
                 headers={b"Authorization": b"\xff\xfe-not-ascii"})
    assert r.status_code == 401, r.status_code
    r = api.post("/api/pay/webhook/phonepe", content=body,
                 headers={b"X-VERIFY": b"\xff\xfe###1"})
    assert r.status_code == 401, r.status_code


def test_signed_non_object_body_is_400_not_500(api):
    body = b'["not", "an", "object"]'
    r = api.post("/api/pay/webhook/phonepe", content=body,
                 headers={"Authorization": _pp_auth()})
    assert r.status_code == 400, r.status_code


def test_ccavenue_notification_is_unverified_without_status_check(api):
    import paypro
    enc = _cca_encrypt("order_id=CCA-1&order_status=Success&amount=499.00&currency=INR")
    d = api.post("/api/pay/webhook/ccavenue", data={"encResp": enc}).json()
    assert d["recorded"] and d["verified"] is False and d["fulfilled"] is False
    assert paypro.PAY_GW_EVENTS[-1]["detail"]["verified"] is False


def test_ccavenue_order_swap_is_not_verified(api):
    """Arena R314-2 B2: flip a bit so order_id CCA-1 becomes CCA-2 (same amount).
    The gateway status API says only CCA-1 is paid, so CCA-2 must not verify."""
    import paypro
    paypro.CCAVENUE_STATUS_CHECK = lambda oid: (
        {"order_status": "Success", "amount": "499.00", "currency": "INR"} if oid == "CCA-1"
        else {"order_status": "Unsuccessful", "amount": "499.00", "currency": "INR"})
    plain = "junk=aaaaaaaaaaaa&order_id=CCA-1&order_status=Success&amount=499.00&currency=INR"
    idx = plain.index("CCA-1") + 4          # the digit
    assert idx >= 16
    raw = bytearray.fromhex(_cca_encrypt(plain))
    raw[idx - 16] ^= ord("1") ^ ord("2")    # CBC: rewrites that plaintext byte; previous block turns to junk
    r = api.post("/api/pay/webhook/ccavenue", data={"encResp": raw.hex()})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["order_id"] == "CCA-2" and d["verified"] is False   # swap landed, status API refuses it
    assert not any(e["detail"].get("verified") and e["ref"] == "CCA-2" for e in paypro.PAY_GW_EVENTS)


def test_ccavenue_verified_only_when_status_api_confirms(api):
    import paypro
    enc = _cca_encrypt("order_id=CCA-1&order_status=Success&amount=499.00&currency=INR")
    paypro.CCAVENUE_STATUS_CHECK = lambda oid: {"order_status": "Success", "amount": "499.00", "currency": "INR"}
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": enc}).json()["verified"] is True
    paypro.CCAVENUE_STATUS_CHECK = lambda oid: {"order_status": "Failure", "amount": "499.00", "currency": "INR"}
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": enc}).json()["verified"] is False
    def boom(oid): raise RuntimeError("gateway down")
    paypro.CCAVENUE_STATUS_CHECK = boom
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": enc}).json()["verified"] is False


def test_ccavenue_missing_currency_is_401(api):
    enc = _cca_encrypt("order_id=CCA-1&order_status=Success&amount=499.00")
    assert api.post("/api/pay/webhook/ccavenue", data={"encResp": enc}).status_code == 401

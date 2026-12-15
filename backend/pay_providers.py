"""Provider-agnostic payment adapters for the paid membership checkout.

One interface, one registry. Everything a specific gateway needs (how a payment
is started, how a browser return is authenticated, how a webhook is verified,
how the gateway's own status API is read, how a refund is issued) lives in an
adapter here. ``membership_checkout.py`` never branches on a provider name, so
whichever gateway gets approved, the checkout state machine does not change.

Every adapter returns plain dicts with the same keys:

  create_payment(...)  -> {"ok", "provider_order_id", "amount_paise",
                           "currency", "checkout": {...}}
  verify_return(...)   -> {"ok", "reason", "provider_order_id",
                           "provider_payment_id", "amount_paise", "currency",
                           "status"}
  parse_webhook(...)   -> same keys as verify_return plus "event"
  fetch_status(...)    -> {"ok", "reason", "status", "amount_paise", "currency",
                           "provider_order_id"}
  refund(...)          -> {"ok", "reason", "refund_id"}

``status`` is one of: captured, pending, failed, refunded, unverified. Only
``captured`` may fulfill a membership.

Nothing here creates an account, holds a credential, or charges anyone: a
provider with no credentials configured fails closed with
``ProviderNotConfigured``, which the routes turn into "checkout not available".
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from typing import Any, Dict, List, Optional

DEFAULT_SITE_URL = "https://manavivaha.in"
CAPTURED = "captured"
PENDING = "pending"
FAILED = "failed"
REFUNDED = "refunded"
UNVERIFIED = "unverified"

# Recorded mock-provider activity. Tests seed and read this; it never exists in
# production because the mock provider refuses to run there.
MOCK_PAYMENTS: Dict[str, Dict[str, Any]] = {}
MOCK_REFUNDS: List[Dict[str, Any]] = []


class ProviderNotConfigured(Exception):
    """The adapter cannot start or check a payment with the current environment."""

    def __init__(self, provider: str, missing: Optional[List[str]] = None, note: str = ""):
        self.provider = provider
        self.missing = list(missing or [])
        self.note = note
        super().__init__("%s not configured: %s" % (provider, ", ".join(self.missing) or note))


def site_url() -> str:
    return (os.getenv("SITE_URL", DEFAULT_SITE_URL).strip() or DEFAULT_SITE_URL).rstrip("/")


def _env(name: str) -> str:
    return str(os.getenv(name, "")).strip()


def _production() -> bool:
    return _env("APP_ENV").lower() in {"prod", "production", "live"}


def _equal(a: str, b: str) -> bool:
    try:
        return hmac.compare_digest(str(a).encode("ascii"), str(b).encode("ascii"))
    except (UnicodeEncodeError, AttributeError, TypeError):
        return False


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# mock: a full adapter with no network and no money. Tests and sandbox demos.
# ---------------------------------------------------------------------------
class MockProvider:
    """Deterministic stand-in provider.

    Signature scheme: hex HMAC-SHA256 over
    ``order_ref|payment_id|status|amount_paise`` with ``MEMBERSHIP_MOCK_SECRET``.
    The signed payload includes the amount, so a tampered amount is a signature
    failure exactly like a real gateway. A test that needs the gateway to report
    a wrong amount signs that payload with the real secret.
    """

    name = "mock"
    supports_refund = True

    def __init__(self) -> None:
        self.secret = _env("MEMBERSHIP_MOCK_SECRET")
        if not self.secret:
            raise ProviderNotConfigured("mock", ["MEMBERSHIP_MOCK_SECRET"])
        if _production():
            raise ProviderNotConfigured(
                "mock", note="the mock provider refuses to run in production")

    def _sign(self, order_ref: str, payment_id: str, status: str, amount_paise: int) -> str:
        payload = "%s|%s|%s|%s" % (order_ref, payment_id, status, int(amount_paise))
        return hmac.new(self.secret.encode("utf-8"), payload.encode("utf-8"),
                        hashlib.sha256).hexdigest()

    def create_payment(self, *, order_ref: str, amount_paise: int, currency: str,
                       description: str = "", return_url: str = "",
                       notes: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        provider_order_id = "mockord_" + secrets.token_hex(8)
        MOCK_PAYMENTS[provider_order_id] = {"status": PENDING, "amount_paise": int(amount_paise),
                                            "currency": currency, "order_ref": order_ref,
                                            "payment_id": ""}
        return {"ok": True, "provider_order_id": provider_order_id,
                "amount_paise": int(amount_paise), "currency": currency,
                "checkout": {"kind": "mock", "provider_order_id": provider_order_id,
                             "amount_paise": int(amount_paise), "currency": currency,
                             "description": description}}

    def verify_return(self, *, order_ref: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        d = payload or {}
        payment_id = str(d.get("payment_id", "") or "").strip()
        status = str(d.get("status", "") or "").strip().lower()
        try:
            amount = int(d.get("amount_paise"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "amount_missing", "status": FAILED}
        expected = self._sign(order_ref, payment_id, status, amount)
        if not payment_id or not _equal(str(d.get("signature", "")), expected):
            return {"ok": False, "reason": "bad_signature", "status": FAILED}
        MOCK_PAYMENTS[payment_id] = {"status": status, "amount_paise": amount,
                                     "currency": str(d.get("currency", "INR") or "INR"),
                                     "order_ref": order_ref}
        return {"ok": True, "reason": "", "provider_order_id": str(d.get("provider_order_id", "")),
                "provider_payment_id": payment_id, "amount_paise": amount,
                "currency": str(d.get("currency", "INR") or "INR"), "status": status}

    def parse_webhook(self, *, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        signature = str((headers or {}).get("x-mock-signature", "") or "")
        expected = hmac.new(self.secret.encode("utf-8"), raw_body or b"",
                            hashlib.sha256).hexdigest()
        if not _equal(signature, expected):
            return {"ok": False, "reason": "bad_signature", "status": FAILED}
        try:
            body = json.loads((raw_body or b"{}").decode("utf-8") or "{}")
        except Exception:
            return {"ok": False, "reason": "bad_body", "status": FAILED}
        if not isinstance(body, dict):
            return {"ok": False, "reason": "bad_body", "status": FAILED}
        payment_id = str(body.get("payment_id", "") or "")
        order_ref = str(body.get("order_ref", "") or "")
        status = str(body.get("status", "") or "").strip().lower()
        try:
            amount = int(body.get("amount_paise"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "amount_missing", "status": FAILED}
        MOCK_PAYMENTS[payment_id] = {"status": status, "amount_paise": amount,
                                     "currency": str(body.get("currency", "INR") or "INR"),
                                     "order_ref": order_ref}
        return {"ok": True, "reason": "", "event": str(body.get("event", "") or ""),
                "provider_order_id": str(body.get("provider_order_id", "") or ""),
                "provider_payment_id": payment_id, "amount_paise": amount,
                "currency": str(body.get("currency", "INR") or "INR"), "status": status}

    def fetch_status(self, *, provider_payment_id: str) -> Dict[str, Any]:
        rec = MOCK_PAYMENTS.get(str(provider_payment_id or ""))
        if not rec:
            return {"ok": False, "reason": "unknown_payment", "status": ""}
        return {"ok": True, "reason": "", "status": rec.get("status", ""),
                "amount_paise": rec.get("amount_paise"), "currency": rec.get("currency"),
                "provider_order_id": rec.get("order_ref", "")}

    def refund(self, *, provider_payment_id: str, amount_paise: int, reason: str = "") -> Dict[str, Any]:
        rec = MOCK_PAYMENTS.get(str(provider_payment_id or ""))
        if not rec:
            return {"ok": False, "reason": "unknown_payment"}
        refund_id = "mockrefund_" + secrets.token_hex(6)
        rec["status"] = REFUNDED
        MOCK_REFUNDS.append({"refund_id": refund_id, "payment_id": provider_payment_id,
                             "amount_paise": int(amount_paise), "reason": reason})
        return {"ok": True, "reason": "", "refund_id": refund_id}


# ---------------------------------------------------------------------------
# razorpay: the gateway whose integration this codebase already proved in test
# mode. Kept as the reference adapter: its shape is what the others must match.
# ---------------------------------------------------------------------------
class RazorpayProvider:
    name = "razorpay"
    supports_refund = True

    def __init__(self) -> None:
        import paypro as PP  # lazy: one source of truth for the key names
        self.key_id = PP._key_id()
        self.key_secret = PP._secret()
        if not self.key_id or not self.key_secret:
            raise ProviderNotConfigured("razorpay", ["RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"])

    def create_payment(self, *, order_ref: str, amount_paise: int, currency: str,
                       description: str = "", return_url: str = "",
                       notes: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        import requests  # lazy
        payload = {"amount": int(amount_paise), "currency": currency,
                   "receipt": order_ref[:40],
                   "notes": dict(notes or {}, pay_order=order_ref)}
        try:
            r = requests.post("https://api.razorpay.com/v1/orders",
                              auth=(self.key_id, self.key_secret), json=payload, timeout=15)
        except Exception as e:
            return {"ok": False, "reason": "provider_unreachable", "error": str(e)[:120]}
        if r.status_code not in (200, 201):
            return {"ok": False, "reason": "provider_rejected", "status_code": r.status_code}
        try:
            j = r.json()
        except Exception:
            return {"ok": False, "reason": "provider_bad_response"}
        if not j.get("id") or int(j.get("amount", 0) or 0) != int(amount_paise):
            return {"ok": False, "reason": "provider_amount_mismatch"}
        return {"ok": True, "provider_order_id": str(j["id"]), "amount_paise": int(amount_paise),
                "currency": currency,
                "checkout": {"kind": "razorpay_script", "key_id": self.key_id,
                             "provider_order_id": str(j["id"]),
                             "amount_paise": int(amount_paise), "currency": currency,
                             "description": description}}

    def verify_return(self, *, order_ref: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Checkout return: HMAC(order|payment) then the provider's own status.

        A signed return proves who signed it, not that the money was captured or
        that the amount matches this order, so the payment entity is re-read from
        the gateway and every field is compared before anything is granted.
        """
        d = payload or {}
        provider_order_id = str(d.get("razorpay_order_id", "") or "")
        payment_id = str(d.get("razorpay_payment_id", "") or "")
        signature = str(d.get("razorpay_signature", "") or "")
        if not provider_order_id or not payment_id or not signature:
            return {"ok": False, "reason": "fields_missing", "status": FAILED}
        expected = hmac.new(self.key_secret.encode(), ("%s|%s" % (provider_order_id, payment_id)).encode(),
                            hashlib.sha256).hexdigest()
        if not _equal(signature, expected):
            return {"ok": False, "reason": "bad_signature", "status": FAILED}
        remote = self.fetch_status(provider_payment_id=payment_id)
        if not remote.get("ok"):
            return {"ok": False, "reason": remote.get("reason", "status_unavailable"),
                    "status": PENDING, "provider_payment_id": payment_id}
        return {"ok": True, "reason": "", "provider_order_id": remote.get("provider_order_id", ""),
                "provider_payment_id": payment_id, "amount_paise": remote.get("amount_paise"),
                "currency": remote.get("currency"), "status": remote.get("status", "")}

    def parse_webhook(self, *, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        import paypro as PP
        signature = str((headers or {}).get("x-razorpay-signature", "") or "")
        if not PP.verify_webhook_signature(raw_body, signature):
            return {"ok": False, "reason": "bad_signature", "status": FAILED}
        try:
            event = json.loads((raw_body or b"{}").decode("utf-8") or "{}")
        except Exception:
            return {"ok": False, "reason": "bad_body", "status": FAILED}
        name = str((event or {}).get("event", "") or "")
        payload = (event or {}).get("payload", {}) or {}
        payment_ent = ((payload.get("payment") or {}).get("entity") or {})
        order_ent = ((payload.get("order") or {}).get("entity") or {})
        ent = payment_ent or order_ent
        status_map = {"payment.captured": CAPTURED, "order.paid": CAPTURED,
                      "payment.authorized": PENDING, "payment.failed": FAILED}
        status = status_map.get(name, "")
        if not status:
            return {"ok": True, "reason": "ignored_event", "event": name, "status": PENDING,
                    "provider_order_id": "", "provider_payment_id": ""}
        if name == "payment.failed":
            status = FAILED
        return {"ok": True, "reason": "", "event": name,
                "provider_order_id": str(ent.get("order_id", "") or order_ent.get("id", "") or ""),
                "provider_payment_id": str(payment_ent.get("id", "") or ""),
                "amount_paise": ent.get("amount"), "currency": str(ent.get("currency", "") or ""),
                "status": status}

    def fetch_status(self, *, provider_payment_id: str) -> Dict[str, Any]:
        import requests  # lazy
        try:
            r = requests.get("https://api.razorpay.com/v1/payments/%s" % provider_payment_id,
                             auth=(self.key_id, self.key_secret), timeout=12)
            j = r.json() if r.status_code == 200 else {}
        except Exception as e:
            return {"ok": False, "reason": "provider_unreachable", "error": str(e)[:120], "status": ""}
        if not isinstance(j, dict) or not j.get("id"):
            return {"ok": False, "reason": "status_unavailable", "status": ""}
        provider_status = str(j.get("status", "") or "")
        return {"ok": True, "reason": "", "status": CAPTURED if provider_status == "captured" else provider_status,
                "amount_paise": j.get("amount"), "currency": str(j.get("currency", "") or ""),
                "provider_order_id": str(j.get("order_id", "") or "")}

    def refund(self, *, provider_payment_id: str, amount_paise: int, reason: str = "") -> Dict[str, Any]:
        import paypro as PP
        res = PP.razorpay_refund(provider_payment_id, int(amount_paise) // 100, reason)
        if not res.get("ok"):
            return {"ok": False, "reason": res.get("reason", "refund_failed"),
                    "message": res.get("message_telugu", "")}
        return {"ok": True, "reason": "", "refund_id": str(res.get("refund_id", ""))}


# ---------------------------------------------------------------------------
# phonepe: webhook verification already exists in paypro (PR #314). Starting a
# payment needs the merchant credentials and PhonePe's token flow, so it fails
# closed until those exist.
# ---------------------------------------------------------------------------
class PhonePeProvider:
    name = "phonepe"
    supports_refund = False

    def __init__(self) -> None:
        missing = [k for k in ("PHONEPE_CLIENT_ID", "PHONEPE_CLIENT_SECRET") if not _env(k)]
        self.ready = not missing
        self.missing = missing

    def create_payment(self, *, order_ref: str, amount_paise: int, currency: str,
                       description: str = "", return_url: str = "",
                       notes: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        raise ProviderNotConfigured("phonepe", self.missing or ["PHONEPE_PAY_ENDPOINT"],
                                    note="starting a payment needs the merchant token flow")

    def verify_return(self, *, order_ref: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {"ok": False, "reason": "return_url_not_used", "status": UNVERIFIED}

    def parse_webhook(self, *, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        import paypro as PP
        h = headers or {}
        authorized = (PP.verify_phonepe_authorization(str(h.get("authorization", "") or ""))
                      or PP.verify_phonepe_xverify(raw_body or b"", str(h.get("x-verify", "") or "")))
        if not authorized:
            return {"ok": False, "reason": "bad_signature", "status": FAILED}
        try:
            body = json.loads((raw_body or b"{}").decode("utf-8") or "{}")
        except Exception:
            return {"ok": False, "reason": "bad_body", "status": FAILED}
        payload = (body or {}).get("payload", {}) or {}
        state = str(payload.get("state", "") or "").upper()
        status = {"COMPLETED": CAPTURED, "SUCCESS": CAPTURED,
                  "FAILED": FAILED, "EXPIRED": FAILED}.get(state, PENDING)
        return {"ok": True, "reason": "", "event": str((body or {}).get("event", "") or ""),
                "provider_order_id": str(payload.get("orderId", "") or payload.get("merchantOrderId", "") or ""),
                "provider_payment_id": str(payload.get("transactionId", "") or ""),
                "amount_paise": payload.get("amount"), "currency": "INR", "status": status}

    def fetch_status(self, *, provider_payment_id: str) -> Dict[str, Any]:
        raise ProviderNotConfigured("phonepe", self.missing or ["PHONEPE_STATUS_ENDPOINT"],
                                    note="status check needs the merchant token flow")

    def refund(self, *, provider_payment_id: str, amount_paise: int, reason: str = "") -> Dict[str, Any]:
        raise ProviderNotConfigured("phonepe", ["PHONEPE_REFUND_ENDPOINT"],
                                    note="refunds need the merchant token flow")


# ---------------------------------------------------------------------------
# ccavenue: the notification payload carries no MAC (AES-CBC with a fixed
# public IV), so a notification can never by itself prove a payment. It is
# treated as unverified until a server-to-server status check confirms it.
# ---------------------------------------------------------------------------
class CcavenueProvider:
    name = "ccavenue"
    supports_refund = False

    def __init__(self) -> None:
        missing = [k for k in ("CCAVENUE_MERCHANT_ID", "CCAVENUE_ACCESS_CODE", "CCAVENUE_WORKING_KEY")
                   if not _env(k)]
        self.ready = not missing
        self.missing = missing

    def create_payment(self, *, order_ref: str, amount_paise: int, currency: str,
                       description: str = "", return_url: str = "",
                       notes: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        raise ProviderNotConfigured("ccavenue", self.missing,
                                    note="the hosted form needs the merchant id and access code")

    def verify_return(self, *, order_ref: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {"ok": False, "reason": "return_url_not_used", "status": UNVERIFIED}

    def parse_webhook(self, *, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        import paypro as PP
        # The notification arrives form-encoded as encResp; a JSON body with the
        # same field is also accepted so the route stays provider-agnostic.
        from urllib.parse import parse_qsl
        text = (raw_body or b"").decode("utf-8", "replace")
        body = {}
        try:
            body = json.loads(text or "{}")
        except Exception:
            body = dict(parse_qsl(text))
        if not isinstance(body, dict):
            return {"ok": False, "reason": "bad_body", "status": FAILED}
        enc = str((body or {}).get("encResp", "") or "")
        if not enc:
            return {"ok": False, "reason": "encresp_missing", "status": FAILED}
        try:
            res = PP.handle_ccavenue_webhook(enc)
        except ValueError:
            return {"ok": False, "reason": "bad_signature", "status": FAILED}
        if res.get("reason") == "content_mismatch":
            return {"ok": False, "reason": "content_mismatch", "status": FAILED}
        verified = bool(res.get("verified"))
        return {"ok": True, "reason": "", "event": "order_status",
                "provider_order_id": str(res.get("order_id", "") or ""),
                "provider_payment_id": "",
                "amount_paise": None, "currency": "INR",
                "status": CAPTURED if verified else UNVERIFIED}

    def fetch_status(self, *, provider_payment_id: str) -> Dict[str, Any]:
        raise ProviderNotConfigured("ccavenue", self.missing or ["CCAVENUE_STATUS_ENDPOINT"],
                                    note="CCAvenue needs its status API to verify a payment")

    def refund(self, *, provider_payment_id: str, amount_paise: int, reason: str = "") -> Dict[str, Any]:
        raise ProviderNotConfigured("ccavenue", ["CCAVENUE_REFUND_ENDPOINT"],
                                    note="refunds are not built for this adapter yet")


_ADAPTERS = {
    "mock": MockProvider,
    "razorpay": RazorpayProvider,
    "phonepe": PhonePeProvider,
    "ccavenue": CcavenueProvider,
}


def provider_names() -> List[str]:
    return sorted(_ADAPTERS)


def get_provider(name: str):
    """Return an adapter instance, or raise ProviderNotConfigured."""
    key = str(name or "").strip().lower()
    factory = _ADAPTERS.get(key)
    if not factory:
        raise ProviderNotConfigured(key or "(empty)", note="unknown provider")
    return factory()

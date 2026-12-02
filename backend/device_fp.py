"""Pseudonymous device fingerprint for the referral fraud gate (plan v2.3,
build step 6b).

One pure function: hash the client-stable request headers into an opaque
device hash. Stored only (member profile at registration, pay order at
checkout); never returned in any API response and never logged with a
member id. The referral gate (referral_attribute) compares hashes for
equality only - the hash is not reversible and carries no raw header data.

The hash is a same-device SIGNAL, not an identity: browser upgrades or
header drift change it, and a changed hash must never convict (the gate
already treats a missing hash as "cannot compare"). Collisions are a
review signal, never proof.
"""
from __future__ import annotations

import hashlib

_HEADERS = ("user-agent", "sec-ch-ua", "sec-ch-ua-platform", "accept-language")


def device_hash_from_headers(headers) -> str:
    """sha256 over the client-stable headers, 24 hex chars; "" when there is
    no user-agent (nothing stable to hash). Headers may be any mapping with
    case-insensitive .get (Starlette Headers) or a plain dict."""
    if headers is None:
        return ""
    try:
        items = headers.items()
    except Exception:
        items = None
    if items is not None:
        # Plain dicts are case-sensitive; normalize so {"User-Agent": ...}
        # hashes the same as Starlette's case-insensitive Headers.
        try:
            # First occurrence wins, matching Headers.get semantics for
            # duplicate header names (Arena PR #269 round 6 note).
            lowered = {}
            for k, v in items:
                lk = str(k).lower()
                if lk not in lowered:
                    lowered[lk] = v
        except Exception:
            return ""
        values = [str(lowered.get(name) or "").strip() for name in _HEADERS]
    else:
        try:
            values = [str(headers.get(name) or "").strip() for name in _HEADERS]
        except Exception:
            return ""
    if not values[0]:
        return ""
    material = "\x1f".join(values)
    return hashlib.sha256(material.encode("utf-8", "replace")).hexdigest()[:24]

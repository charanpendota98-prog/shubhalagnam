"""Environment-gated sandbox bypasses.

Every bypass here fails closed. A bypass only applies when it is asked for by an
explicit variable AND no production marker is present. Any production marker
wins over the request, so a stray variable in a production container can never
switch a check off, and nothing depends on someone remembering not to set it.
"""
from __future__ import annotations

import os
from urllib.parse import urlparse

LIVE_HOSTS = {"manavivaha.in", "www.manavivaha.in"}
PRODUCTION_ENV_VALUES = {"production", "prod"}


def _host(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "//" in raw else "//" + raw)
    return (parsed.hostname or "").lower()


def production_marker() -> str:
    """Return the production marker that applies, or "" when none does."""
    if os.environ.get("NODE_ENV", "").strip().lower() in PRODUCTION_ENV_VALUES:
        return "NODE_ENV=production"
    if os.environ.get("MANA_VIVAHA_ENV", "").strip().lower() in PRODUCTION_ENV_VALUES:
        return "MANA_VIVAHA_ENV=production"
    for key in ("SITE_URL", "MANA_VIVAHA_SITE_URL", "NEXT_PUBLIC_SITE_URL", "APP_URL"):
        host = _host(os.environ.get(key, ""))
        if host in LIVE_HOSTS:
            return "%s points at %s" % (key, host)
    return ""


def face_bypass_allowed() -> tuple[bool, str]:
    """Sandbox-only photo face check bypass. Returns (allowed, reason).

    Fail closed on a positive marker: the request flag alone is never enough.
    The bypass needs the request AND an explicit sandbox marker, and every
    production marker still refuses it. A production box that happens to have
    no production marker set does not bypass, because it also has no sandbox
    marker set.
    """
    if os.environ.get("MANA_VIVAHA_SANDBOX_FACE_BYPASS", "").strip() != "1":
        return False, "not_requested"
    if os.environ.get("MANA_VIVAHA_SANDBOX", "").strip() != "1":
        return False, "refused:no_sandbox_marker"
    marker = production_marker()
    if marker:
        return False, "refused:" + marker
    return True, "sandbox"

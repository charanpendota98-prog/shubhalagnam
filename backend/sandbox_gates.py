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
PRODUCTION_ENV_VALUES = {"production", "prod", "live"}
# Environment variables that name the environment. APP_ENV is what the live
# backend actually sets (read from /proc/<pid>/environ on 2026-12-20); NODE_ENV
# is what a Next process or a container sets, MANA_VIVAHA_ENV is our own name.
# "live" is in PRODUCTION_ENV_VALUES because production_gates, hardening, paypro
# and auth_policy already treat APP_ENV=live as production; a gate that did not
# would be the odd one out.
PRODUCTION_ENV_KEYS = ("NODE_ENV", "MANA_VIVAHA_ENV", "APP_ENV")
# Variables that carry a URL. CORS_ORIGINS holds a comma-separated origin list,
# so every entry is parsed separately instead of the list as one URL.
PRODUCTION_HOST_KEYS = ("SITE_URL", "MANA_VIVAHA_SITE_URL", "NEXT_PUBLIC_SITE_URL", "APP_URL", "CORS_ORIGINS")


def _host(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "//" in raw else "//" + raw)
    return (parsed.hostname or "").lower()


def _hosts(value: str):
    for part in (value or "").split(","):
        host = _host(part)
        if host:
            yield host


def production_marker() -> str:
    """Return the production marker that applies, or "" when none does."""
    for key in PRODUCTION_ENV_KEYS:
        value = os.environ.get(key, "").strip().lower()
        if value in PRODUCTION_ENV_VALUES:
            return "%s=%s" % (key, value)
    for key in PRODUCTION_HOST_KEYS:
        for host in _hosts(os.environ.get(key, "")):
            if host in LIVE_HOSTS:
                return "%s points at %s" % (key, host)
    return ""


def face_bypass_allowed() -> tuple[bool, str]:
    """Sandbox-only photo face check bypass. Returns (allowed, reason).

    Fail closed on a positive marker: the request flag alone is never enough.
    The bypass needs the request AND an explicit sandbox marker, and every
    production marker still refuses it, so a test run has to name itself and a
    live box cannot be talked into it by a stray variable.
    """
    if os.environ.get("MANA_VIVAHA_SANDBOX_FACE_BYPASS", "").strip() != "1":
        return False, "not_requested"
    if os.environ.get("MANA_VIVAHA_SANDBOX", "").strip() != "1":
        return False, "refused:no_sandbox_marker"
    marker = production_marker()
    if marker:
        return False, "refused:" + marker
    return True, "sandbox"

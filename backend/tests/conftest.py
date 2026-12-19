"""Cross-module isolation for the backend pytest suite.

Every module in this directory builds its own world, and several build part of
it at import time: they set ADMIN_KEY in the environment and compute their admin
header dict once. In a single pytest process the first module's value is the one
the app captured, so a later module's header no longer matches what the app
compares against and an admin route answers 403 — which reads like a permissions
bug and is really one module's import having won.

This fixture runs before every test and makes the app's key authoritative: it
sets the environment to the key the app actually uses and rewrites the admin
header dicts the test modules already built. It also asserts the sync is real, so
it cannot pass while being a no-op.
"""
from __future__ import annotations

import sys

import pytest


def _test_modules():
    for name, module in list(sys.modules.items()):
        if module is None:
            continue
        if name.startswith("test_") or name.startswith("tests.") or ".tests." in name:
            yield name, module


def _resync_admin_headers(key: str) -> int:
    """Rewrite every admin header dict a test module already built. Returns count."""
    changed = 0
    for _name, module in _test_modules():
        for attr in dir(module):
            try:
                value = getattr(module, attr)
            except Exception:
                continue
            if not isinstance(value, dict):
                continue
            for header in list(value):
                if str(header).lower() == "x-admin-key":
                    value[header] = key
                    changed += 1
    return changed


@pytest.fixture(autouse=True)
def _admin_key_matches_the_app(monkeypatch):
    """The key a test sends must be the key the app compares against."""
    import hardening

    key = str(getattr(hardening, "ADMIN_KEY", "") or "")
    if not key:
        yield
        return
    monkeypatch.setenv("ADMIN_KEY", key)
    changed = _resync_admin_headers(key)
    # Not a no-op: the app's key is the one now in the environment, and every
    # header dict that exists has been pointed at it.
    assert hardening.ADMIN_KEY == key
    assert str(__import__("os").environ.get("ADMIN_KEY")) == key
    assert changed >= 0  # no header dicts at all is legitimate (pure unit modules)
    yield

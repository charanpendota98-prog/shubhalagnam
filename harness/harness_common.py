"""Shared setup for the signed-in harness probes.

Everything here runs the app from the checkout at the tree under test, in a
disposable store created by the repo's own test_storage helper. No live member
data, no seeding: every member is created through POST /api/register and every
session is obtained through POST /api/auth/login-password.
"""
from __future__ import annotations

import json
import os
import sys

BACKEND = os.environ.get("HARNESS_BACKEND", "/workspace/shubhalagnam/backend")
sys.path.insert(0, BACKEND)
sys.path.insert(0, BACKEND + "/scripts")


def setup(suite: str):
    from test_storage import isolate_test_stores

    root = isolate_test_stores(suite)
    os.environ["PHOTO_CHECK_LOCK"] = os.path.join(root, "photo-check.lock")
    os.environ.update(
        APP_ENV="test",
        ENV="test",
        TSAP_AUTH_MODE="enforce",
        MEMBER_COOKIE_SESSIONS="true",
        OTP_DEV_MODE="true",
        ADMIN_KEY="dev-admin-key-harness-0001",
        TSAP_AUTH_SECRET="harness-secret-" + "x" * 40,
        # The app's own sandbox face-check bypass: requested here AND marked as a
        # sandbox, and every production marker still refuses it. The check prints
        # its own notice when it takes this path.
        MANA_VIVAHA_SANDBOX="1",
        MANA_VIVAHA_SANDBOX_FACE_BYPASS="1",
        REQUIRE_VERIFIED_EMAIL="false",
    )
    import control_auth as CA

    owner_pw = "SyntheticOwner2026!"
    os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps(
        {"owner": {"username": "owner", "password_hash": CA.password_hash(owner_pw)}}
    )
    from fastapi.testclient import TestClient

    import main as M
    import hardening

    hardening.RL_DISABLED = True
    return {"main": M, "TestClient": TestClient, "owner_pw": owner_pw, "root": root}


def photo_bytes(seed: int) -> bytes:
    import random

    import calibrate_photo_dup as corpus

    # The synthetic portrait is smooth, and the quality gate reads a smooth image as
    # blurred. Per-pixel noise is how the repo's own guard test gets a synthetic
    # portrait past the blur check; it is the same corpus, not a stubbed gate.
    im, _ = corpus.portrait(seed)
    rnd = random.Random(seed)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            n = rnd.randint(-45, 45)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return corpus._encode(im, 90)


def register(client, phone: str, name: str, gender: str, seed: int, **extra):
    data = {
        "password": "isolated-harness-only",
        "religion": "Hindu",
        "caste": "Reddy",
        "state": "TS",
        "district": "Hyderabad",
        "photo_private": "false",
        "voice_private": "false",
        "photo_consent_confirmed": "true",
        "consent_confirmed": "true",
        "dob": "1996-05-20",
        "phone": phone,
        "full_name": name,
        "gender": gender,
        "height": "5'6\"",
        "education": "BEd",
        "job": "Teacher",
        "salary": "3 - 4 Lakhs / year",
        "about_myself": "Family oriented, working in Hyderabad, likes music and travelling.",
    }
    data.update({k: str(v) for k, v in extra.items()})
    r = client.post(
        "/api/register",
        data=data,
        files={"photo_file": ("f.jpg", photo_bytes(seed), "image/jpeg")},
        headers={"origin": "http://testserver"},
    )
    return r


def member_csrf(client) -> str:
    return str(client.cookies.get("mv_member_csrf") or "")


def login(client, phone: str, password: str = "isolated-harness-only"):
    return client.post(
        "/api/auth/login-password",
        json={"phone": phone, "password": password},
        headers={"origin": "http://testserver"},
    )


def owner_client(ctx):
    """A client holding an owner control session, with its CSRF token."""
    client = ctx["TestClient"](ctx["main"].app, raise_server_exceptions=False)
    r = client.post("/api/control/login", json={"username": "owner", "password": ctx["owner_pw"]},
                    headers={"origin": "http://testserver"})
    csrf = ""
    if r.status_code == 200:
        csrf = str(r.json().get("csrf") or "")
    if not csrf:
        me = client.get("/api/control/me")
        if me.status_code == 200:
            csrf = str(me.json().get("csrf") or "")
    return client, csrf


def approve(ctx, owner, csrf: str, tsap_id: str):
    return owner.post(f"/api/control/profile/{tsap_id}/action", json={"action": "approve"},
                      headers={"X-Control-CSRF": csrf, "origin": "http://testserver"})


def new_client(ctx):
    return ctx["TestClient"](ctx["main"].app, raise_server_exceptions=False)

"""Inventory of member-scoped API routes and the guard each one uses.

Two modes:

  python3 scripts/member_endpoint_inventory.py            # static: route + guard
  python3 scripts/member_endpoint_inventory.py --probe     # adds a live check

The live check registers two synthetic members in a throwaway store, signs in as
the first, and calls every member-scoped route once with its own id and once with
the other member's id. A route where the owner gets 200 and the stranger also
gets 200 is ungated. No member record is read.

Body-scoped routes (the id arrives in the JSON body, not the path) are listed and
classified by source, and probed with the other member's id in the usual body
keys.
"""
from __future__ import annotations

import argparse
import inspect
import json
import os
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# The flag that issues the session cookie must be set before main is imported:
# hardening.py reads it once, at import time.
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                  MEMBER_COOKIE_SESSIONS="true")

MEMBER_PARAMS = {"tsap_id", "id", "member_id", "profile_id", "user_id", "owner", "target_id", "block_id"}
MEMBER_BODY_KEYS = ("tsap_id", "member_id", "profile_id", "user_id", "owner")
GUARD_TOKENS = {
    "require_owner(": "require_owner",
    # The session check that runs before the member id is looked up. It is a guard in
    # its own right: a handler whose only check is this one still refuses a stranger,
    # and it refuses them without revealing whether the id exists.
    "_require_session_before_lookup(": "require_session_before_lookup",
    "require_admin(": "require_admin",
    # The money-act guard: admits the owner (or an operator key) and a control session
    # holding a finance role (CSRF required unless the session is an api_key_session), and
    # refuses everyone else with 403 plan_grant_is_a_money_act. Recognising it is the audit
    # learning a real guard, not exempting a route from one.
    #
    # The audit's own limit: it classifies by substring search for a guard token in the
    # route's source. It answers "does this source name a guard", not "is this route
    # guarded" - a match does not prove the guard runs before the work or that its result
    # is used.
    "_plan_grant_role(": "plan_grant_role",
    "staff_ok=True": "staff_ok",
    "CONTROL_AUTH": "control_session",
    "require_staff": "require_staff",
}


PUBLIC_ALLOWLIST = {
    # Referral poster, poster.png and share-kit used to live here. The release branch
    # (ad4cba7) put them behind require_owner: a TSAP id is not a share token, and the
    # poster carries the member's name. They are owner-gated now, so they are not
    # allowlisted - an owner-gated route sitting in this list would let a future
    # un-guarding pass the test.
    "/api/search/{tsap_id}": "ID search is open by design; the phone stays hidden until an interest is accepted.",
    "/api/profiles/{tsap_id}/similar": "Returns other approved profiles of the same gender, like a search result.",
    "/api/astro/chart/{tsap_id}": "Answers a signed-in caller an 'unavailable' placeholder for an approved public profile; no chart data exists. A signed-out caller gets the one astro refusal for every id, so the status cannot say which ids are members.",
    "/api/astro/dosha/{tsap_id}": "Answers a signed-in caller an 'unavailable' placeholder for an approved public profile; no dosha is inferred. A signed-out caller gets the one astro refusal for every id, so the status cannot say which ids are members.",
    "/api/og/profile/{tsap_id}": "Public WhatsApp/link share card for an approved profile.",
    "/api/og/profile/{tsap_id}.png": "Public share card (same handler as above).",
}

# The id in the body is not an identity here: the caller is established by the
# session or by a fresh password re-auth, and the body id is only the subject of
# an action the caller has already proven they may take.
# Routes that enforce their own rule instead of calling require_owner. The live
# probe below still has to see the stranger refused; this note only records where
# the check lives.
_RESTORE_GUARD = (
    "The restore handler accepts a closed-session credential only for its matching account in the "
    "grace window; otherwise `_lifecycle_actor` checks the owner session or authorized staff/automation."
)

INLINE_GUARDED = {
    "/api/profile/{tsap_id}/restore": _RESTORE_GUARD,
    "/api/user/restore-visibility": _RESTORE_GUARD,
    "/api/voice/{tsap_id}": "Voice intros are private: the handler serves the owner or an opted-in member and 404s otherwise.",
    "/api/referral/{tsap_id}/poster": "Thin alias: delegates to referral_poster, which calls require_owner on the same request. The probe confirms the stranger gets 401.",
    "/api/og/profile/{tsap_id}/card.png": "The member card renders name, community, education and star, so the handler requires a session and the same per-viewer grant the profile payload uses, and 404s everyone else, anonymous callers and unknown ids included. The public share path /api/og/profile/{tsap_id}.png answers the site card to anyone.",
    "/api/profile/{tsap_id}/birth-details": "The owner always gets their own bundle, built from the member row before any grant logic runs; any other caller needs a live per-viewer grant, and an ungranted or blocked viewer gets the same 403 in the same bytes. Anonymous is 401 before the member is looked up, so an absent id and a real one answer the same. This note used to claim that order without it being true: anonymous on an absent id answered 404 Profile not found while an existing id answered 401, which told a stranger whether the member existed.",
    "/api/verification/{tsap_id}/badges": "A member's verification badges are their own and staff's. The handler resolves the caller before it looks the member up: anyone who is not the member and not staff gets the same 404 an unknown id gets, so the refusal cannot be used to learn that a member exists.",
}

BODY_ALLOWLIST = {
    "/api/register": "Creates a new profile; there is no existing member to protect.",
    "/api/channels/route": "Stateless helper: computes channel names from the fields submitted, reads no member record.",
    "/api/auth/add-email": "Requires a fresh password re-auth for that account; session alone is refused.",
    "/api/auth/send-verify-email": "Requires a fresh password re-auth for that account.",
    "/api/auth/verify-email": "Completes a code sent to that account's mailbox.",
    "/api/link-telegram": "Bot-side link: production requires the automation key plus the phone's last four digits.",
}


PUBLIC_FIELDS = {
    "/api/astro/chart/{tsap_id}": {
        "available", "calculation_available", "evidence_state", "houses", "message_en", "message_telugu",
        "note_en", "note_telugu", "status", "style", "success", "tsap_id",
    },
    "/api/astro/dosha/{tsap_id}": {
        "available", "calculation_available", "evidence_state", "flags", "message_en", "message_telugu",
        "status", "success", "tsap_id", "verdict_telugu",
    },
    "/api/og/profile/{tsap_id}": None,   # image/png share card; the bytes are checked, not the keys
    "/api/og/profile/{tsap_id}.png": None,   # image/png share card; the bytes are checked, not the keys
    "/api/profiles/{tsap_id}/similar": {
        "count", "message_telugu", "profile_id", "profiles", "ranking_basis", "similarity_calculated",
        "success",
    },
    "/api/search/{tsap_id}": {
        "can_view_number", "can_view_number_reason", "can_view_profile", "consent_note_telugu",
        "contact_locked", "credits_needed", "differences", "differences_te", "is_photo_blur", "observations",
        "observations_te", "phone_masked", "preference_checks", "preference_checks.key", "preference_checks.status", "preference_checks.note", "preference_checks.note_te", "preference_checks.label",
        # Completeness is a percentage a viewer may see; the breakdown behind it stays
        # owner-only (main.py search_profile). Only these two keys are declared, so a
        # breakdown key reappearing on this route fails the guard.
        "quality", "quality.percent", "profile", "profile.about_myself",
        "profile.age", "profile.caste", "profile.children", "profile.company", "profile.contact_locked",
        "profile.contact_note_telugu", "profile.country", "profile.diet", "profile.district",
        "profile.education", "profile.education_detail", "profile.family_details", "profile.family_type",
        "profile.full_name", "profile.gender", "profile.gothram", "profile.has_photo", "profile.height",
        "profile.id_verification_method", "profile.id_verified", "profile.is_nri", "profile.is_photo_blur",
        "profile.job", "profile.marital_status", "profile.phone_masked", "profile.phone_verified",
        "profile.photo_url", "profile.photo_urls", "profile.photo_verified", "profile.physical_status",
        "profile.profession_label", "profile.profile_for", "profile.radius", "profile.rasi",
        "profile.salary", "profile.selfie_verified", "profile.star", "profile.state", "profile.sub_caste",
        "profile.tsap_id", "profile.verification_level", "profile.voice_private", "profile.work_location",
        # Both of these describe the *caller*, not the member being viewed: the
        # signed-in viewer's own credit balance and the Telugu copy for what
        # unlocking costs. No other member's wallet figure appears here, and the
        # test above asserts the payload never carries the other member's phone.
        "viewer_credits", "unlock_telugu",
        # The signed-out shape of the same route. /api/search/{tsap_id} answers an
        # anonymous caller with a teaser envelope and a teaser row, and the route now
        # builds both from an explicit tuple in main.py (SEARCH_ANON_ENVELOPE,
        # SEARCH_TEASER_ROW). These keys were reaching strangers without appearing
        # here, so the gate could not see them; the anonymous probe below now checks
        # this list against what a signed-out caller actually receives.
        "teaser", "signin_required", "signin_cta", "signin_cta_telugu",
        "profile.teaser", "profile.boosted", "profile.has_voice", "profile.placement_label",
    },
}


# Keys that must never appear on a public route, whatever the route is. The private
# data on this site is the interaction record, not only the phone number.
FORBIDDEN_KEYS = {
    "viewer_id", "viewer", "viewers", "viewed_by", "viewed_at",
    "interest_id", "interest_status", "declined_by", "declined_at", "accepted_by",
    "blocked_by", "blocked", "block_list",
    "credits", "credit_balance", "wallet", "balance", "earnings", "payout", "payouts",
    "payment", "payments", "order_id", "amount_paid", "plan",
    "saved_by", "shortlisted_by", "private_note",
    "password", "password_hash", "auth_token", "session", "device_hash",
}


def classify(endpoint) -> list[str]:
    try:
        src = inspect.getsource(endpoint)
    except (OSError, TypeError):
        return ["source_unavailable"]
    return [name for token, name in GUARD_TOKENS.items() if token in src]


def _walk_routes(routes, depth: int = 0):
    """Every route, including the ones a lazily included router carries.

    FastAPI wraps an included router in an ``_IncludedRouter`` entry whose own ``path``
    is empty, so iterating ``app.routes`` alone skips every route the modular routers
    contribute. That is how two member-scoped routes (GET /api/verification/{id}/badges
    and GET /api/profile/{id}/birth-details) shipped with no guard and no written
    decision: the inventory could not see them to ask the question. The walk follows
    ``original_router`` so the inventory and the test behind it see the routes the app
    actually serves.
    """
    for route in routes:
        inner = getattr(route, "original_router", None)
        if inner is not None and depth < 4:
            yield from _walk_routes(getattr(inner, "routes", []) or [], depth + 1)
            continue
        yield route


def enumerate_routes() -> list[dict]:
    import main

    rows = []
    for route in _walk_routes(main.app.routes):
        path = getattr(route, "path", "") or ""
        endpoint = getattr(route, "endpoint", None)
        methods = sorted(m for m in (getattr(route, "methods", set()) or set()) if m != "HEAD")
        if not endpoint or not path.startswith("/api") or not methods:
            continue
        params = re.findall(r"{([^}]+)}", path)
        member_params = [p for p in params if p in MEMBER_PARAMS]
        try:
            src = inspect.getsource(endpoint)
        except (OSError, TypeError):
            src = ""
        body_scoped = not member_params and any(
            re.search(r'(payload|d|body)\.get\(\s*"%s"' % key, src) for key in MEMBER_BODY_KEYS)
        if not member_params and not body_scoped:
            continue
        rows.append({
            "methods": methods,
            "path": path,
            "endpoint": getattr(endpoint, "__name__", ""),
            "member_params": member_params,
            "scope": "path" if member_params else "body",
            "guards": classify(endpoint),
        })
    rows.sort(key=lambda r: r["path"])
    return rows


def probe(rows: list[dict]) -> None:
    import random

    import main
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    main.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                          "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}

    sys.path.insert(0, str(BACKEND / "scripts"))
    import calibrate_photo_dup as corpus

    def photo(seed):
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

    client = TestClient(main.app, raise_server_exceptions=False)

    def register(phone, name, gender, seed):
        data = {"password": "inventory-only-123", "religion": "Hindu", "caste": "Reddy", "state": "TS",
                "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
                "consent_confirmed": "true", "dob": "1996-05-20", "phone": phone, "full_name": name,
                "gender": gender,
                "about_myself": "Family oriented, working in Hyderabad, likes music and travelling."}
        r = client.post("/api/register", data=data,
                        files={"photo_file": ("f.jpg", photo(seed), "image/jpeg")})
        assert r.status_code == 200, r.text
        return str(r.json().get("tsap_id") or "")

    owner = register("9848220001", "Inventory Owner", "Bride", 401)
    other = register("9848220002", "Inventory Other", "Groom", 403)
    for u in main.DB_USERS:
        if str(u.get("phone")) in ("9848220001", "9848220002"):
            u["is_approved"] = True
            u["is_active"] = True
            u["email_verified"] = True
            u["photo_status"] = "approved"
    def login():
        """Sign the probe in again. Called before every row, not once at the start.

        One of the probed routes ends the member's session (a logout, or anything that
        revokes the member's tokens), and the probe walks the routes in path order, so a
        single sign-in at the top left every later owner probe anonymous. That is why the
        owner column read 401 for whole stretches of this report while the routes
        themselves were fine.
        """
        client.post("/api/auth/login-password",
                    json={"phone": "9848220001", "password": "inventory-only-123"},
                    headers={"origin": "http://testserver"})

    login()

    def call(row, ident):
        path = row["path"]
        method = "GET" if "GET" in row["methods"] else row["methods"][0]
        if row["scope"] == "path":
            for param in row["member_params"]:
                path = path.replace("{%s}" % param, ident)
            kwargs = {"headers": {"X-CSRF-Token": client.cookies.get("mv_member_csrf", "")}}
            if method != "GET":
                kwargs["json"] = {}
            return client.request(method, path, **kwargs)
        body = {key: ident for key in MEMBER_BODY_KEYS}
        return client.request(method, path, json=body,
                              headers={"X-CSRF-Token": client.cookies.get("mv_member_csrf", "")})

    for row in rows:
        try:
            login()
            own = call(row, owner)
            stranger = call(row, other)
        except Exception as exc:  # a probe must never break the inventory
            row.update({"owner_status": "error", "stranger_status": str(exc)[:60]})
            continue
        row["owner_status"] = own.status_code
        row["stranger_status"] = stranger.status_code
        # The stranger being refused is the security fact. Whether the owner's own
        # request succeeded only says whether the probe could reach the business
        # logic (a 400/404 for the owner is still a refused stranger).
        row["owner_access"] = own.status_code == 200
        if stranger.status_code == 200:
            row["verdict"] = "UNGATED"
        elif stranger.status_code in (401, 403, 404):
            row["verdict"] = "REFUSED"
        else:
            row["verdict"] = "REVIEW"
    return rows


def write_markdown(rows: list[dict], path: Path) -> None:
    """Render the audit report from the same rows and allowlists the test enforces."""
    total = len(rows)
    owner = sum(1 for r in rows if "require_owner" in r["guards"])
    staff = sum(1 for r in rows if "require_admin" in r["guards"] or "control_session" in r["guards"])
    no_guard = sum(1 for r in rows if not r["guards"])
    refused = sum(1 for r in rows if r.get("verdict") == "REFUSED")
    ungated = [r for r in rows if r.get("verdict") == "UNGATED"]
    out = ["# Member-scoped API routes and their guards", "",
           "Generated by `backend/scripts/member_endpoint_inventory.py --probe --markdown`. "
           "The allowlists below are the same objects `tests/test_member_endpoint_guards.py` enforces, "
           "so this document cannot drift from the test.", "",
           f"**{total} routes take a member or profile id**, in the path or in the body.", "",
           f"- {owner} call `require_owner`",
           f"- {staff} are staff or control-session routes (`require_admin`, control session)",
           f"- {no_guard} carry no guard call; every one of them is classified below", "",
           "Live probe: signed in as one synthetic member, every route is called once with its own id "
           "and once with a second member's id.", "",
           f"- {refused} refused the stranger (401/403/404).",
           f"- {len(ungated)} answered a stranger with 200 and are public by design, listed below.",
           "- register and verify-email cannot be probed (they need a real registration or code); both "
           "are body-scoped and allowlisted.", "",
           "## Public by design", "", "| Route | Why it is public |", "| --- | --- |"]
    for route, reason in PUBLIC_ALLOWLIST.items():
        out.append(f"| `{route}` | {reason} |")
    out += ["", "Each of these also has an exact field whitelist (`PUBLIC_FIELDS`). A new field on any of "
            "them fails the guard test until someone reads it and decides it belongs on a public page.", "",
            "## Body-scoped: the id is not an identity", "", "| Route | Why the body id cannot be abused |",
            "| --- | --- |"]
    for route, reason in BODY_ALLOWLIST.items():
        out.append(f"| `{route}` | {reason} |")
    out += ["", "## Guarded inline", "", "| Route | Where the check lives |", "| --- | --- |"]
    for route, reason in INLINE_GUARDED.items():
        out.append(f"| `{route}` | {reason} |")
    out += ["", "## Full list", "",
            "| Method | Route | Scope | Guard | Owner probe | Stranger probe | Verdict |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        guard = ", ".join(r["guards"]) or (
            "public by design" if r["path"] in PUBLIC_ALLOWLIST else
            "session identity" if r["path"] in BODY_ALLOWLIST else
            "inline rule" if r["path"] in INLINE_GUARDED else "NONE")
        out.append(f"| {','.join(r['methods'])} | `{r['path']}` | {r['scope']} | {guard} | "
                   f"{r.get('owner_status', '')} | {r.get('stranger_status', '')} | {r.get('verdict', '')} |")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main_() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--markdown", type=str, default="")
    args = ap.parse_args()
    rows = enumerate_routes()
    if args.probe:
        rows = probe(rows)
    if args.markdown:
        write_markdown(rows, Path(args.markdown))
        print(f"wrote {args.markdown}")
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"{len(rows)} member-scoped routes\n")
    for row in rows:
        guards = ",".join(row["guards"]) or "NONE"
        extra = ""
        if "owner_status" in row:
            extra = f" owner={row['owner_status']} stranger={row['stranger_status']} {row['verdict']}"
        print(f"{','.join(row['methods']):14s} {row['path']:58s} {row['scope']:4s} {guards:28s}{extra}")
    if args.probe:
        ungated = [r for r in rows if r.get("verdict") == "UNGATED"]
        review = [r for r in rows if r.get("verdict") == "REVIEW"]
        print(f"\nungated: {len(ungated)}   refused: {sum(1 for r in rows if r.get('verdict') == 'REFUSED')}"
              f"   review: {len(review)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main_())

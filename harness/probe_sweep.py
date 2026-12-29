"""Proof 1: the four-surface sentinel sweep, run against the tree under test.

Two synthetic members are created through the app's own registration route. They
are identical except that one filled star/rasi/gothram and set them to
per-viewer (so this viewer has no grant), while the other never filled them. A
signed-in viewer then reads both through each surface. If a surface quotes a
withheld value, or reports that the member HAS one, the two answers differ.

The birth values are distinctive strings so a leak can also be found by scanning
the response text for them.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness_common as H

SENTINELS = {"star": "Ashwini", "rasi": "Mesha", "gothram": "Kashyapa"}
NAMES = ["Synthetic Viewer", "Synthetic Viewer Two", "Synthetic Target One", "Synthetic Target Two"]
IDENTITY_KEYS = {
    "tsap_id", "full_name", "phone", "phone_last4", "phone_masked", "photo_url",
    "photo_urls", "card_url", "card", "my_referral_code", "referral_code",
    "created_at", "consent_confirmed_at", "dob", "district", "id", "candidate_id",
    "applicant_id", "viewer_id", "profile_id", "to_id", "from_id",
}
OUTDIR = "/workspace/harness/payloads"

# Paths that may differ between the two answers for a reason that is not the member's
# birth details. Each one carries its reason into the report, so the machine verdict and
# the prose cannot disagree about what "clean" means.
EXPLAINED_PATHS = {
    "owner_message_preview": (
        "the recipient's own notification text. It is built from the SENDER's profile, and "
        "the two targets are written to by two different viewers so their credit balances "
        "match, so this text legitimately differs. It cannot carry the target's birth "
        "fields."
    ),
    "request_id": "unique per request, by design",
}


class Resp:
    """A response-shaped wrapper for a row lifted out of a list answer."""

    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload, ensure_ascii=False)

    def json(self):
        return self._payload


def scrub(value):
    """Replace member names inside any string, so copy differs only where it matters."""
    if isinstance(value, str):
        out = value
        for name in NAMES:
            out = out.replace(name, "<name>")
        return out
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


def mask(obj, path="", out=None):
    """Replace identity and clock fields with stable placeholders."""
    if out is None:
        out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else k
            if k in IDENTITY_KEYS or k.endswith("_at") or k.endswith("_id"):
                out[p] = "<masked>"
            else:
                mask(v, p, out)
    elif isinstance(obj, list):
        # A list of scalars is compared as a set: order is not the question here.
        if all(not isinstance(x, (dict, list)) for x in obj):
            out[path] = sorted(json.dumps(x, ensure_ascii=False) for x in obj)
        else:
            for i, v in enumerate(obj):
                mask(v, f"{path}[{i}]", out)
    else:
        out[path] = obj
    return out


def diff(a: dict, b: dict):
    rows = []
    for k in sorted(set(a) | set(b)):
        if a.get(k, "<absent>") != b.get(k, "<absent>"):
            rows.append({"path": k, "restricted": a.get(k, "<absent>"), "blank": b.get(k, "<absent>")})
    return rows


def main():
    ctx = H.setup("signed-in-sweep")
    M = ctx["main"]
    os.makedirs(OUTDIR, exist_ok=True)
    report = {"tree": os.environ.get("HARNESS_TREE", ""), "steps": [], "surfaces": {}}

    def step(name, ok, detail=""):
        report["steps"].append({"step": name, "ok": bool(ok), "detail": detail})
        print(f"[{'OK ' if ok else 'FAIL'}] {name} {detail}", flush=True)

    owner, csrf = H.owner_client(ctx)
    step("owner control session", owner.get("/api/control/me").status_code == 200, "csrf=%s" % bool(csrf))

    cv = H.new_client(ctx)
    cv2 = H.new_client(ctx)
    c1 = H.new_client(ctx)
    c2 = H.new_client(ctx)

    rv = H.register(cv, "9100000001", "Synthetic Viewer", "Groom", 601)
    step("register viewer one", rv.status_code == 200, str(rv.status_code))
    viewer_id = str(rv.json().get("tsap_id") or "")

    rv2 = H.register(cv2, "9100000004", "Synthetic Viewer Two", "Groom", 611)
    step("register viewer two", rv2.status_code == 200, str(rv2.status_code))
    viewer2_id = str(rv2.json().get("tsap_id") or "")

    r1 = H.register(c1, "9100000002", "Synthetic Target One", "Bride", 603, **SENTINELS)
    step("register target with birth details", r1.status_code == 200, str(r1.status_code))
    t1 = str(r1.json().get("tsap_id") or "")

    r2 = H.register(c2, "9100000003", "Synthetic Target Two", "Bride", 607)
    step("register target with no birth details", r2.status_code == 200, str(r2.status_code))
    t2 = str(r2.json().get("tsap_id") or "")

    report["ids"] = {"viewer": viewer_id, "viewer2": viewer2_id, "restricted": t1, "blank": t2}
    if not (viewer_id and viewer2_id and t1 and t2):
        print(json.dumps(report, indent=2))
        return 1

    for who, tid in (("viewer one", viewer_id), ("viewer two", viewer2_id),
                     ("restricted", t1), ("blank", t2)):
        a = H.approve(ctx, owner, csrf, tid)
        step(f"approve {who}", a.status_code == 200, "%s %s" % (a.status_code, a.text[:120]))

    # Both viewers sign in through the password route: these are member sessions.
    for client, phone, who in ((cv, "9100000001", "viewer one"), (cv2, "9100000004", "viewer two")):
        client.cookies.clear()
        lg = H.login(client, phone)
        body = lg.json() if lg.headers.get("content-type", "").startswith("application/json") else {}
        step(f"{who} password login",
             lg.status_code == 200 and bool(body.get("has_account")) and bool(client.cookies.get("mv_member_session")),
             "status=%s has_account=%s closed_only=%s cookie=%s"
             % (lg.status_code, body.get("has_account"), body.get("closed_only"),
                bool(client.cookies.get("mv_member_session"))))

    # The restricted member turns birth details to per-viewer, through the app's route.
    s = c1.post(f"/api/profile/{t1}/grants/settings",
                json={"field": "birth_details", "mode": "per_viewer"},
                headers={"x-csrf-token": H.member_csrf(c1), "origin": "http://testserver"})
    step("restricted member sets birth_details=per_viewer", s.status_code == 200, s.text[:160])
    # The control member makes the same choice, so the only thing that differs between
    # the two records is that one HAS the three values and the other never filled them.
    s2 = c2.post(f"/api/profile/{t2}/grants/settings",
                 json={"field": "birth_details", "mode": "per_viewer"},
                 headers={"x-csrf-token": H.member_csrf(c2), "origin": "http://testserver"})
    step("control member sets birth_details=per_viewer too", s2.status_code == 200, s2.text[:160])
    g = c1.get(f"/api/profile/{t1}/grants")
    settings = (g.json() or {}).get("settings") if g.status_code == 200 else {}
    step("setting persisted", str((settings or {}).get("birth_details")) == "per_viewer", str(settings))

    own = c1.get(f"/api/search/{t1}")
    own_profile = (own.json() or {}).get("profile") or {}
    own_birth = {k: own_profile.get(k) for k in SENTINELS}
    step("owner still sees her own birth details", own_birth == SENTINELS,
         json.dumps(own_birth, ensure_ascii=False))
    report["owner_view_birth"] = own_birth

    # Does the completeness number move with the withheld fields? Compute it from the
    # records directly, with and without the three keys.
    try:
        import quality as Q
        rec1 = next(u for u in M.DB_USERS if str(u.get("tsap_id")) == t1)
        rec2 = next(u for u in M.DB_USERS if str(u.get("tsap_id")) == t2)
        stripped = {k: v for k, v in rec1.items() if k not in SENTINELS}
        report["completeness_attribution"] = {
            "restricted_record": Q.profile_completeness(rec1).get("percent"),
            "same_record_with_birth_keys_removed": Q.profile_completeness(stripped).get("percent"),
            "blank_record": Q.profile_completeness(rec2).get("percent"),
        }
        print("  completeness:", report["completeness_attribution"], flush=True)
    except Exception as exc:  # pragma: no cover - diagnostic only
        report["completeness_attribution"] = {"error": repr(exc)}

    def surface(name, fn_a, fn_b, key):
        a = fn_a()
        b = fn_b()
        leaked = [v for v in SENTINELS.values() if v in a.text]
        try:
            ja, jb = scrub(a.json()), scrub(b.json())
        except Exception:
            ja, jb = {"raw": a.text}, {"raw": b.text}
        rows = diff(mask(ja), mask(jb))
        explained = [r for r in rows if r["path"] in EXPLAINED_PATHS]
        unexplained = [r for r in rows if r["path"] not in EXPLAINED_PATHS]
        entry = {
            "restricted_status": a.status_code,
            "blank_status": b.status_code,
            "sentinel_values_found_in_restricted_answer": leaked,
            "differing_paths_after_masking": rows,
            "explained_differences": [
                {"path": r["path"], "why": EXPLAINED_PATHS[r["path"]]} for r in explained
            ],
            "unexplained_differences": unexplained,
            "clean": (not leaked) and (not unexplained),
            "clean_counting_every_difference": (not leaked) and (not rows),
        }
        report["surfaces"][name] = entry
        slug = key
        with open(os.path.join(OUTDIR, f"{slug}-restricted.json"), "w") as fh:
            json.dump(ja, fh, indent=2, ensure_ascii=False)
        with open(os.path.join(OUTDIR, f"{slug}-blank.json"), "w") as fh:
            json.dump(jb, fh, indent=2, ensure_ascii=False)
        print(f"  surface {name}: statuses {a.status_code}/{b.status_code} leaked={leaked} "
              f"unexplained={len(unexplained)} explained={len(explained)}", flush=True)
        for row in rows[:14]:
            print("    diff:", row["path"], "|",
                  json.dumps(row["restricted"], ensure_ascii=False)[:160], "|",
                  json.dumps(row["blank"], ensure_ascii=False)[:160], flush=True)

    def s_search_one(tid):
        return lambda: cv.get(f"/api/search/{tid}")

    def s_search_list(tid):
        def call():
            r = cv.get("/api/search", params={"gender": "Bride", "limit": 50})
            try:
                payload = r.json() or {}
            except Exception:
                payload = {}
            rows = payload.get("results") or payload.get("profiles") or []
            row = next((x for x in rows if str(x.get("tsap_id")) == tid), None)
            return Resp(r.status_code, row if row is not None else {"__absent__": True})
        return call

    def s_interest(tid, client, from_id):
        return lambda: client.post("/api/interest/send", json={"from_id": from_id, "to_id": tid},
                                   headers={"x-csrf-token": H.member_csrf(client),
                                            "origin": "http://testserver"})

    def s_radar(tid, viewer):
        return lambda: cv.get(f"/api/matches/compatibility-radar/{viewer}/{tid}")

    def s_insights(tid, viewer):
        return lambda: cv.get(f"/api/matches/{viewer}/insights/{tid}")

    surface("GET /api/search/{tsap_id}", s_search_one(t1), s_search_one(t2), "search-one")
    surface("GET /api/search", s_search_list(t1), s_search_list(t2), "search-list")
    # Each target is written to by its own viewer, so the credit balance is the same
    # on both sides and only the answer differs.
    surface("POST /api/interest/send", s_interest(t1, cv, viewer_id), s_interest(t2, cv2, viewer2_id),
            "interest-send")
    surface("GET /api/matches/compatibility-radar/{applicant}/{candidate}",
            s_radar(t1, viewer_id), s_radar(t2, viewer_id), "radar")
    surface("GET /api/matches/{viewer}/insights/{profile}",
            s_insights(t1, viewer_id), s_insights(t2, viewer_id), "insights")

    # Two oracles of the same class: the search route filters on the same withheld keys.
    for label, params in (
        ("star filter, her star", {"gender": "Bride", "star": SENTINELS["star"], "limit": 50}),
        ("star filter, another star", {"gender": "Bride", "star": "Bharani", "limit": 50}),
        ("rasi filter, her rasi", {"gender": "Bride", "rasi": SENTINELS["rasi"], "limit": 50}),
        ("rasi filter, another rasi", {"gender": "Bride", "rasi": "Vrishabha", "limit": 50}),
        ("skip_same_gothram", {"gender": "Bride", "skip_same_gothram": "true", "limit": 50}),
    ):
        r = cv.get("/api/search", params=params)
        try:
            payload = r.json() or {}
        except Exception:
            payload = {}
        rows = payload.get("results") or payload.get("profiles") or []
        ids = [str(x.get("tsap_id")) for x in rows]
        report.setdefault("filter_oracles", {})[label] = {
            "status": r.status_code,
            "restricted_in_results": t1 in ids,
            "blank_in_results": t2 in ids,
            "result_count": len(ids),
        }
        print("  filter oracle %-18s status=%s restricted=%s blank=%s" %
              (label, r.status_code, t1 in ids, t2 in ids), flush=True)

    out = "/workspace/harness/sweep-report.json"
    with open(out, "w") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    print("report:", out, flush=True)
    clean = all(v.get("clean") for v in report["surfaces"].values())
    print("ALL SURFACES CLEAN:", clean, flush=True)
    return 0 if clean else 2


if __name__ == "__main__":
    sys.exit(main())

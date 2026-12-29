"""Proof 2: a closed account's credential reaches the restore route.

A synthetic member is created through the app's own registration route, approved,
signed in, and then closes the account through POST /api/profile/{id}/delete with
intent "delete" (the erasure-with-a-grace-window path). Signing in again with the
same number and password is the closed screen's credential. The probe then
presents that credential to:

  * the restore route            -> the one door it exists to open
  * a guarded member route       -> must stay 401, because it is not a session
  * another member's record      -> must be refused, because it is one record's key

Nothing here is seeded: every record comes from the app's own write path.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness_common as H

OUT = "/workspace/harness/restore-report.json"


def main():
    ctx = H.setup("signed-in-restore")
    M = ctx["main"]
    report = {"tree": os.environ.get("HARNESS_TREE", ""), "steps": [], "probes": {}}

    def step(name, ok, detail=""):
        report["steps"].append({"step": name, "ok": bool(ok), "detail": detail})
        print(f"[{'OK ' if ok else 'FAIL'}] {name} {detail}", flush=True)

    owner, csrf = H.owner_client(ctx)

    c = H.new_client(ctx)
    other = H.new_client(ctx)

    r = H.register(c, "9100000011", "Synthetic Closed", "Bride", 617)
    step("register the member who will close", r.status_code == 200, str(r.status_code))
    member_id = str(r.json().get("tsap_id") or "")

    ro = H.register(other, "9100000012", "Synthetic Other", "Bride", 619)
    step("register a second member", ro.status_code == 200, str(ro.status_code))
    other_id = str(ro.json().get("tsap_id") or "")

    for who, tid in (("closing member", member_id), ("second member", other_id)):
        a = H.approve(ctx, owner, csrf, tid)
        step(f"approve {who}", a.status_code == 200, str(a.status_code))

    c.cookies.clear()
    lg = H.login(c, "9100000011")
    body = lg.json() if lg.headers.get("content-type", "").startswith("application/json") else {}
    step("member signs in", lg.status_code == 200 and bool(c.cookies.get("mv_member_session")),
         "status=%s has_account=%s closed_only=%s" % (lg.status_code, body.get("has_account"),
                                                      body.get("closed_only")))
    step("member is not closed yet", not body.get("closed_only"), str(body.get("closed_only")))

    # The member closes the account through the app's own route.
    dl = c.post(f"/api/profile/{member_id}/delete",
                json={"intent": "delete", "reason": "privacy_concern"},
                headers={"x-csrf-token": H.member_csrf(c), "origin": "http://testserver"})
    step("member closes the account (intent=delete)", dl.status_code == 200, dl.text[:300])
    try:
        dl_body = dl.json()
    except Exception:
        dl_body = {}
    report["close"] = {"status": dl.status_code, "erasure": dl_body.get("erasure")}

    rec = next((u for u in M.DB_USERS if str(u.get("tsap_id")) == member_id), None) or {}
    report["record_after_close"] = {
        "status": rec.get("status"),
        "is_approved": rec.get("is_approved"),
        "erasure_due_at": rec.get("erasure_due_at"),
        "erasure_state": rec.get("erasure_state"),
    }
    step("record is closed with a restore window",
         str(rec.get("status")) == "deleted" and bool(rec.get("erasure_due_at")),
         json.dumps(report["record_after_close"], ensure_ascii=False))

    # The closed screen's credential: same number, same password.
    c.cookies.clear()
    lg2 = H.login(c, "9100000011")
    body2 = lg2.json() if lg2.headers.get("content-type", "").startswith("application/json") else {}
    closed_token = str(c.cookies.get("mv_member_session") or "")
    report["closed_login"] = {k: body2.get(k) for k in
                              ("success", "tsap_id", "has_account", "closed_only", "account_closed", "profile")}
    step("second sign-in returns the closed screen, not a session",
         lg2.status_code == 200 and bool(body2.get("closed_only")) and body2.get("profile") is None,
         "status=%s closed_only=%s profile=%s" % (lg2.status_code, body2.get("closed_only"),
                                                  body2.get("profile")))
    step("a credential was issued", bool(closed_token))

    csrf_cookie = H.member_csrf(c)

    def probe(label, method, path, json_body=None):
        headers = {"origin": "http://testserver"}
        if csrf_cookie:
            headers["x-csrf-token"] = csrf_cookie
        if method == "GET":
            resp = c.get(path, headers=headers)
        else:
            resp = c.post(path, json=json_body or {}, headers=headers)
        try:
            payload = resp.json()
        except Exception:
            payload = {"raw": resp.text[:400]}
        report["probes"][label] = {"method": method, "path": path, "status": resp.status_code,
                                   "body": payload if not isinstance(payload, dict) else
                                   {k: payload.get(k) for k in list(payload)[:12]}}
        print(f"  probe {label}: {method} {path} -> {resp.status_code}", flush=True)
        return resp

    # 1. The credential must not be a session anywhere else.
    probe("closed credential on a guarded member route", "GET", f"/api/matches/{member_id}")
    probe("closed credential on the profile route", "GET", f"/api/profile/{member_id}")

    # 2. The credential must not open another member's record.
    probe("closed credential restoring another member", "POST", f"/api/profile/{other_id}/restore",
          {"tsap_id": other_id})

    # 3. The one door it exists to open.
    before = dict(report["record_after_close"])
    r3 = probe("closed credential on the restore route", "POST", f"/api/profile/{member_id}/restore",
               {"tsap_id": member_id})
    after_rec = next((u for u in M.DB_USERS if str(u.get("tsap_id")) == member_id), None) or {}
    report["restore_outcome"] = {
        "http_status": r3.status_code,
        "record_after": {
            "status": after_rec.get("status"),
            "is_approved": after_rec.get("is_approved"),
            "is_active": after_rec.get("is_active"),
            "erasure_due_at": after_rec.get("erasure_due_at"),
        },
        "record_before": before,
    }
    step("RESTORE OBSERVED: a closed credential gets 200 from the restore route", r3.status_code == 200,
         "status=%s body=%s" % (r3.status_code, r3.text[:300]))
    step("the record came back", str(after_rec.get("status")) in {"approved", "pending"},
         json.dumps(report["restore_outcome"]["record_after"], ensure_ascii=False))

    # 4. After a restore, the credential is a session again (the account is open).
    probe("same credential on the guarded member route after restore", "GET", f"/api/matches/{member_id}")

    with open(OUT, "w") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    print("report:", OUT, flush=True)
    return 0 if r3.status_code == 200 else 2


if __name__ == "__main__":
    sys.exit(main())

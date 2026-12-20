"""
A signed-in member who is not the record's owner must be told that, not told to log in.

Driven on the local stack on 20 Dec: MV1002's session, with a valid CSRF token, posted
/api/interest/send as MV1001 and got 401 "log in to your account". The refusal was right; the
instruction was wrong - that member was logged in. No session at all still gets the sign-in
message, because there it is true.
"""
import sys
from fastapi import HTTPException
from fastapi.testclient import TestClient
import main as M
import hardening as H

failures = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  {detail}"))
    if not ok:
        failures.append(name)


client = TestClient(M.app)
anon = client.post("/api/interest/send", json={"from_id": "MV1001", "to_id": "MV1004", "note": "x"})
check("no session -> 401", anon.status_code == 401, anon.status_code)

other = {"Authorization": "Bearer " + H.sign_token("MV1002")}
wrong = client.post("/api/interest/send", json={"from_id": "MV1001", "to_id": "MV1004", "note": "x"}, headers=other)
body = wrong.json()
detail = body.get("detail") if isinstance(body, dict) else None
check("signed in as another member -> 403", wrong.status_code == 403, wrong.status_code)
check("403 names the reason", isinstance(detail, dict) and detail.get("reason") == "not_record_owner", detail)
check("403 says the member is signed in, in both languages",
      isinstance(detail, dict) and "signed in" in (detail.get("message_en") or "")
      and "లాగిన్" in (detail.get("message_te") or ""), detail)
check("the sign-in instruction is gone from the 403",
      isinstance(detail, dict) and "login చెయ్యండి" not in (detail.get("message_te") or ""), detail)

print()
if failures:
    print(f"FAILED: {len(failures)}: {', '.join(failures)}")
    sys.exit(1)
print("Owner-vs-session messages correct.")

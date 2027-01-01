"""DELETE MY ACCOUNT must erase the person from every store, and be proven by searching.

Run from the repository root with the backend dependencies installed:
    python backend/test_account_erasure.py

Everything here runs on an isolated stack (test_storage.isolate_test_stores) with
synthetic members. It never reads or writes a live store, never touches the 21
live registrations, and sends nothing.

The rule this test exists to enforce: a claim that data is gone is not evidence.
After the erasure runs, the test goes and LOOKS for the member's name, phone,
email, password hash, photograph file, verification summary and interest note in
every store, and reports each one as Erased or Not Erased with what it searched
for and where.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
# The destructive branch is gated; this suite is the erasure work that opens it.
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
import secrets as _secrets
os.environ["ADMIN_KEY"] = "test-only-" + _secrets.token_urlsafe(32)
from test_storage import isolate_test_stores  # noqa: E402

STATE_ROOT = Path(isolate_test_stores("account-erasure"))
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402
import main  # noqa: E402
import ecosystem3  # noqa: E402
import enterprise_sql as ESQL  # noqa: E402
import identity_repo  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  OK   " if condition else "  FAIL ") + name + (("  | " + str(detail)) if detail and not condition else ""))


ERASED_ID = "MV-ERA-0001"
OTHER_ID = "MV-ERA-0002"
NAME = "Synthetic Erasure Person"
PHONE = "9100011111"
EMAIL = "erasure.person@example.invalid"
NOTE_TEXT = "My note about this match: call me on my personal number please."
VERIFY_SUMMARY = "Synthetic verification summary unique-marker-4417"
TICKET_SUBJECT = "Synthetic grievance about billing"


def member(tsap_id: str, name: str, gender: str, phone: str, email: str, caste: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": gender, "age": 29,
        "phone": phone, "email": email, "email_verified": True,
        "status": "approved", "is_approved": True, "approved": True, "is_active": True,
        "is_banned": False, "credits": 4, "plan": "FREE", "wallet": 0,
        "caste": caste, "sub_caste": "", "district": "Hyderabad", "state": "TS",
        "education": "B.Tech", "education_detail": "", "job": "Engineer",
        "company": "Synthetic Employer", "salary": "6-8 LPA", "height": "5'6\"",
        "marital_status": "Never Married", "star": "Rohini", "rasi": "Taurus",
        "about_myself": "Synthetic member used by the erasure test.",
        "father_name": f"Synthetic Father {tsap_id}", "mother_name": "Synthetic Mother",
        "native_place": "Synthetic Village", "expectations": "Synthetic expectations",
        "gothram": "Synthetic Gothram", "dob": "1997-01-01", "blood_group": "O+",
        "photo_url": "", "photo_urls": [], "photo_status": "approved",
        "photo_private": False, "privacy_mode": "public",
        "password_hash": f"pbkdf2-synthetic-hash-{tsap_id}",
        "phone_last4": phone[-4:], "device_hash": f"device-marker-{tsap_id}",
        "registration_key_hash": f"regkey-marker-{tsap_id}",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


A = member(ERASED_ID, NAME, "Bride", PHONE, EMAIL, "Reddy")
B = member(OTHER_ID, "Synthetic Counterparty", "Groom", "9100012222",
           "counterparty@example.invalid", "Kamma")


def auth(tsap_id: str) -> dict:
    return {"Authorization": f"Bearer {sign_token(tsap_id)}"}


def sqlite_text(db_path: str, needles: list[str]) -> list[str]:
    """Every row of every table whose text contains a needle. Returns hits."""
    hits = []
    if not os.path.exists(db_path):
        return hits
    conn = sqlite3.connect(db_path)
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for table in tables:
            try:
                rows = conn.execute(f"SELECT * FROM {table}").fetchall()
                cols = [d[0] for d in conn.execute(f"SELECT * FROM {table} LIMIT 1").description]
            except Exception:
                continue
            for row in rows:
                blob = " ".join(str(v) for v in row if v is not None)
                for needle in needles:
                    if needle and needle in blob:
                        hits.append(f"{os.path.basename(db_path)}:{table}:{needle}")
    finally:
        conn.close()
    return hits


def file_hits(needles: list[str]) -> list[str]:
    hits = []
    for path in STATE_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix in {".sqlite3", ".db"}:
            continue  # searched through SQL
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for needle in needles:
            if needle and needle in text:
                hits.append(f"{path.relative_to(STATE_ROOT)}:{needle}")
    return hits


def media_hits(needles: list[str]) -> list[str]:
    hits = []
    for sub in ("media/photos", "media/cards", "media/voice", "media/jathakam"):
        directory = STATE_ROOT / sub
        if not directory.exists():
            continue
        for path in directory.iterdir():
            for needle in needles:
                if needle and needle in path.name:
                    hits.append(f"{sub}/{path.name}:name")
    return hits


with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [A, B]
    main.DB_INTERESTS[:] = []
    main.DB_PAYMENTS[:] = []
    main.DB_SAVES[:] = []
    main.DB_BLOCKS[:] = []
    main.DB_OTPS.clear()
    main._reindex_users()

    photo_dir = Path(main.PHOTO_MEDIA_DIR)
    card_dir = Path(main.CARD_MEDIA_DIR)
    voice_dir = Path(main.VOICE_MEDIA_DIR)
    jathakam_dir = Path(main.JATHAKAM_MEDIA_DIR)
    for directory in (photo_dir, card_dir, voice_dir, jathakam_dir):
        directory.mkdir(parents=True, exist_ok=True)
    photo_name = f"{ERASED_ID}-aaaaaaaa.jpg"
    selfie_name = f"{ERASED_ID}-selfie-bbbbbbbb.jpg"
    voice_name = f"{ERASED_ID}-20260101010101-cccccccc.mp3"
    jathakam_name = f"{ERASED_ID}-20260101010101-dddddddd.pdf"
    (photo_dir / photo_name).write_bytes(b"\xff\xd8synthetic-jpeg-bytes")
    (photo_dir / selfie_name).write_bytes(b"\xff\xd8synthetic-selfie-bytes")
    (voice_dir / voice_name).write_bytes(b"synthetic-voice-bytes")
    (jathakam_dir / jathakam_name).write_bytes(b"%PDF synthetic horoscope")
    (card_dir / f"{ERASED_ID}.png").write_bytes(b"\x89PNG synthetic card")
    A["photo_url"] = f"/photos/{photo_name}"
    A["photo_urls"] = [f"/photos/{photo_name}"]
    A["card_url"] = f"/cards/{ERASED_ID}.png"
    A["voice_url"] = f"/voice/{voice_name}"
    A["selfie_url"] = f"/photos/{selfie_name}"

    print("=== 1. Seed every store this member touches ===")
    bride_auth = auth(ERASED_ID)
    groom_auth = auth(OTHER_ID)
    sent = client.post("/api/interest/send",
                       json={"from_id": ERASED_ID, "to_id": OTHER_ID, "note": NOTE_TEXT},
                       headers=bride_auth)
    received = client.post("/api/interest/send",
                           json={"from_id": OTHER_ID, "to_id": ERASED_ID, "note": NOTE_TEXT},
                           headers=groom_auth)
    check("interest rows exist in both directions",
          sent.status_code == 200 and received.status_code == 200,
          (sent.text[:120], received.text[:120]))

    ok, msg, _rec = ecosystem3.submit_verification_evidence(
        A, "government_id", VERIFY_SUMMARY, "aadhaar")
    check("verification record seeded", ok, msg)
    ok_t, msg_t, ticket = ecosystem3.create_support_ticket(
        A, "billing", TICKET_SUBJECT, "Synthetic grievance body that belongs to this member.")
    check("support ticket seeded", ok_t, msg_t)

    ESQL.inspect_and_quarantine_image(ERASED_ID, f"{ERASED_ID}-id-document.jpg",
                                      b"\xff\xd8synthetic-id-doc")
    ESQL.record_idempotent_registration("idem-marker-5511", PHONE, ERASED_ID,
                                        {"profile": {"full_name": NAME, "phone": PHONE}})
    main.DB_PAYMENTS.append({
        "order_id": "ORD-SYNTH-1", "tsap_id": ERASED_ID, "full_name": NAME, "phone": PHONE,
        "plan": "S_99", "amount": 200, "status": "paid", "utr": "UTR-SYNTH-0001",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    main.DB_OTPS[PHONE] = {"code_hash": "x", "expires": "2999-01-01T00:00:00", "tries": 0}
    main.VERIFIED_PHONES.add(PHONE)
    identity_repo.register_session(A, device_label="Synthetic device",
                                   ip_addr="10.1.2.3", user_agent="synthetic-agent")
    check("core state saved", main._persist_core_state())

    A["password_hash"] = main._hash_password("Synthetic-pass-1")
    NEEDLES = [NAME, PHONE, EMAIL, A["password_hash"], photo_name,
               NOTE_TEXT, VERIFY_SUMMARY, f"device-marker-{ERASED_ID}",
               f"regkey-marker-{ERASED_ID}", f"Synthetic Father {ERASED_ID}"]

    print("=== 2. A close with no reason is refused, not guessed ===")
    no_reason = client.post("/api/user/delete-account",
                            json={"tsap_id": ERASED_ID, "intent": "hide"},
                            headers=bride_auth)
    check("no reason, no close", no_reason.status_code == 400, no_reason.text[:200])
    check("nothing changed on the refusal", A.get("status") == "approved", A.get("status"))
    married = client.post("/api/user/delete-account",
                          json={"tsap_id": ERASED_ID, "reason": "married_via_manavivaha",
                                "intent": "hide"},
                          headers=bride_auth)
    check("hide with the wedding reason still congratulates",
          married.status_code == 200 and married.json().get("congratulations") is True,
          married.text[:200])
    restored_after_marriage = client.post(f"/api/profile/{ERASED_ID}/restore",
                                          json={"tsap_id": ERASED_ID}, headers=bride_auth)
    check("restored so the erasure test starts from a live account",
          restored_after_marriage.status_code == 200, restored_after_marriage.text[:200])
    A["status"] = "approved"
    A["is_approved"] = True
    A["is_active"] = True

    print("=== 3. DELETE MY ACCOUNT starts a stated grace window ===")
    preview = client.get(f"/api/user/erasure-preview?tsap_id={ERASED_ID}", headers=bride_auth)
    check("preview is served before the member confirms", preview.status_code == 200,
          preview.text[:200])
    preview_body = preview.json() if preview.status_code == 200 else {}
    check("preview says what is erased and what is kept",
          bool(preview_body.get("erased")) and bool(preview_body.get("kept")))
    check("preview states the exact date", bool(preview_body.get("due_at")))

    deleted = client.post("/api/user/delete-account",
                          json={"tsap_id": ERASED_ID, "reason": "privacy_other",
                                "intent": "delete"},
                          headers=bride_auth)
    check("delete succeeds", deleted.status_code == 200 and deleted.json().get("success") is True,
          deleted.text[:300])
    body = deleted.json()
    erasure = body.get("erasure") or {}
    check("the confirmation states the date the erasure runs", bool(erasure.get("due_at")))
    check("no wedding congratulations on a delete", body.get("congratulations") is False)
    check("the member is told what is erased and what is kept",
          bool(erasure.get("erased")) and bool(erasure.get("kept")))
    check("the English message names the date and the kept records",
          erasure.get("due_at", "")[:10] in (body.get("message_en") or ""), body.get("message_en", "")[:200])
    check("the account is closed and hidden now",
          A.get("status") == "deleted" and A.get("is_active") is False, A.get("status"))
    check("the data is still there during the window", A.get("full_name") == NAME)

    from hardening import ADMIN_KEY
    H_ADMIN = {"x-admin-key": ADMIN_KEY}
    csv_during = client.get("/api/admin/export/users.csv", headers=H_ADMIN)
    check("the admin export is served", csv_during.status_code == 200, csv_during.status_code)
    check("grace window: the export shows the record without the person",
          NAME not in csv_during.text and main.ERASURE.REMOVED_MEMBER in csv_during.text,
          csv_during.text[:400])

    print("=== 3b. A referrer's money record keeps the amount and loses the name ===")
    B["referral_stats"] = {
        "total": 1, "paid_count": 0,
        "ledger": [{"id": "RJ-1", "at": "2026-12-01T00:00:00", "type": "join_event",
                    "amount": 0, "from": ERASED_ID, "from_name": NAME,
                    "note": f"{NAME} same phone నుండి join (family)"}],
    }
    B["credit_history"] = [{"at": "2026-12-01T00:00:00", "change": 2,
                            "reason": "referral_friend_registered", "by": ERASED_ID,
                            "note": f"మీ referral తో {NAME} చేరారు (+2 ఉచిత క్రెడిట్స్)"}]
    check("referrer record seeded", main._persist_core_state())

    print("=== 4. Restore inside the window cancels the erasure ===")
    # The delete ended every session on purpose. Inside the window the password is
    # still there, so the member signs in again and restores from there.
    relogin = client.post("/api/auth/login-password",
                          json={"phone": PHONE, "password": "Synthetic-pass-1"})
    check("the member can sign in during the window", relogin.status_code == 200, relogin.text[:200])
    bride_auth = auth(ERASED_ID)
    restored = client.post(f"/api/profile/{ERASED_ID}/restore",
                           json={"tsap_id": ERASED_ID}, headers=bride_auth)
    check("restore inside the window succeeds", restored.status_code == 200, restored.text[:200])
    check("the scheduled erasure is cancelled",
          restored.json().get("erasure_cancelled") is True, restored.text[:200])
    check("the row is no longer marked for erasure",
          main.ERASURE.is_pending(A) is False and not A.get("erasure_due_at"))

    print("=== 5. Delete again, then let the stated date arrive ===")
    again = client.post("/api/user/delete-account",
                        json={"tsap_id": ERASED_ID, "reason": "privacy_other",
                              "intent": "delete"},
                        headers=bride_auth)
    check("second delete succeeds", again.status_code == 200, again.text[:200])
    due = str(A.get("erasure_due_at") or "")
    check("a due date was recorded", bool(due), due)
    credits_before = A.get("credits")

    # The member is not erased before the date: run the sweep as if the clock had
    # not arrived yet.
    early = main._erasure_cycle(now=datetime.utcnow())
    check("the sweep does nothing before the stated date",
          all(r.get("tsap_id") != ERASED_ID for r in early.get("results", [])), early)

    # Now the date arrives.
    A["erasure_due_at"] = (datetime.utcnow() - timedelta(seconds=1)).replace(microsecond=0).isoformat()
    cycle = main._erasure_cycle(now=datetime.utcnow())
    erased_run = next((r for r in cycle.get("results", []) if r.get("tsap_id") == ERASED_ID), {})
    check("the sweep erases the account on the stated date",
          erased_run.get("state") == "erased", cycle)

    print("=== 6. Go and LOOK for the person in every store ===")
    report = {}

    # 6a. The profile row.
    row = next((u for u in main.DB_USERS if u.get("tsap_id") == ERASED_ID), {})
    row_text = json.dumps(row, ensure_ascii=False, default=str)
    row_hits = [n for n in NEEDLES if n in row_text]
    report["profile row (data_db.json users)"] = (not row_hits, row_hits or "no marker in the row")

    # 6b. The core store file, as bytes.
    core_file = Path(main.DBSTORE.DB_FILE)
    core_text = core_file.read_text(encoding="utf-8", errors="ignore") if core_file.exists() else ""
    core_hits = [n for n in NEEDLES if n in core_text]

    # Report the file by section, because one section is supposed to keep the
    # name and phone: the payment row, held for the statutory retention period.
    core = json.loads(core_text) if core_text.strip() else {}
    section_hits = {}
    for key, value in core.items():
        blob = json.dumps(value, ensure_ascii=False, default=str)
        hits = [n for n in NEEDLES if n in blob]
        if hits:
            section_hits[key] = hits
    non_financial = {k: v for k, v in section_hits.items() if k != "payments"}
    report["core store file, every section except payments"] = (
        not non_financial, non_financial or "no marker in users/interests/otps/digest/reports")
    report["core store file, payments section (retained by design)"] = (
        False, section_hits.get("payments", "no payment row for this member"))

    # 6c. Photographs and other media on disk, by file name and by pointer.
    media_needles = [ERASED_ID]
    disk_hits = media_hits(media_needles)
    report["media directories (photos, cards, voice, jathakam)"] = (
        not disk_hits, disk_hits or "no file named for this member")

    # 6d. Interest rows, both directions.
    interest_hits = []
    for i in main.DB_INTERESTS:
        if ERASED_ID not in {i.get("from_id"), i.get("to_id")}:
            continue
        blob = json.dumps(i, ensure_ascii=False, default=str)
        interest_hits += [n for n in NEEDLES if n in blob]
    kept_rows = [i for i in main.DB_INTERESTS
                 if ERASED_ID in {i.get("from_id"), i.get("to_id")}]
    report["interest rows, both directions"] = (not interest_hits, interest_hits or "note and names blanked")
    check("both interest rows survive the erasure", len(kept_rows) == 2, len(kept_rows))

    # 6e. Verification records and the rest of the ecosystem store.
    eco_text = ""
    eco_path = Path(os.environ["MANA_VIVAHA_ECOSYSTEM_FILE"])
    if eco_path.exists():
        eco_text = eco_path.read_text(encoding="utf-8", errors="ignore")
    eco_hits = [n for n in NEEDLES if n in eco_text]
    report["ecosystem store (verification documents, tickets, family)"] = (
        not eco_hits, eco_hits or "verification record gone, ticket name blanked")

    # 6f. Identity SQLite: members, credentials, sessions, OTP challenges.
    identity_db = os.environ["MANA_VIVAHA_IDENTITY_DB"]
    identity_hits = sqlite_text(identity_db, NEEDLES)
    report["identity SQLite (name, phone, email, password hash, sessions, OTP)"] = (
        not identity_hits, identity_hits or "no marker in any table")

    # 6g. Enterprise SQLite: registration draft, media quarantine, outbox, grants.
    enterprise_hits = sqlite_text(identity_db, [NAME, PHONE, EMAIL, "idem-marker-5511",
                                                f"{ERASED_ID}-id-document.jpg"])
    # registration_idempotency and media_quarantine live in the same file.
    report["enterprise SQLite (registration draft, quarantine, outbox)"] = (
        not enterprise_hits, enterprise_hits or "no marker in any table")

    # 6h. Every other file in the isolated state directory.
    other_hits = [h for h in file_hits(NEEDLES) if not h.startswith("data_db.json:")]
    report["every other file in the state directory"] = (
        not other_hits, other_hits or "no marker in any other file")

    # 6i. The admin CSV export.
    csv_text = ""
    try:
        from fastapi.testclient import TestClient as _TC
        csv_text = main._csv_response(["profile_id", "name"], [["x", "y"]], "probe.csv").body.decode()
    except Exception:
        pass
    csv_after = client.get("/api/admin/export/users.csv", headers=H_ADMIN)
    csv_leak = NAME in csv_after.text or ERASED_ID in csv_after.text
    report["admin CSV export (users.csv)"] = (
        not csv_leak, "row and name absent" if not csv_leak else csv_after.text[:300])

    for store, (clean, detail) in report.items():
        print(("  ERASED     " if clean else "  NOT ERASED ") + store + "  | " + str(detail))
    expected_retention = {"core store file, payments section (retained by design)"}
    check("every store reports Erased except the payment row the ruling keeps",
          all(clean for store, (clean, _d) in report.items() if store not in expected_retention),
          [s for s, (c, _d) in report.items() if not c and s not in expected_retention])

    print("=== 7. What the erasure keeps, and keeps truthful ===")
    payment = next((p for p in main.DB_PAYMENTS if p.get("tsap_id") == ERASED_ID), {})
    check("the payment row survives with its name and phone",
          payment.get("full_name") == NAME and payment.get("phone") == PHONE, payment)
    check("credits are not zeroed or paid out", row.get("credits") == credits_before,
          (row.get("credits"), credits_before))
    audit_path = Path(main.ERASURE.audit_log_path())
    audit_text = audit_path.read_text(encoding="utf-8") if audit_path.exists() else ""
    check("one audit line records the account and the date",
          '"account_erased"' in audit_text and ERASED_ID in audit_text)
    check("the audit line carries no name or phone",
          NAME not in audit_text and PHONE not in audit_text)
    check("the erased row keeps an opaque id and no person",
          row.get("tsap_id") == ERASED_ID and row.get("erasure_state") == "erased"
          and not row.get("full_name") and not row.get("phone"), row)

    print("=== 8. After erasure: no sign-in, no restore, no profile ===")
    login = client.post("/api/auth/login-password",
                        json={"phone": PHONE, "password": "Synthetic-pass-1"})
    check("the erased account cannot sign in", login.status_code >= 400, login.status_code)
    after = client.post(f"/api/profile/{ERASED_ID}/restore",
                        json={"tsap_id": ERASED_ID}, headers=auth(ERASED_ID))
    check("restore after erasure is refused", after.status_code == 409, after.text[:200])
    other_view = client.get(f"/api/interest/inbox/{OTHER_ID}", headers=groom_auth)
    if other_view.status_code == 200:
        rows = other_view.json().get("received", [])
        rendered = json.dumps(rows, ensure_ascii=False)
        referrer_blob = json.dumps({"ledger": B.get("referral_stats", {}).get("ledger", []),
                                "credit_history": B.get("credit_history", [])}, ensure_ascii=False)
    check("the referrer's ledger keeps the row and loses the name",
          NAME not in referrer_blob and "RJ-1" in referrer_blob
          and main.ERASURE.REMOVED_MEMBER in referrer_blob, referrer_blob[:300])
    check("the counterparty sees 'Removed member', not the person",
              NAME not in rendered and "Removed member" in rendered, rendered[:300])

    print("=== 9. A live account is untouched by the sweep ===")
    check("the other member is still whole", B.get("full_name") == "Synthetic Counterparty")

print()
print(f"{len(PASS)} passed, {len(FAIL)} failed")
if FAIL:
    print("FAILED:")
    for name in FAIL:
        print("  - " + name)
    sys.exit(1)

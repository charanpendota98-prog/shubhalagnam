"""Store-by-store proof that DELETE MY ACCOUNT erases, for one synthetic member.

This is evidence, not a pass/fail unit test: it prints what each store held
BEFORE, what it held inside the stated grace window, and what it held AFTER the
erasure ran, with the actual values read out of each store rather than a claim
that a search found nothing.

Run from the repository root with the backend dependencies installed:
    python backend/test_erasure_store_proof.py

Synthetic members only, isolated stores only (test_storage.isolate_test_stores),
no external messaging, no production data.
"""
from __future__ import annotations

import hashlib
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
from test_storage import isolate_test_stores  # noqa: E402

ROOT = isolate_test_stores("erasure-store-proof")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token, ADMIN_KEY  # noqa: E402
import main  # noqa: E402
import erasure as ERASURE  # noqa: E402
import ecosystem3 as ECO  # noqa: E402
import enterprise_sql as ESQL  # noqa: E402
import identity_repo as IDENTITY  # noqa: E402
import paypro as PP  # noqa: E402
import spotlight as SPOT  # noqa: E402
import referral as REFERRAL  # noqa: E402
import advanced11 as A11  # noqa: E402
import backup39 as BACKUP  # noqa: E402

TID = "PRF-ERASE-001"
NAME = "Synthetic Erasure Person"
PHONE = "9100011111"
EMAIL = "erase.proof@test.invalid"
PASSWORD_HASH = "pbkdf2$proof$test-fake-0123456789abcdef"
NOTE_SENT = "SECRET-NOTE-THE-MEMBER-WROTE"
NOTE_RECEIVED = "SECRET-NOTE-THE-MEMBER-RECEIVED"
COUNTERPARTY = "PRF-ERASE-002"
REFERRER = "PRF-ERASE-003"

MARKERS = {
    "name": NAME,
    "phone": PHONE,
    "email": EMAIL,
    "password_hash": PASSWORD_HASH,
    "note_sent": NOTE_SENT,
    "note_received": NOTE_RECEIVED,
}

MEDIA = {
    "photo": (main.PHOTO_MEDIA_DIR, f"{TID}-250101120000-aaaaaa.jpg"),
    "selfie": (main.PHOTO_MEDIA_DIR, f"{TID}-selfie-250101120500-bbbbbb.jpg"),
    "voice": (main.VOICE_MEDIA_DIR, f"{TID}-voice-250101121000-cccccc.webm"),
    "jathakam": (main.JATHAKAM_MEDIA_DIR, f"{TID}-jathakam-250101121500-dddddd.pdf"),
    "card": (main.CARD_MEDIA_DIR, f"{TID}.png"),
}


def member(tsap_id: str, name: str, gender: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": gender, "age": 29,
        "phone": phone, "email": EMAIL if tsap_id == TID else f"{tsap_id.lower()}@test.invalid",
        "email_verified": True, "password_hash": PASSWORD_HASH if tsap_id == TID else "pbkdf2$x$test-fake-other",
        "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
        "credits": 4, "plan": "FREE", "wallet": 0, "caste": "Reddy", "sub_caste": "",
        "district": "Hyderabad", "state": "TS", "education": "B.Tech", "education_detail": "JNTU",
        "job": "Engineer", "company": "Test Employer", "salary": "6-8 LPA", "height": "5'7\"",
        "marital_status": "Never Married", "star": "Rohini", "rasi": "Taurus",
        "about_myself": "Synthetic profile for the erasure store proof.",
        "expectations": "Synthetic.", "family_details": "Synthetic family detail.",
        "family_type": "Nuclear", "photo_url": "", "photo_urls": [], "photo_status": "approved",
        "photo_private": False, "privacy_mode": "public", "review_state": "draft",
        "referral_code": "PRF" + tsap_id[-3:],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


PERSON = member(TID, NAME, "Groom", PHONE)
OTHER = member(COUNTERPARTY, "Synthetic Counterparty", "Bride", "9100011112")
REF = member(REFERRER, "Synthetic Referrer", "Bride", "9100011113")


def write_media() -> None:
    for label, (directory, filename) in MEDIA.items():
        os.makedirs(directory, exist_ok=True)
        body = ("synthetic %s bytes for %s" % (label, TID)).encode()
        with open(os.path.join(directory, filename), "wb") as fh:
            fh.write(body)


def media_snapshot() -> list:
    rows = []
    for label, (directory, filename) in MEDIA.items():
        path = os.path.join(directory, filename)
        if os.path.isfile(path):
            with open(path, "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()[:16]
            rows.append("%s: %s (%d bytes, sha256 %s)" % (label, filename, os.path.getsize(path), digest))
        else:
            rows.append("%s: ABSENT (%s)" % (label, filename))
    # Anything else on disk that starts with the member id.
    extra = []
    for label, directory in (("photos", main.PHOTO_MEDIA_DIR), ("cards", main.CARD_MEDIA_DIR),
                             ("voice", main.VOICE_MEDIA_DIR), ("jathakam", main.JATHAKAM_MEDIA_DIR)):
        for path in sorted(Path(directory).glob(TID + "*")) if os.path.isdir(directory) else []:
            if os.path.isfile(path):
                extra.append("%s/%s" % (label, path.name))
    return rows + (["other files by id: " + ", ".join(sorted(set(extra)))] if extra else ["other files by id: none"])


def core_section_counts() -> dict:
    """Marker counts per section of the core store file, read from disk."""
    path = os.environ["TSAP_DB_FILE"]
    if not os.path.exists(path):
        return {"<missing>": 0}
    data = json.load(open(path, encoding="utf-8"))
    out = {}
    for section, value in data.items():
        text = json.dumps(value, ensure_ascii=False, default=str)
        hits = {label: text.count(marker) for label, marker in MARKERS.items()}
        out[section] = {k: v for k, v in hits.items() if v} or "clean"
    return out


def sqlite_marker_scan() -> dict:
    """Every table of every SQLite store in the state directory, searched for the markers."""
    out = {}
    for path in sorted(Path(ROOT).rglob("*.sqlite3")):
        conn = sqlite3.connect(str(path))
        try:
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            for table in tables:
                try:
                    rows = conn.execute('SELECT * FROM "%s"' % table).fetchall()
                except Exception as exc:
                    out["%s.%s" % (path.name, table)] = "unreadable: %s" % str(exc)[:60]
                    continue
                blob = json.dumps(rows, default=str)
                hits = {label: blob.count(marker) for label, marker in MARKERS.items()}
                if any(hits.values()):
                    out["%s.%s" % (path.name, table)] = {k: v for k, v in hits.items() if v}
        finally:
            conn.close()
    return out or {"every SQLite table": "clean"}


def json_store_marker_scan() -> dict:
    """Every JSON/JSONL state file outside the core database, searched for the markers."""
    out = {}
    core = os.path.realpath(os.environ["TSAP_DB_FILE"])
    for path in sorted(Path(ROOT).rglob("*")):
        if not path.is_file() or path.suffix not in {".json", ".jsonl"}:
            continue
        if os.path.realpath(str(path)) == core:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        hits = {label: text.count(marker) for label, marker in MARKERS.items()}
        if any(hits.values()):
            out[str(path.relative_to(ROOT))] = {k: v for k, v in hits.items() if v}
    return out or {"every other JSON state file": "clean"}


def profile_row_view() -> str:
    row = next((u for u in main.DB_USERS if u.get("tsap_id") == TID), None)
    if not row:
        return "ROW ABSENT"
    keys = sorted(row.keys())
    present = {label: (marker in json.dumps(row, default=str)) for label, marker in MARKERS.items()}
    return "fields=%d %s | markers present: %s" % (
        len(keys), ",".join(keys),
        ", ".join(k for k, v in present.items() if v) or "none")


def interest_view() -> str:
    rows = [i for i in main.DB_INTERESTS
            if TID in {str(i.get("from_id") or "").upper(), str(i.get("to_id") or "").upper()}]
    parts = []
    for row in rows:
        direction = "sent" if str(row.get("from_id") or "").upper() == TID else "received"
        parts.append("%s: status=%s note=%r from_name=%r to_name=%r from_erased=%s to_erased=%s" % (
            direction, row.get("status"), row.get("note"), row.get("from_name"), row.get("to_name"),
            row.get("from_erased"), row.get("to_erased")))
    return " | ".join(parts) or "no rows"


def payment_view() -> str:
    rows = [p for p in main.DB_PAYMENTS if str(p.get("tsap_id") or "").upper() == TID]
    if not rows:
        return "no rows"
    return " | ".join("order=%s amount=%s name=%r phone=%r" % (
        p.get("order_id"), p.get("amount"), p.get("full_name"), p.get("phone")) for p in rows)


def audit_view() -> str:
    path = ERASURE.audit_log_path()
    if not os.path.exists(path):
        return "no audit line"
    lines = [json.loads(l) for l in open(path, encoding="utf-8").read().splitlines() if l.strip()]
    mine = [l for l in lines if l.get("tsap_id") == TID]
    if not mine:
        return "no audit line"
    return " | ".join(json.dumps({k: v for k, v in l.items() if k != "stores"})
                      for l in mine) + " (no name, no phone: %s)" % (
        "confirmed" if NAME not in json.dumps(mine) and PHONE not in json.dumps(mine) else "LEAK")


def csv_view(client) -> str:
    res = client.get("/api/admin/export/users.csv", headers={"X-Admin-Key": ADMIN_KEY})
    if res.status_code != 200:
        return "HTTP %s" % res.status_code
    lines = [l for l in res.text.splitlines() if TID in l]
    if not lines:
        return "no row for %s" % TID
    return lines[0]


def ecosystem_view() -> str:
    state = json.load(open(os.environ["MANA_VIVAHA_ECOSYSTEM_FILE"], encoding="utf-8"))
    ver = [r for r in state.get("verification_records", []) if str(r.get("tsap_id")) == TID]
    tickets = [t for t in state.get("support_tickets", []) if str(t.get("tsap_id")) == TID]
    return "verification records=%d%s | support tickets=%d names=%r" % (
        len(ver), (" " + json.dumps(ver, default=str)[:160]) if ver else "",
        len(tickets), [t.get("member_name") for t in tickets])


def sql_view() -> str:
    conn = sqlite3.connect(os.environ["MANA_VIVAHA_IDENTITY_DB"])
    try:
        ent = sqlite3.connect(str(Path(ROOT) / "quality-state" / "identity_phase2.sqlite3"))
        try:
            draft = ent.execute(
                "SELECT tsap_id, substr(response_json,1,120) FROM registration_idempotency WHERE tsap_id=?",
                (TID,)).fetchall()
            quarantine = ent.execute(
                "SELECT count(*) FROM media_quarantine WHERE tsap_id=?", (TID,)).fetchone()[0]
            outbox = ent.execute(
                "SELECT count(*) FROM notification_outbox WHERE recipient_id=?", (TID,)).fetchone()[0]
        finally:
            ent.close()
        row = conn.execute(
            "SELECT full_name, normalized_phone, email, account_status FROM identity_members WHERE tsap_id=?",
            (TID,)).fetchall()
        cred = conn.execute(
            "SELECT password_hash FROM identity_credentials WHERE tsap_id=?", (TID,)).fetchall()
        sessions = conn.execute(
            "SELECT count(*) FROM member_sessions WHERE tsap_id=? AND revoked_at IS NULL",
            (TID,)).fetchone()[0]
    finally:
        conn.close()
    return ("registration draft rows=%d %s | quarantine=%d | outbox=%d | identity row=%s | credential=%s | live sessions=%d"
            % (len(draft), draft, quarantine, outbox, row, cred, sessions))


def publication_view() -> str:
    """The stores that keep a copy of the profile for publication or money."""
    spot = [r for r in SPOT._load_spotlights() if str(r.get("tsap_id") or "").upper() == TID]
    payouts = [r for r in REFERRAL.PAYOUTS if str(r.get("tsap_id") or "").upper() == TID]
    stories = [r for r in A11.STORIES if str(r.get("tsap_id") or "").upper() == TID]
    return "spotlight rows=%d %s | referral payouts=%d %s | stories=%d %s" % (
        len(spot), json.dumps([{k: r.get(k) for k in ("promo_id", "full_name", "caste", "status")} for r in spot]),
        len(payouts), json.dumps([{k: r.get(k) for k in ("id", "name", "upi_id", "amount", "status")} for r in payouts]),
        len(stories), json.dumps([{k: r.get(k) for k in ("story_id", "couple_names")} for r in stories]))


def backup_view() -> str:
    if not backup_bytes:
        return "no snapshot taken"
    import io as _io
    import zipfile as _zip
    hits = []
    with _zip.ZipFile(_io.BytesIO(backup_bytes)) as zf:
        for info in zf.infolist():
            try:
                blob = zf.read(info.filename).decode("utf-8", errors="ignore")
            except Exception:
                continue
            if NAME in blob or PHONE in blob:
                hits.append(info.filename)
    return ("a snapshot taken BEFORE the erasure still contains the member in %s "
            "(backup rotation keeps %d snapshots; the erasure does not rewrite them)"
            % (", ".join(hits) if hits else "nothing", BACKUP.KEEP_SNAPS))


def report(title: str) -> None:
    print("\n" + title)
    print("  profile row (data_db.json users):      " + profile_row_view())
    print("  interest rows (both directions):       " + interest_view())
    print("  payment rows (financial store):        " + payment_view())
    print("  verification docs + tickets:           " + ecosystem_view())
    print("  registration draft / SQL slices:       " + sql_view())
    print("  media files on disk:                   " + " ; ".join(media_snapshot()))
    print("  spotlight / referral payouts / stories: " + publication_view())
    print("  backup snapshot:                       " + backup_view())
    print("  audit rows:                            " + audit_view())
    print("  core file, marker count by section:    " + json.dumps(core_section_counts()))
    print("  other JSON state files:                " + json.dumps(json_store_marker_scan()))
    print("  every SQLite table:                    " + json.dumps(sqlite_marker_scan()))


print("=" * 78)
print("STORE-BY-STORE ERASURE PROOF - synthetic member %s (%s)" % (TID, NAME))
print("isolated root: %s" % ROOT)
print("=" * 78)

with TestClient(main.app, raise_server_exceptions=False) as client:
    # ── Seed ────────────────────────────────────────────────────────────────
    PERSON.update({
        "photo_url": "/photos/" + MEDIA["photo"][1],
        "photo_urls": ["/photos/" + MEDIA["photo"][1]],
        "selfie_url": "/photos/" + MEDIA["selfie"][1],
        "voice_url": "/voice/" + MEDIA["voice"][1],
        "jathakam_url": "/jathakam/" + MEDIA["jathakam"][1],
        "card_url": "/cards/" + MEDIA["card"][1],
        "id_verified": True, "id_verification_method": "aadhaar_offline",
        "family_details": "Synthetic family detail.",
    })
    REF["referral_stats"] = {"ledger": [{"from": TID, "from_name": NAME, "amount": 50,
                                        "note": NAME + " joined through your referral"}]}
    main.DB_USERS[:] = [PERSON, OTHER, REF]
    main.DB_INTERESTS[:] = [
        {"request_id": "REQ-PROOF-1", "from_id": TID, "to_id": COUNTERPARTY,
         "from_name": NAME, "to_name": OTHER["full_name"], "note": NOTE_SENT,
         "observations": ["Synthetic observation about the member"], "status": "accepted",
         "contact_shared": True, "credit_spent": 1, "credit_refunded": False,
         "created_at": datetime.now(timezone.utc).isoformat()},
        {"request_id": "REQ-PROOF-2", "from_id": COUNTERPARTY, "to_id": TID,
         "from_name": OTHER["full_name"], "to_name": NAME, "note": NOTE_RECEIVED,
         "observations": [], "status": "pending", "contact_shared": False,
         "credit_spent": 1, "credit_refunded": False,
         "created_at": datetime.now(timezone.utc).isoformat()},
    ]
    main.DB_PAYMENTS[:] = [{
        "order_id": "ORD-PROOF-1", "tsap_id": TID, "plan": "S_99", "amount": 200,
        "status": "paid", "utr": "UTR-PROOF", "full_name": NAME, "phone": PHONE,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }]
    PP.PAY_ORDERS.append({"id": "ORD-PROOF-1", "pay_order_id": "ORD-PROOF-1", "tsap_id": TID,
                          "purpose": "credits", "ref": "S_99", "amount": 200, "final_amount": 200,
                          "status": "paid", "full_name": NAME, "phone": PHONE})
    main.DB_OTPS[PHONE] = {"code": "123456", "expires": datetime.now(timezone.utc).isoformat()}
    main.VERIFIED_PHONES.add(PHONE)
    main.VERIFIED_PHONE_AT[PHONE] = datetime.now(timezone.utc).isoformat()
    main.DB_VIEWS[:] = [{"tsap_id": TID, "viewed_id": COUNTERPARTY, "at": "2026-12-21T00:00:00"}]
    main.DB_SAVES[:] = [{"tsap_id": COUNTERPARTY, "saved_id": TID, "at": "2026-12-21T00:00:00"}]
    write_media()
    main._reindex_users()
    main._persist_core_state()

    ECO.submit_verification_evidence(PERSON, "government_id",
                                     summary="Aadhaar document supplied, number redacted",
                                     document_type="aadhaar_offline")
    ECO.create_support_ticket(PERSON, "refund", "Refund query",
                              "Synthetic ticket body for the store proof.")
    ESQL.record_idempotent_registration("idem-proof-1", PHONE, TID,
                                        {"tsap_id": TID, "full_name": NAME, "phone": PHONE})
    IDENTITY.register_session(PERSON, device_label="Proof browser")
    IDENTITY.record_otp_challenge(PHONE, purpose="login")

    SPOT._save_spotlights(SPOT._load_spotlights() + [{
        "promo_id": "SPOT-PROOF-1", "tsap_id": TID, "full_name": NAME, "gender": "Groom",
        "age": 29, "caste": "Reddy", "subcaste": "", "district": "Hyderabad",
        "education": "B.Tech", "job": "Engineer", "height": "5'7\"",
        "headline": "Synthetic spotlight headline", "pitch_text": "Synthetic pitch",
        "photo_url": "/photos/" + MEDIA["photo"][1], "video_url": "",
        "plan": "SPOT_3", "amount": 99, "payment_status": "verified", "status": "active",
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
    }])
    REFERRAL.PAYOUTS.append({"id": "PAY-PROOF-1", "tsap_id": TID, "name": NAME, "code": "PRF001",
                             "amount": 500, "method": "upi", "upi_id": "synthetic@okhdfcbank",
                             "bank": {}, "status": "requested", "requested_at": "2026-12-21T00:00:00",
                             "utr": "", "note": "", "tier": "BRONZE"})
    # Money that moved keeps the name; money that has not moved does not.
    REFERRAL.PAYOUTS.append({"id": "PAY-PROOF-2", "tsap_id": TID, "name": NAME, "code": "PRF001",
                             "amount": 300, "method": "upi", "upi_id": "synthetic@okhdfcbank",
                             "bank": {}, "status": "paid", "requested_at": "2026-11-01T00:00:00",
                             "utr": "UTR-PROOF-PAID", "note": "", "tier": "BRONZE"})
    REFERRAL.save_state()
    A11.STORIES.append({"story_id": "STORY-PROOF-1", "tsap_id": TID, "partner_id": COUNTERPARTY,
                        "couple_names": NAME + " & Synthetic Counterparty",
                        "text": "Synthetic story text written by the member.",
                        "photo_url": "", "district": "Hyderabad", "status": "approved",
                        "likes": 0, "created_at": "2026-12-21T00:00:00", "reviewed_at": "",
                        "review_note": ""})
    A11.save_stories()
    backup_bytes, _backup_name = BACKUP.export_zip()

    print("\n1. BEFORE - what each store holds for this member")
    report("   BEFORE")
    print("  admin CSV row:                         " + csv_view(client))

    # ── The member confirms DELETE MY ACCOUNT ───────────────────────────────
    auth = {"Authorization": "Bearer " + sign_token(TID)}
    preview = client.get("/api/user/erasure-preview?tsap_id=" + TID, headers=auth)
    print("\n2. PREVIEW served before confirming (HTTP %s)" % preview.status_code)
    pv = preview.json()
    print("   grace_days=%s  due_at=%s" % (pv.get("grace_days"), pv.get("due_at")))
    print("   erased list: " + "; ".join(i["en"] for i in pv.get("erased", [])))
    print("   kept list:   " + "; ".join(i["en"] for i in pv.get("kept", [])))

    deleted = client.post("/api/user/delete-account",
                          json={"tsap_id": TID, "reason": "privacy_other", "intent": "delete"},
                          headers=auth)
    body = deleted.json()
    print("\n3. DELETE MY ACCOUNT confirmed (HTTP %s)" % deleted.status_code)
    print("   erasure: %s" % json.dumps(body.get("erasure", {}).get("due_at")))
    print("   session_ended=%s contact_access_revoked=%s" % (
        body.get("session_ended"), body.get("contact_access_revoked")))
    print("   message_en: " + str(body.get("message_en"))[:400])

    print("\n4. INSIDE THE STATED WINDOW (day 0) - data deliberately still there")
    report("   WINDOW")
    print("  admin CSV row:                         " + csv_view(client))

    # ── The stated date arrives ─────────────────────────────────────────────
    due = str(main._find_user(TID).get("erasure_due_at") or "")
    later = datetime.fromisoformat(due) + timedelta(minutes=1)
    print("\n5. THE STATED DATE ARRIVES (%s) - the sweep runs" % due)
    sweep = main._erasure_cycle(later)
    print("   sweep: %s" % json.dumps({"due": sweep.get("due"),
                                       "results": [{k: v for k, v in r.items() if k != "stores"}
                                                   for r in sweep.get("results", [])]}))

    print("\n6. AFTER - what each store holds now")
    report("   AFTER")
    print("  admin CSV row:                         " + csv_view(client))
    print("  sign-in after erasure:                 HTTP %s %s" % (
        client.post("/api/auth/login-password", json={"phone": PHONE, "password": "whatever"}).status_code,
        client.post("/api/auth/login-password", json={"phone": PHONE, "password": "whatever"}).json().get("message_en")
        or client.post("/api/auth/login-password", json={"phone": PHONE, "password": "whatever"}).json().get("detail")))
    fresh = {"Authorization": "Bearer " + sign_token(TID)}
    restore_after = client.post("/api/user/restore-visibility", json={"tsap_id": TID}, headers=fresh)
    print("  restore after erasure:                 HTTP %s %s" % (
        restore_after.status_code, str(restore_after.json().get("error") or restore_after.json().get("detail"))[:80]))
    print("  counterparty sees in inbox:            " + json.dumps(
        [r.get("requester", {}).get("full_name")
         for r in client.get("/api/interest/inbox/" + COUNTERPARTY,
                             headers={"Authorization": "Bearer " + sign_token(COUNTERPARTY)}
                             ).json().get("received", [])]))
    print("  referrer ledger:                       " + json.dumps(
        main._find_user(REFERRER).get("referral_stats")))
    other_row = main._find_user(COUNTERPARTY) or {}
    print("  other member untouched:                OTHER row fields=%d, name present=%s" % (
        len(other_row), other_row.get("full_name") == OTHER["full_name"]))

print("\nPROOF COMPLETE. Files under %s (deleted on exit)." % ROOT)

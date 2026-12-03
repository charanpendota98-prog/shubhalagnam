"""Step 10b: the SQLite money DB rides the WAVE-39 backup/restore flow.

  • export_zip archives a consistent, restore-verified snapshot of
    referral_ledger.sqlite3 (integrity_check + append-only triggers).
  • The API-served archive OMITS the money DB (device_hash ban values,
    wallet rows: fraud-gate doctrine); internal snapshots keep it.
  • import_zip round-trips the ledger atomically (WAL sidecars cleared),
    refuses a corrupt member, and treats a shrinking ledger as destructive.
"""
import io
import json
import os
import sqlite3
import sys
import zipfile

os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("referral-backup")
with open(os.environ["TSAP_DB_FILE"], "w", encoding="utf-8") as fh:
    json.dump({
        "storage_format": "mana-vivaha-core-db-v1", "saved_at": "2026-12-04T00:00:00",
        "users": [], "interests": [], "payments": [], "otps": {},
        "verified_phones": [], "views": [], "saves": [], "digest": [],
    }, fh)

import backup39 as BACKUP  # noqa: E402
import referral_ledger as RL  # noqa: E402
import referral_milestones as RM  # noqa: E402

PASSED, FAILED = [], []


def check(name, cond, detail=""):
    if cond:
        PASSED.append(name)
        print(f"  ✅ {name}")
    else:
        FAILED.append(name)
        print(f"  ❌ {name}  | {detail}")


LEDGER = os.environ["MANA_VIVAHA_REFERRAL_LEDGER_FILE"]
MONEY_NAME = os.path.basename(LEDGER)

# Seed the money DB: one minted commission (real engine write) + one ban row
# carrying a device_hash (the API-omission test needs it present in the DB).
conn = RL.connect()
mint = RM.mint_with_milestones(
    conn, provider="razorpay", payment_id="pay_backup1", referrer="TSAP-REF",
    referred="TSAP-M-1", settled_at="2026-12-01T00:00:00+00:00")
assert mint["created"], mint
import referral_admin as RAdmin  # noqa: E402
RAdmin.ban_cluster(conn, kind="device_hash", value="deadbeefcafe1234",
                   reason="backup test", admin="owner")
live_entries = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
live_balance = RL.balance_paise(conn, "TSAP-REF")["pending_paise"]
conn.close()
check("fixture: money DB seeded with a minted row", live_entries >= 1, live_entries)

# ---- export: the money DB is in the zip, consistent and armoured --------------
blob, name = BACKUP.export_zip()
zf = zipfile.ZipFile(io.BytesIO(blob))
check("export archives the money DB", MONEY_NAME in zf.namelist(), zf.namelist()[:6])
meta = json.loads(zf.read("meta.json").decode("utf-8"))
check("meta flags the money DB as archived",
      meta.get("money_db", {}).get("archived") is True, meta.get("money_db"))
raw = zf.read(MONEY_NAME)
fd, tmp = __import__("tempfile").mkstemp(suffix=".sqlite3")
os.close(fd)
with open(tmp, "wb") as f:
    f.write(raw)
snap_conn = sqlite3.connect(tmp)
integrity = snap_conn.execute("PRAGMA integrity_check").fetchone()[0]
snap_entries = snap_conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
triggers = {r[0] for r in snap_conn.execute(
    "SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()}
snap_conn.close()
os.unlink(tmp)
check("archived snapshot passes integrity_check", integrity == "ok", integrity)
check("archived snapshot has every live entry", snap_entries == live_entries,
      (snap_entries, live_entries))
check("archived snapshot keeps append-only triggers",
      {"entries_no_update", "entries_no_delete"} <= triggers, triggers)

# ---- API variant: the money DB is omitted entirely ------------------------------
api_blob, _ = BACKUP.export_zip_api()
azf = zipfile.ZipFile(io.BytesIO(api_blob))
check("API archive omits the money DB", MONEY_NAME not in azf.namelist(), azf.namelist()[:6])
api_meta = json.loads(azf.read("meta.json").decode("utf-8"))
check("API meta records the omission",
      MONEY_NAME in (api_meta.get("omitted_files") or []), api_meta.get("omitted_files"))

# ---- roundtrip: wipe the live DB, restore from the zip --------------------------
os.unlink(LEDGER)
for suf in ("-wal", "-shm"):
    if os.path.exists(LEDGER + suf):
        os.unlink(LEDGER + suf)
res = BACKUP.import_zip(blob, allow_destructive=True)
check("restore reports the money DB", res.get("money_db_entries") == live_entries,
      res.get("money_db_entries"))
check("restored file lands at the live ledger path", os.path.isfile(LEDGER), LEDGER)
check("stale WAL sidecars are cleared",
      not os.path.exists(LEDGER + "-wal"), LEDGER + "-wal")
conn = RL.connect()
back_entries = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
back_balance = RL.balance_paise(conn, "TSAP-REF")["pending_paise"]
back_triggers = {r[0] for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()}
conn.close()
check("restored ledger has every entry", back_entries == live_entries,
      (back_entries, live_entries))
check("restored balance matches the pre-wipe fold", back_balance == live_balance,
      (back_balance, live_balance))
check("restored ledger keeps append-only armour",
      {"entries_no_update", "entries_no_delete"} <= back_triggers, back_triggers)

# ---- corrupt money member refuses the whole restore ------------------------------
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    for info in zf.infolist():
        if info.filename == MONEY_NAME:
            z.writestr(MONEY_NAME, b"not a sqlite file at all")
        else:
            z.writestr(info, zf.read(info.filename))
try:
    BACKUP.import_zip(buf.getvalue(), allow_destructive=True)
    check("corrupt money member refuses restore", False, "no error raised")
except ValueError as exc:
    check("corrupt money member refuses restore", "ledger" in str(exc), str(exc)[:120])

# ---- a shrinking ledger is destructive ------------------------------------------
big = RL.connect()
RM.mint_with_milestones(
    big, provider="razorpay", payment_id="pay_backup2", referrer="TSAP-REF",
    referred="TSAP-M-2", settled_at="2026-12-02T00:00:00+00:00")
big.close()
# `blob` holds the OLD snapshot (fewer entries than the now-bigger live DB).
try:
    BACKUP.import_zip(blob, allow_destructive=False)
    check("shrinking ledger restore needs confirmation", False, "no error raised")
except BACKUP.DestructiveRestoreRequired as exc:
    check("shrinking ledger restore needs confirmation",
          "referral_ledger_entries" in str(exc), str(exc)[:140])
res2 = BACKUP.import_zip(blob, allow_destructive=True)
check("confirmed destructive restore proceeds", res2.get("money_db_entries") == live_entries,
      res2.get("money_db_entries"))

# ---- no ledger yet: export omits the member with an explicit meta flag -----------
conn = RL.connect()
conn.close()
os.unlink(LEDGER)
for suf in ("-wal", "-shm"):
    if os.path.exists(LEDGER + suf):
        os.unlink(LEDGER + suf)
blob2, _ = BACKUP.export_zip()
z2 = zipfile.ZipFile(io.BytesIO(blob2))
meta2 = json.loads(z2.read("meta.json").decode("utf-8"))
check("fresh install omits the money member", MONEY_NAME not in z2.namelist(), "")
check("omission is explicit in meta",
      meta2.get("money_db", {}).get("archived") is False, meta2.get("money_db"))
res3 = BACKUP.import_zip(blob2)
check("pre-step10 archive restores without a money member",
      res3.get("money_db_entries") is None, res3.get("money_db_entries"))

# ---- Arena #294 round 2 ---------------------------------------------------
# (a) A corrupt LIVE ledger must not block recovery from a valid backup.
with open(LEDGER, "wb") as f:
    f.write(b"garbage, not sqlite")
res4 = BACKUP.import_zip(blob, allow_destructive=True)
check("corrupt live ledger still restores from a valid backup",
      res4.get("money_db_entries") == live_entries, res4.get("money_db_entries"))
damaged = [p for p in os.listdir(os.path.dirname(LEDGER))
           if os.path.basename(p).startswith(os.path.basename(LEDGER) + ".damaged-")]
check("damaged live ledger is preserved, not overwritten", len(damaged) == 1, damaged)
conn = RL.connect()
check("restored-after-corruption entries match", conn.execute(
    "SELECT COUNT(*) FROM entries").fetchone()[0] == live_entries, "")
conn.close()
for p in damaged:
    os.unlink(os.path.join(os.path.dirname(LEDGER), p))

# (b) In-place restore: a connection held across the restore keeps working.
held = RL.connect()
held.execute("SELECT COUNT(*) FROM entries").fetchone()
BACKUP.import_zip(blob, allow_destructive=True)
try:
    seen = held.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
    check("connection held across restore sees restored rows",
          seen == live_entries, seen)
except Exception as exc:
    check("connection held across restore sees restored rows", False, str(exc)[:100])
finally:
    held.close()

# (c) Member found by the meta-recorded source name when the configured
# filename differs.
buf2 = io.BytesIO()
zf2 = zipfile.ZipFile(io.BytesIO(blob))
with zipfile.ZipFile(buf2, "w", zipfile.ZIP_DEFLATED) as z:
    for info in zf2.infolist():
        if info.filename == MONEY_NAME:
            z.writestr("old_ledger.sqlite3", zf2.read(info.filename))
        elif info.filename == "meta.json":
            m = json.loads(zf2.read("meta.json").decode("utf-8"))
            m["money_db"] = {"name": "old_ledger.sqlite3", "archived": True}
            m["files"]["old_ledger.sqlite3"] = m["files"].pop(MONEY_NAME)
            z.writestr("meta.json", json.dumps(m))
        else:
            z.writestr(info, zf2.read(info.filename))
os.unlink(LEDGER)
res5 = BACKUP.import_zip(buf2.getvalue())
check("renamed member restores via meta-recorded name",
      res5.get("money_db_entries") == live_entries, res5.get("money_db_entries"))

# (d) A spoofed sqlite (entries(x) + same-named triggers on a dummy table)
# is NOT restorable.
fd, spoof = __import__("tempfile").mkstemp(suffix=".sqlite3")
os.close(fd)
sp = sqlite3.connect(spoof)
sp.execute("CREATE TABLE entries (x INTEGER)")
sp.execute("CREATE TABLE dummy (y INTEGER)")
for tn in ("entries_no_update", "entries_no_delete", "entitlements_no_update",
           "entitlements_no_delete", "webhook_inbox_no_update", "webhook_inbox_no_delete"):
    _, op = tn.rsplit("_no_", 1)
    sp.execute(f"CREATE TRIGGER {tn} BEFORE {op.upper()} ON dummy BEGIN SELECT RAISE(ABORT,'x'); END")
sp.commit()
sp.close()
buf3 = io.BytesIO()
zf3 = zipfile.ZipFile(io.BytesIO(blob))
with zipfile.ZipFile(buf3, "w", zipfile.ZIP_DEFLATED) as z:
    for info in zf3.infolist():
        if info.filename == MONEY_NAME:
            z.writestr(MONEY_NAME, open(spoof, "rb").read())
        else:
            z.writestr(info, zf3.read(info.filename))
os.unlink(spoof)
try:
    BACKUP.import_zip(buf3.getvalue(), allow_destructive=True)
    check("spoofed schema + dummy triggers refused", False, "no error raised")
except ValueError as exc:
    check("spoofed schema + dummy triggers refused", "ledger" in str(exc), str(exc)[:120])

# (e) API manifest never claims the omitted member was archived.
api_blob2, _ = BACKUP.export_zip_api()
ameta = json.loads(zipfile.ZipFile(io.BytesIO(api_blob2)).read("meta.json").decode("utf-8"))
check("API meta marks the money DB omitted, not archived",
      ameta.get("money_db", {}).get("archived") is False
      and ameta.get("money_db", {}).get("omitted") is True, ameta.get("money_db"))
check("API meta count matches the files it lists",
      ameta.get("count") == len(ameta.get("files") or {}), ameta.get("count"))

# (f) A hostile meta money_db name refuses the restore.
buf4 = io.BytesIO()
zf4 = zipfile.ZipFile(io.BytesIO(blob))
with zipfile.ZipFile(buf4, "w", zipfile.ZIP_DEFLATED) as z:
    for info in zf4.infolist():
        if info.filename == "meta.json":
            m = json.loads(zf4.read("meta.json").decode("utf-8"))
            m["money_db"] = {"name": "../evil.sqlite3", "archived": True}
            z.writestr("meta.json", json.dumps(m))
        else:
            z.writestr(info, zf4.read(info.filename))
try:
    BACKUP.import_zip(buf4.getvalue(), allow_destructive=True)
    check("hostile meta money_db name refused", False, "no error raised")
except ValueError as exc:
    check("hostile meta money_db name refused", "money_db" in str(exc), str(exc)[:120])

print(f"\n=== RESULT: {len(PASSED)} pass / {len(FAILED)} fail ===")
if FAILED:
    print(f"FAILED: {FAILED}")
    sys.exit(1)
print("🏆 REFERRAL MONEY-DB BACKUP — ANNI TESTS PASS")

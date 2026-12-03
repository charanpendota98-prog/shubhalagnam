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

# ---- Arena #294 round 3 ---------------------------------------------------
import tempfile as _tempfile  # noqa: E402


def _member_bytes(build=None):
    """A ledger-shaped member built from the REAL schema (stamped like
    connect() does), optionally tweaked hostile by build(conn)."""
    fd, p = _tempfile.mkstemp(suffix=".sqlite3")
    os.close(fd)
    c = sqlite3.connect(p)
    c.executescript(RL._SCHEMA)
    c.execute("PRAGMA user_version=%d" % RL.SCHEMA_VERSION)
    if build:
        build(c)
    c.commit()
    c.close()
    with open(p, "rb") as fh:
        data = fh.read()
    os.unlink(p)
    return data


def _archive_with_member(member, meta_edit=None, base=None):
    """Repack an export (default: current live export) swapping the money
    member and/or the manifest."""
    src = zipfile.ZipFile(io.BytesIO(base if base is not None else BACKUP.export_zip()[0]))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for info in src.infolist():
            if info.filename == MONEY_NAME:
                continue
            if info.filename == "meta.json":
                m = json.loads(src.read("meta.json").decode("utf-8"))
                if meta_edit:
                    meta_edit(m)
                z.writestr("meta.json", json.dumps(m))
            else:
                z.writestr(info, src.read(info.filename))
        if member is not None:
            z.writestr(MONEY_NAME, member)
    return out.getvalue()


# Deterministic live state for the round-3 gate tests.
base3 = BACKUP.export_zip()[0]
BACKUP.import_zip(base3, allow_destructive=True)


# F1a: correctly-named triggers with NEUTERED bodies are refused.
def _neuter(c):
    c.execute("DROP TRIGGER entries_no_update")
    c.execute("CREATE TRIGGER entries_no_update BEFORE UPDATE ON entries "
              "BEGIN SELECT 1; END")


try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_neuter)),
                      allow_destructive=True)
    check("F1: neutered armour trigger refused", False, "no error raised")
except ValueError as exc:
    check("F1: neutered armour trigger refused", "ledger" in str(exc), str(exc)[:120])


# F1b: genuine armour PLUS an extra trigger is refused.
def _extra_trigger(c):
    c.execute("CREATE TRIGGER evil_after_insert AFTER INSERT ON entries "
              "BEGIN SELECT 1; END")


try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_extra_trigger)),
                      allow_destructive=True)
    check("F1: extra trigger on a money table refused", False, "no error raised")
except ValueError as exc:
    check("F1: extra trigger on a money table refused",
          "ledger" in str(exc), str(exc)[:120])


# F4: a same-named NON-unique index must not stand in for ux_entries_key.
# The attacker's table keeps every column NAME but drops the constraints
# (column UNIQUE, CHECK) and pre-empts the named unique index.
def _nonunique_index(c):
    c.executescript("""
DROP TABLE entries;
CREATE TABLE entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL, type TEXT NOT NULL,
  member TEXT, counterparty TEXT, amount_paise INTEGER NOT NULL,
  achievement_n INTEGER, generation INTEGER, provider TEXT, payment_id TEXT,
  settled_at TEXT, available_at TEXT, holdback_at TEXT, created_at TEXT NOT NULL,
  meta TEXT NOT NULL DEFAULT '{}');
CREATE INDEX ux_entries_key ON entries(key);
CREATE UNIQUE INDEX ux_entries_achievement_gen
  ON entries(member, achievement_n, generation) WHERE type = 'milestone_bonus';
CREATE INDEX ix_entries_member ON entries(member);
CREATE INDEX ix_entries_payment ON entries(payment_id);
CREATE TRIGGER entries_no_update BEFORE UPDATE ON entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER entries_no_delete BEFORE DELETE ON entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
""")


try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_nonunique_index)),
                      allow_destructive=True)
    check("F4: non-unique index pre-empting ux_entries_key refused",
          False, "no error raised")
except ValueError as exc:
    check("F4: non-unique index pre-empting ux_entries_key refused",
          "ledger" in str(exc), str(exc)[:120])


# ---- Arena #294 round 4 ---------------------------------------------------
# F4-comment: the type CHECK hidden inside a SQL COMMENT is not a
# constraint; substring matching must not be satisfied by it.
def _comment_spoof(c):
    c.executescript("""
DROP TABLE entries;
CREATE TABLE entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE,
  type TEXT NOT NULL,
  member TEXT, counterparty TEXT, amount_paise INTEGER NOT NULL,
  achievement_n INTEGER, generation INTEGER, provider TEXT, payment_id TEXT,
  settled_at TEXT, available_at TEXT, holdback_at TEXT, created_at TEXT NOT NULL,
  meta TEXT NOT NULL DEFAULT '{}'
  /* CHECK (type IN ( 'referral_commission','milestone_bonus','reversal', 'payout_reserve','payout_success','payout_return','admin_adjust')) */
);
CREATE UNIQUE INDEX ux_entries_key ON entries(key);
CREATE UNIQUE INDEX ux_entries_achievement_gen
  ON entries(member, achievement_n, generation) WHERE type = 'milestone_bonus';
CREATE INDEX ix_entries_member ON entries(member);
CREATE INDEX ix_entries_payment ON entries(payment_id);
CREATE TRIGGER entries_no_update BEFORE UPDATE ON entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER entries_no_delete BEFORE DELETE ON entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
""")


try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_comment_spoof)),
                      allow_destructive=True)
    check("R4: CHECK clause inside a SQL comment refused", False, "no error raised")
except ValueError as exc:
    check("R4: CHECK clause inside a SQL comment refused",
          "ledger" in str(exc), str(exc)[:120])


# F4-quoted-ident: a clause-shaped QUOTED IDENTIFIER (an additive column,
# which is allowed) is not a constraint either (Arena #294 round 5 repro).
def _quoted_ident_spoof(c):
    c.executescript("""
DROP TABLE entries;
CREATE TABLE entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE,
  type TEXT NOT NULL,
  member TEXT, counterparty TEXT, amount_paise INTEGER NOT NULL,
  achievement_n INTEGER, generation INTEGER, provider TEXT, payment_id TEXT,
  settled_at TEXT, available_at TEXT, holdback_at TEXT, created_at TEXT NOT NULL,
  meta TEXT NOT NULL DEFAULT '{}',
  "CHECK (type IN ( 'referral_commission','milestone_bonus','reversal', 'payout_reserve','payout_success','payout_return','admin_adjust'))" TEXT
);
CREATE UNIQUE INDEX ux_entries_key ON entries(key);
CREATE UNIQUE INDEX ux_entries_achievement_gen
  ON entries(member, achievement_n, generation) WHERE type = 'milestone_bonus';
CREATE INDEX ix_entries_member ON entries(member);
CREATE INDEX ix_entries_payment ON entries(payment_id);
CREATE TRIGGER entries_no_update BEFORE UPDATE ON entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER entries_no_delete BEFORE DELETE ON entries
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
""")


try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_quoted_ident_spoof)),
                      allow_destructive=True)
    check("R5: CHECK-shaped quoted identifier refused", False, "no error raised")
except ValueError as exc:
    check("R5: CHECK-shaped quoted identifier refused",
          "ledger" in str(exc), str(exc)[:120])


# F4-predicate: a partial UNIQUE index whose WHERE drifted protects the
# wrong rows; columns + partial flag alone must not satisfy verification.
def _stronger_full_index(c):
    c.execute("DROP INDEX ux_entries_achievement_gen")
    c.execute("CREATE UNIQUE INDEX ux_entries_achievement_gen "
              "ON entries(member, achievement_n, generation)")


def _predicate_swap(c):
    c.execute("DROP INDEX ux_entries_achievement_gen")
    c.execute("CREATE UNIQUE INDEX ux_entries_achievement_gen "
              "ON entries(member, achievement_n, generation) "
              "WHERE type = 'never_milestone'")


try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_predicate_swap)),
                      allow_destructive=True)
    check("R4: drifted partial-index predicate refused", False, "no error raised")
except ValueError as exc:
    check("R4: drifted partial-index predicate refused",
          "ledger" in str(exc), str(exc)[:120])


# A full UNIQUE index over the same columns is strictly stronger than the
# reference partial one and must still verify.
try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_stronger_full_index)),
                      allow_destructive=True)
    check("R4: full index satisfying a partial reference accepted", True, "")
except ValueError as exc:
    check("R4: full index satisfying a partial reference accepted",
          False, str(exc)[:120])
BACKUP.import_zip(base3, allow_destructive=True)   # live ledger back to base


# F5: a member missing required columns outside `entries` is refused.
def _drop_column(c):
    c.execute("DROP INDEX ix_entitlements_referrer")
    c.execute("ALTER TABLE entitlements DROP COLUMN referrer")


try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_drop_column)),
                      allow_destructive=True)
    check("F5: minimum-shape member (missing entitlements.referrer) refused",
          False, "no error raised")
except ValueError as exc:
    check("F5: minimum-shape member (missing entitlements.referrer) refused",
          "ledger" in str(exc), str(exc)[:120])


# F3: count-equal but value-wiped member is destructive (filler rows must
# not satisfy the gate).
def _filler(c):
    c.execute("INSERT INTO entries(key,type,member,amount_paise,created_at) "
              "VALUES('filler1','admin_adjust','TSAP-X',1,'2026-11-01T00:00:00+00:00')")


try:
    BACKUP.import_zip(_archive_with_member(_member_bytes(_filler)),
                      allow_destructive=False)
    check("F3: padded-but-wiped member needs destructive confirmation",
          False, "no error raised")
except BACKUP.DestructiveRestoreRequired as exc:
    check("F3: padded-but-wiped member needs destructive confirmation",
          "referral_ledger_entitlements" in str(exc)
          and "referral_ledger_amount_paise" in str(exc), str(exc)[:160])
res_f3 = BACKUP.import_zip(_archive_with_member(_member_bytes(_filler)),
                           allow_destructive=True)
check("F3: confirmed padded restore proceeds", res_f3.get("money_db_entries") == 1,
      res_f3.get("money_db_entries"))
BACKUP.import_zip(base3, allow_destructive=True)   # live ledger back to base


# F2: a LOCKED live ledger is transient (MoneyDbBusy), never "damaged".
def _hold_exclusive_lock():
    c = sqlite3.connect(LEDGER)
    c.execute("PRAGMA journal_mode=DELETE")   # WAL-unavailable configuration
    c.close()
    h = sqlite3.connect(LEDGER, timeout=1, isolation_level=None)
    h.execute("BEGIN EXCLUSIVE")
    h.execute("INSERT INTO entries(key,type,member,amount_paise,created_at) "
              "VALUES('heldlock','admin_adjust','TSAP-X',1,'2026-12-03T00:00:00+00:00')")
    return h


def _release_lock(h):
    h.rollback()
    h.close()
    c = sqlite3.connect(LEDGER)
    c.execute("PRAGMA journal_mode=WAL")
    c.close()


def _damaged_sidecars():
    return [p for p in os.listdir(os.path.dirname(LEDGER))
            if os.path.basename(p).startswith(os.path.basename(LEDGER) + ".damaged-")]


held = _hold_exclusive_lock()
try:
    BACKUP.import_zip(base3, allow_destructive=True, busy_timeout_ms=200)
    check("F2: locked live ledger refuses restore as busy", False, "no error raised")
except BACKUP.MoneyDbBusy:
    check("F2: locked live ledger refuses restore as busy", True, "")
except Exception as exc:  # noqa: BLE001
    check("F2: locked live ledger refuses restore as busy", False,
          "%s: %s" % (type(exc).__name__, str(exc)[:100]))
finally:
    _release_lock(held)
check("F2: locked live ledger was NOT renamed aside", not _damaged_sidecars(),
      _damaged_sidecars())
conn = RL.connect()
check("F2: locked live ledger contents intact",
      conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0] == live_entries, "")
conn.close()

# F2b/F6: the install probe itself never reclassifies a locked file.
held = _hold_exclusive_lock()
try:
    _src = zipfile.ZipFile(io.BytesIO(base3))
    _member = _src.read(MONEY_NAME)
    BACKUP._install_money_db(_member, LEDGER, busy_timeout_ms=200)
    check("F2: _install_money_db never bricks a locked healthy ledger",
          False, "no error raised")
except BACKUP.MoneyDbBusy:
    check("F2: _install_money_db never bricks a locked healthy ledger", True, "")
except Exception as exc:  # noqa: BLE001
    check("F2: _install_money_db never bricks a locked healthy ledger", False,
          "%s: %s" % (type(exc).__name__, str(exc)[:100]))
finally:
    _release_lock(held)
check("F2: install-under-lock left no damaged sidecar", not _damaged_sidecars(),
      _damaged_sidecars())
conn = RL.connect()
check("F2: install-under-lock left live contents intact",
      conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0] == live_entries, "")
conn.close()

# F6: export under a held lock omits the member (meta-flagged) instead of
# hanging forever on sqlite backup().
held = _hold_exclusive_lock()
_old_deadline = BACKUP._BACKUP_DEADLINE_S
BACKUP._BACKUP_DEADLINE_S = 0.5
try:
    busy_blob, _ = BACKUP.export_zip()
finally:
    BACKUP._BACKUP_DEADLINE_S = _old_deadline
    _release_lock(held)
bz = zipfile.ZipFile(io.BytesIO(busy_blob))
bmeta = json.loads(bz.read("meta.json").decode("utf-8"))
check("F6: export under a held lock still completes",
      MONEY_NAME not in bz.namelist(), bz.namelist()[:8])
check("F6: busy omission is explicit in meta",
      bmeta.get("money_db", {}).get("archived") is False, bmeta.get("money_db"))


# F7a: a meta name that shadows a state-file name is refused.
def _meta_shadow(m):
    m["money_db"] = {"name": "referral_state.json.campaigns.json", "archived": True}


try:
    BACKUP.import_zip(_archive_with_member(None, _meta_shadow, base=base3),
                      allow_destructive=True)
    check("F7: meta name shadowing a state file refused", False, "no error raised")
except ValueError as exc:
    check("F7: meta name shadowing a state file refused",
          "money_db" in str(exc), str(exc)[:120])


# F7b: meta claims archived but the member is absent.
try:
    BACKUP.import_zip(_archive_with_member(None, base=base3),
                      allow_destructive=True)
    check("F7: archived-in-meta but missing member refused", False, "no error raised")
except ValueError as exc:
    check("F7: archived-in-meta but missing member refused",
          "disagree" in str(exc), str(exc)[:120])


# F7c: backslash path tricks fail the bare-name guard.
def _meta_backslash(m):
    m["money_db"] = {"name": "..\\..\\evil.sqlite3", "archived": True}


try:
    BACKUP.import_zip(_archive_with_member(None, _meta_backslash, base=base3),
                      allow_destructive=True)
    check("F7: backslash meta name refused", False, "no error raised")
except ValueError as exc:
    check("F7: backslash meta name refused", "money_db" in str(exc), str(exc)[:120])


# F8: a ledger configured as *.json in the state dir must produce ONE
# member, and the backup must accept its own output.
_old_ledger_file = RL.LEDGER_FILE
try:
    RL.LEDGER_FILE = os.path.join(os.path.dirname(_old_ledger_file), "ledger.json")
    for _suf in ("", "-wal", "-shm"):
        if os.path.exists(RL.LEDGER_FILE + _suf):
            os.unlink(RL.LEDGER_FILE + _suf)
    jconn = RL.connect()
    RM.mint_with_milestones(
        jconn, provider="razorpay", payment_id="pay_backup_json1",
        referrer="TSAP-REF", referred="TSAP-M-J1",
        settled_at="2026-12-03T00:00:00+00:00")
    jconn.close()
    json_blob, _ = BACKUP.export_zip()
    jnames = zipfile.ZipFile(io.BytesIO(json_blob)).namelist()
    check("F8: json-named ledger archived exactly once",
          jnames.count("ledger.json") == 1, jnames)
    res_j = BACKUP.import_zip(json_blob, allow_destructive=True)
    check("F8: backup accepts its own json-named-ledger output",
          res_j.get("money_db_entries") == 1, res_j.get("money_db_entries"))
finally:
    RL.LEDGER_FILE = _old_ledger_file
    for _suf in ("", "-wal", "-shm"):
        _p = os.path.join(os.path.dirname(_old_ledger_file), "ledger.json" + _suf)
        if os.path.exists(_p):
            os.unlink(_p)

print(f"\n=== RESULT: {len(PASSED)} pass / {len(FAILED)} fail ===")
if FAILED:
    print(f"FAILED: {FAILED}")
    sys.exit(1)
print("🏆 REFERRAL MONEY-DB BACKUP — ANNI TESTS PASS")

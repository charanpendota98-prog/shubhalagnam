"""A phone number must not be stored as an unkeyed digest.

`sha256(phone)` with no salt and no key is reversible: the space of Indian mobile
numbers is about 4 billion values, so the column is a phone list with extra steps.
This program proves the three things the fix claims:

  PART 1  otp_challenges stores no phone digest at all, and prunes expired rows
  PART 2  registration_idempotency stores a KEYED digest, not sha256(phone)
  PART 3  a row written before the switch still matches (dual-write window)
  PART 4  migrations/004 drops the column from an existing database, dry run first

Run:  python3 test_phone_hash_privacy.py     (from backend/)
"""
import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

os.environ.setdefault("APP_ENV", "test")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

STORE_ROOT = isolate_test_stores("phone-hash-privacy")

import identity_repo as IDENTITY_REPO  # noqa: E402
import enterprise_sql as ESQL  # noqa: E402

PASS, FAIL, FAILED = 0, 0, []
PHONE = "9963000201"


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  FAIL  {name} :: {str(extra)[:300]}")


def section(title):
    print(f"\n=== {title} ===")


def columns(conn, table):
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


def indexes(conn, table):
    return [row[1] for row in conn.execute(f"PRAGMA index_list({table})")]


# ---------------------------------------------------------------------------
section("PART 1 — otp_challenges stores no phone digest, and prunes expired rows")
# ---------------------------------------------------------------------------
IDENTITY_REPO.ensure_schema()
db = IDENTITY_REPO.resolve_identity_db_path()
conn = sqlite3.connect(db)
try:
    cols = columns(conn, "otp_challenges")
    check("the ledger has no phone_hash column", "phone_hash" not in cols, cols)
    check("no phone_hash index remains", "idx_otp_challenges_phone_hash" not in indexes(conn, "otp_challenges"),
          indexes(conn, "otp_challenges"))
    check("the expiry index the prune needs exists", "idx_otp_challenges_expires" in indexes(conn, "otp_challenges"),
          indexes(conn, "otp_challenges"))

    now = datetime.now(timezone.utc).replace(microsecond=0)
    stale = (now - timedelta(hours=2)).isoformat()
    fresh_expiry = (now + timedelta(minutes=10)).isoformat()
    conn.execute(
        "INSERT INTO otp_challenges (challenge_id, purpose, attempts, created_at, expires_at, consumed_at) "
        "VALUES (?, 'login', 0, ?, ?, NULL)",
        ("OTP-STALE", (now - timedelta(hours=3)).isoformat(), stale),
    )
    conn.commit()
finally:
    conn.close()

cid = IDENTITY_REPO.record_otp_challenge(PHONE, "login")
conn = sqlite3.connect(db)
try:
    ids = [row[0] for row in conn.execute("SELECT challenge_id FROM otp_challenges")]
    check("a challenge is still recorded", bool(cid) and cid in ids, (cid, ids))
    check("a row that expired more than 15 minutes ago is pruned", "OTP-STALE" not in ids, ids)
    row = conn.execute("SELECT * FROM otp_challenges WHERE challenge_id = ?", (cid,)).fetchone()
    stored = dict(zip([d[0] for d in conn.execute("SELECT * FROM otp_challenges LIMIT 0").description], row))
    check("the stored row carries no digest of the number",
          not any(isinstance(v, str) and v == hashlib.sha256(IDENTITY_REPO.normalize_phone(PHONE).encode()).hexdigest()
                  for v in stored.values()),
          {k: str(v)[:16] for k, v in stored.items()})
finally:
    conn.close()

# ---------------------------------------------------------------------------
section("PART 2 — registration_idempotency stores a keyed digest")
# ---------------------------------------------------------------------------
ESQL.record_idempotent_registration("idem-key-0123456789abcdef", PHONE, "MV000901", {"tsap_id": "MV000901"})
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row
try:
    row = conn.execute("SELECT * FROM registration_idempotency WHERE idem_key = ?",
                       ("idem-key-0123456789abcdef",)).fetchone()
    stored_hmac = str(row["phone_hmac"] or "")
    legacy = hashlib.sha256(IDENTITY_REPO.normalize_phone(PHONE).encode("utf-8")).hexdigest()
    print(f"  stored phone_hmac: {stored_hmac[:16]}…  legacy sha256: {legacy[:16]}…")
    check("the row carries a phone_hmac", bool(stored_hmac), row.keys())
    check("it is NOT the enumerable sha256(phone)", stored_hmac != legacy)
    check("it matches the keyed digest the code computes",
          stored_hmac == IDENTITY_REPO.phone_hmac(PHONE))
    check("a different number produces a different digest",
          IDENTITY_REPO.phone_hmac("9963000202") != stored_hmac)
finally:
    conn.close()

check("a lookup with the same key and number still finds the record",
      (ESQL.get_idempotent_registration("idem-key-0123456789abcdef", PHONE) or {}).get("tsap_id") == "MV000901",
      ESQL.get_idempotent_registration("idem-key-0123456789abcdef", PHONE))
check("a lookup with the same key and a different number is a conflict",
      ESQL.get_idempotent_registration("idem-key-0123456789abcdef", "9963000202") == {"conflict": True},
      ESQL.get_idempotent_registration("idem-key-0123456789abcdef", "9963000202"))

# ---------------------------------------------------------------------------
section("PART 3 — a row written before the switch still matches")
# ---------------------------------------------------------------------------
conn = sqlite3.connect(db)
try:
    conn.execute(
        "INSERT INTO registration_idempotency (idem_key, phone_hash, phone_hmac, tsap_id, response_json, created_at, expires_at) "
        "VALUES (?, ?, NULL, ?, ?, ?, ?)",
        ("idem-legacy-0123456789abc", hashlib.sha256(IDENTITY_REPO.normalize_phone(PHONE).encode()).hexdigest(),
         "MV000902", '{"tsap_id": "MV000902"}',
         datetime.now(timezone.utc).isoformat(),
         (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()),
    )
    conn.commit()
finally:
    conn.close()
check("a legacy row with no phone_hmac still recovers its registration",
      (ESQL.get_idempotent_registration("idem-legacy-0123456789abc", PHONE) or {}).get("tsap_id") == "MV000902",
      ESQL.get_idempotent_registration("idem-legacy-0123456789abc", PHONE))
check("and still refuses a different number",
      ESQL.get_idempotent_registration("idem-legacy-0123456789abc", "9963000202") == {"conflict": True})

# The row that decides whether the dual-write window is safe: a row carrying BOTH a
# stale phone_hash and a correct phone_hmac must be judged on the hmac. Two rows, one
# for each direction, so neither comparison can pass by accident.
_legacy_digest = hashlib.sha256(IDENTITY_REPO.normalize_phone(PHONE).encode()).hexdigest()
conn = sqlite3.connect(db)
try:
    conn.execute(
        "INSERT INTO registration_idempotency (idem_key, phone_hash, phone_hmac, tsap_id, response_json, created_at, expires_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("idem-both-stale-hash", hashlib.sha256(b"a different number entirely").hexdigest(),
         IDENTITY_REPO.phone_hmac(PHONE), "MV000903", '{"tsap_id": "MV000903"}',
         datetime.now(timezone.utc).isoformat(),
         (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()),
    )
    conn.execute(
        "INSERT INTO registration_idempotency (idem_key, phone_hash, phone_hmac, tsap_id, response_json, created_at, expires_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("idem-both-wrong-hmac", _legacy_digest, IDENTITY_REPO.phone_hmac("9963000299"),
         "MV000904", '{"tsap_id": "MV000904"}',
         datetime.now(timezone.utc).isoformat(),
         (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()),
    )
    conn.commit()
finally:
    conn.close()
check("with a stale hash and a correct hmac, the hmac decides and the row matches",
      (ESQL.get_idempotent_registration("idem-both-stale-hash", PHONE) or {}).get("tsap_id") == "MV000903",
      ESQL.get_idempotent_registration("idem-both-stale-hash", PHONE))
check("with a correct hash and a wrong hmac, the hmac decides and the row conflicts",
      ESQL.get_idempotent_registration("idem-both-wrong-hmac", PHONE) == {"conflict": True},
      ESQL.get_idempotent_registration("idem-both-wrong-hmac", PHONE))

# ---------------------------------------------------------------------------
section("PART 4 — migrations/004 migrates an existing database")
# ---------------------------------------------------------------------------
LEGACY_DDL = """
CREATE TABLE otp_challenges (
    challenge_id TEXT PRIMARY KEY,
    phone_hash   TEXT NOT NULL,
    purpose      TEXT NOT NULL DEFAULT 'login',
    attempts     INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL,
    expires_at   TEXT NOT NULL,
    consumed_at  TEXT
);
CREATE INDEX idx_otp_challenges_phone_hash ON otp_challenges (phone_hash, created_at);
CREATE TABLE registration_idempotency (
    idem_key      TEXT PRIMARY KEY,
    phone_hash    TEXT NOT NULL,
    tsap_id       TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    expires_at    TEXT NOT NULL
);
"""
tmp = tempfile.mkdtemp(prefix="mv-migration-")
legacy_db = os.path.join(tmp, "identity_phase2.sqlite3")
conn = sqlite3.connect(legacy_db)
conn.executescript(LEGACY_DDL)
conn.execute("INSERT INTO otp_challenges VALUES ('OTP-OLD', ?, 'login', 0, '2026-12-01T00:00:00+00:00', '2026-12-01T00:10:00+00:00', NULL)",
             (hashlib.sha256(b"9963000201").hexdigest(),))
conn.commit()
conn.close()

migration = os.path.join(os.path.dirname(os.path.abspath(__file__)), "migrations", "004_phone_hash_privacy.py")
env = dict(os.environ, MANA_VIVAHA_IDENTITY_DB=legacy_db)
dry = subprocess.run([sys.executable, migration, "up"], capture_output=True, text=True, env=env)
conn = sqlite3.connect(legacy_db)
still_there = "phone_hash" in columns(conn, "otp_challenges")
conn.close()
check("the dry run exits cleanly", dry.returncode == 0, dry.stderr[-200:])
check("the dry run changes nothing", still_there, dry.stdout[-200:])

run = subprocess.run([sys.executable, migration, "up", "--apply"], capture_output=True, text=True, env=env)
conn = sqlite3.connect(legacy_db)
try:
    otp_cols = columns(conn, "otp_challenges")
    idem_cols = columns(conn, "registration_idempotency")
    otp_idx = indexes(conn, "otp_challenges")
finally:
    conn.close()
print(dry.stdout.strip()[-600:])
check("the migration applies", run.returncode == 0, run.stderr[-300:])
check("otp_challenges.phone_hash is gone", "phone_hash" not in otp_cols, otp_cols)
check("its index is gone", "idx_otp_challenges_phone_hash" not in otp_idx, otp_idx)
check("the expiry index is added", "idx_otp_challenges_expires" in otp_idx, otp_idx)
check("registration_idempotency gains phone_hmac", "phone_hmac" in idem_cols, idem_cols)
check("the legacy column stays for the dual-write window", "phone_hash" in idem_cols, idem_cols)

revert = subprocess.run([sys.executable, migration, "down", "--apply"], capture_output=True, text=True, env=env)
conn = sqlite3.connect(legacy_db)
try:
    back = columns(conn, "otp_challenges")
finally:
    conn.close()
check("down restores the schema", revert.returncode == 0 and "phone_hash" in back, (revert.returncode, back))

# ---------------------------------------------------------------------------
print(f"\n{PASS} passed, {FAIL} failed")
if FAILED:
    print("FAILED: " + ", ".join(FAILED))
sys.exit(1 if FAIL else 0)

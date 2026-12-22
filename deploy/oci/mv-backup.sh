#!/usr/bin/env bash
# Manavivaha production backup: consistent, verified, pruned. Read-only against live data.
# Install: /home/ubuntu/bin/mv-backup.sh  (root cron or ubuntu cron, see README)
set -Eeuo pipefail
umask 077

SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"

# The MAC key is a DIFFERENT secret from the encryption key, in a different file with different
# permissions. Same directory as the archives would only detect accidental corruption: whoever can
# rewrite the ciphertext can rewrite the MAC beside it. Deriving it from the encryption key is worse,
# because then anyone who can decrypt can forge. This separation buys "a limited-write attacker
# cannot forge a MAC"; it does NOT make the box trustworthy, because root can read both keys.
MAC_KEY_FILE="${MAC_KEY_FILE:-/etc/manavivaha/backup-mac.key}"

# Keyed HMAC-SHA256 over the ciphertext, computed by reading the file from disk, so it commits to
# exactly the bytes that exist. The key is read inside python and never appears on a command line.
mac_of() {
  python3 - "$1" "$2" <<'PYMAC'
import hashlib, hmac, sys
key = open(sys.argv[1], "rb").read().strip()
h = hmac.new(key, open(sys.argv[2], "rb").read(), hashlib.sha256)
print(h.hexdigest())
PYMAC
}

# An archive that exists, is big enough, is young enough and matches its sidecar is still only a
# file. This answers the question the other checks cannot: does it open.
archive_opens() {
  local a="$1" k="$2"
  [ -f "$a" ] && [ -r "$a" ] && [ -f "$k" ] && [ -r "$k" ] || return 1
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$k" -in "$a" 2>/dev/null | tar -tzf - >/dev/null 2>&1
}

if [ "${1:-}" = "--verify-archive" ]; then
  CHECK_ARCHIVE="${2:?usage: $0 --verify-archive <archive.tar.gz.enc>}"
  CHECK_KEY="${ENC_KEY_FILE:-/etc/manavivaha/backup-enc.key}"
  if archive_opens "$CHECK_ARCHIVE" "$CHECK_KEY"; then
    echo "opens: $CHECK_ARCHIVE"
    exit 0
  fi
  echo "DOES NOT OPEN with $CHECK_KEY: $CHECK_ARCHIVE" >&2
  exit 1
fi
if [ "${1:-}" = "--self-test" ]; then
  set +e
  root=$(mktemp -d /tmp/mv-backup-selftest-XXXXXX)
  printf 'MACKEY-DISTINCT-0123456789' > "$root/outside.mac.key"
  export MAC_KEY_FILE="$root/outside.mac.key"
  trap 'rm -rf "$root"' EXIT
  pass=0; failn=0
  check() { if [ "$2" = 1 ]; then echo "  PASS $1"; pass=$((pass+1)); else echo "  FAIL $1"; failn=$((failn+1)); fi; }
  manifest_of() { local a; a=$(find "$1" -name 'data-*.tar.gz.enc' | head -1); [ -n "$a" ] || return 1; openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$2" -in "$a" 2>/dev/null | tar -xzO MANIFEST.txt 2>/dev/null; }

  # fixture: a normal small data dir
  mkdir -p "$root/a/data/state" "$root/a/data/media"
  printf '{"users":[],"interests":[],"payments":[],"otps":{},"verified_phones":[],"views":[],"saves":[],"digest":[]}' > "$root/a/data/state/data_db.json"
  echo x > "$root/a/data/media/p.jpg"
  mkdir -p "$root/live"
  printf 'export EXAMPLE=1\n' > "$root/live/run-api.env"
  export LIVE_ENV_FILE="$root/live/run-api.env"
  printf 'KEY' > "$root/a/key-inside"
  cp "$root/a/key-inside" "$root/a/data/state/key-inside"

  echo "case A: key path inside the data dir"
  out=$(DATA="$root/a/data" DEST="$root/a/backups" WORKROOT="$root/a" ENC_KEY_FILE="$root/a/data/state/key-inside" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "lives inside" && r=1 || r=0
  check "refuses when the key lives in the data dir" $r
  readable=$(find "$root/a/backups" -type f \( -name '*.tar.gz' -o -name '*.enc' \) 2>/dev/null | wc -l)
  [ "$readable" -eq 0 ] && r=1 || r=0
  check "refusal leaves no readable copy anywhere (no plaintext, no ciphertext)" $r

  # fixture: 2000 state files, one named like the key and sorting first
  mkdir -p "$root/b/data/state" "$root/b/data/media"
  cp "$root/a/data/state/data_db.json" "$root/b/data/state/data_db.json"
  for i in $(seq -w 1 2000); do echo "$i" > "$root/b/data/state/f$i.json"; done
  printf 'KEY' > "$root/b/0-backup.key"
  cp "$root/b/0-backup.key" "$root/b/data/state/0-backup.key"

  echo "case B: 2000 files, key-named file sorts first inside the archive"
  out=$(DATA="$root/b/data" DEST="$root/b/backups" WORKROOT="$root/b" ENC_KEY_FILE="$root/b/0-backup.key" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "archive contains a file named" && r=1 || r=0
  check "refuses when the key-named file is inside the archive" $r
  readable=$(find "$root/b/backups" -type f \( -name '*.tar.gz' -o -name '*.enc' \) 2>/dev/null | wc -l)
  [ "$readable" -eq 0 ] && r=1 || r=0
  check "refusal leaves no readable copy anywhere (no plaintext, no ciphertext)" $r

  # fixture: clean run
  mkdir -p "$root/c/data/state" "$root/c/data/media"
  cp "$root/a/data/state/data_db.json" "$root/c/data/state/data_db.json"
  echo y > "$root/c/data/media/q.jpg"
  printf 'KEY' > "$root/c/outside.key"

  echo "case C: clean run with the key outside"
  out=$(DATA="$root/c/data" DEST="$root/c/backups" WORKROOT="$root/c" ENC_KEY_FILE="$root/c/outside.key" "$SELF" 2>&1); rc=$?
  enc=$(find "$root/c/backups" -name '*.enc' | head -1)
  [ $rc -eq 0 ] && [ -n "$enc" ] && r=1 || r=0
  check "produces an encrypted archive" $r
  if find "$root/c/backups" -name '*.tar.gz' | grep -q .; then r=0; else r=1; fi
  check "removes the plaintext after encrypting" $r
  head -c 8 "$enc" | grep -q "Salted__" && r=1 || r=0
  check "archive really is openssl-encrypted" $r
  ( cd "$(dirname "$enc")" && sha256sum -c "$(basename "$enc").sha256" > /dev/null 2>&1 ) && r=1 || r=0
  check "the checksum sidecar names the file and verifies" $r
  if openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/c/outside.key" -in "$enc" 2>/dev/null | tar -tz 2>/dev/null | grep -qx "data/state/outside.key"; then r=0; else r=1; fi
  check "the key is not inside the archive" $r

  echo "case D: encryption itself fails"
  mkdir -p "$root/d/data/state" "$root/d/data/media"
  cp "$root/a/data/state/data_db.json" "$root/d/data/state/data_db.json"
  echo z > "$root/d/data/media/r.jpg"
  printf 'KEY' > "$root/d/outside.key"
  out=$(DATA="$root/d/data" DEST="$root/d/backups" WORKROOT="$root/d" ENC_KEY_FILE="$root/d/outside.key" MV_TEST_FORCE_ENCRYPT_FAIL=1 "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && r=1 || r=0
  check "a failed encryption aborts the run" $r
  readable=$(find "$root/d/backups" -type f \( -name '*.tar.gz' -o -name '*.enc' \) 2>/dev/null | wc -l)
  [ "$readable" -eq 0 ] && r=1 || r=0
  check "a failed encryption leaves neither plaintext nor partial ciphertext" $r

  echo "case E: a leftover plaintext archive from an older run"
  mkdir -p "$root/e/data/state" "$root/e/data/media" "$root/e/backups/manavivaha-old"
  cp "$root/a/data/state/data_db.json" "$root/e/data/state/data_db.json"
  echo w > "$root/e/data/media/s.jpg"
  printf 'OLDPLAIN' > "$root/e/backups/manavivaha-old/data-20200101T000000Z.tar.gz"
  printf 'OLDHASH' > "$root/e/backups/manavivaha-old/data-20200101T000000Z.tar.gz.sha256"
  printf 'KEY' > "$root/e/outside.key"
  out=$(DATA="$root/e/data" DEST="$root/e/backups" WORKROOT="$root/e" ENC_KEY_FILE="$root/e/outside.key" KEEP_DAILY=4 KEEP_WEEKLY=0 "$SELF" 2>&1); rc=$?
  [ $rc -eq 0 ] && r=1 || r=0
  check "a run with a stale plaintext archive still succeeds" $r
  if find "$root/e/backups" -name 'data-*.tar.gz' | grep -q .; then r=0; else r=1; fi
  check "the leftover plaintext archive is removed" $r
  if find "$root/e/backups" -name '*.enc' | grep -q .; then r=1; else r=0; fi
  check "the encrypted archive survives the sweep" $r

  echo "case F: no key at all must refuse before writing anything"
  mkdir -p "$root/f/data/state" "$root/f/backups/manavivaha-old"
  cp "$root/a/data/state/data_db.json" "$root/f/data/state/data_db.json"
  printf 'OLDPLAIN' > "$root/f/backups/manavivaha-old/data-20200101T000000Z.tar.gz"
  out=$(env -u ENC_KEY_FILE DATA="$root/f/data" DEST="$root/f/backups" WORKROOT="$root/f" KEEP_DAILY=4 KEEP_WEEKLY=0 "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "ENC_KEY_FILE is not set" && r=1 || r=0
  check "a run with no key refuses" $r
  n=$(find "$root/f/backups" -type f \( -name 'data-*.tar.gz' -o -name '*.enc' \) 2>/dev/null | wc -l)
  [ "$n" -eq 1 ] && r=1 || r=0
  check "writes no archive of any kind (the one old plaintext is left alone)" $r
  w=$(find "$root/f" -maxdepth 1 -name '.mv-backup-*' 2>/dev/null | wc -l)
  [ "$w" -eq 0 ] && r=1 || r=0
  check "creates no work directory before refusing" $r

  echo "case M: the unit's shape, minus the key"
  mkdir -p "$root/m/data/state"
  cp "$root/a/data/state/data_db.json" "$root/m/data/state/data_db.json"
  out=$(INVOCATION_ID=deadbeef env -u ENC_KEY_FILE DATA="$root/m/data" DEST="$root/m/backups" WORKROOT="$root/m" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "ENC_KEY_FILE is not set" && r=1 || r=0
  check "a systemd run without the key refuses instead of writing plaintext" $r
  n=$(find "$root/m/backups" -type f 2>/dev/null | wc -l)
  [ "$n" -eq 0 ] && r=1 || r=0
  check "and leaves no archive behind" $r

  echo "case N: a key path that does not exist"
  mkdir -p "$root/n/data/state"
  cp "$root/a/data/state/data_db.json" "$root/n/data/state/data_db.json"
  out=$(DATA="$root/n/data" DEST="$root/n/backups" WORKROOT="$root/n" ENC_KEY_FILE="$root/n/missing.key" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "not a readable file" && r=1 || r=0
  check "an unreadable key path refuses" $r
  n=$(find "$root/n/backups" -type f 2>/dev/null | wc -l)
  [ "$n" -eq 0 ] && r=1 || r=0
  check "and writes no archive" $r

  echo "case G: hand-run, no systemd environment"
  mkdir -p "$root/g/data/state"
  cp "$root/a/data/state/data_db.json" "$root/g/data/state/data_db.json"
  printf 'KEY' > "$root/g/outside.key"
  out=$(env -u INVOCATION_ID -u JOURNAL_STREAM DATA="$root/g/data" DEST="$root/g/backups" WORKROOT="$root/g" ENC_KEY_FILE="$root/g/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -eq 0 ] && r=1 || r=0
  check "a hand-run completes" $r
  tl=$(manifest_of "$root/g/backups" "$root/g/outside.key" | grep '^trigger=')
  [ "$tl" = "trigger=manual" ] && r=1 || r=0
  check "a hand-run records trigger=manual" $r

  echo "case H: systemd unit, trigger passed explicitly"
  mkdir -p "$root/h/data/state"
  cp "$root/a/data/state/data_db.json" "$root/h/data/state/data_db.json"
  printf 'KEY' > "$root/h/outside.key"
  out=$(INVOCATION_ID=deadbeef MV_BACKUP_TRIGGER=timer DATA="$root/h/data" DEST="$root/h/backups" WORKROOT="$root/h" ENC_KEY_FILE="$root/h/outside.key" "$SELF" 2>&1); rc=$?
  tl=$(manifest_of "$root/h/backups" "$root/h/outside.key" | grep '^trigger=')
  [ $rc -eq 0 ] && [ "$tl" = "trigger=timer" ] && r=1 || r=0
  check "an explicit timer run records trigger=timer" $r
  sl=$(manifest_of "$root/h/backups" "$root/h/outside.key" | grep '^trigger_source=')
  [ "$sl" = "trigger_source=explicit" ] && r=1 || r=0
  check "and marks the source as explicit" $r

  echo "case I: systemd unit that passes nothing, inferred"
  mkdir -p "$root/i/data/state"
  cp "$root/a/data/state/data_db.json" "$root/i/data/state/data_db.json"
  printf 'KEY' > "$root/i/outside.key"
  out=$(INVOCATION_ID=deadbeef DATA="$root/i/data" DEST="$root/i/backups" WORKROOT="$root/i" ENC_KEY_FILE="$root/i/outside.key" "$SELF" 2>&1); rc=$?
  tl=$(manifest_of "$root/i/backups" "$root/i/outside.key" | grep '^trigger=')
  [ $rc -eq 0 ] && [ "$tl" = "trigger=timer" ] && r=1 || r=0
  check "a systemd run with no explicit value is inferred as timer" $r

  echo "case J: an impossible trigger value must stop the run"
  mkdir -p "$root/j/data/state"
  cp "$root/a/data/state/data_db.json" "$root/j/data/state/data_db.json"
  printf 'KEY' > "$root/j/outside.key"
  out=$(MV_BACKUP_TRIGGER=cron DATA="$root/j/data" DEST="$root/j/backups" WORKROOT="$root/j" ENC_KEY_FILE="$root/j/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "must be 'timer' or 'manual'" && r=1 || r=0
  check "an unknown trigger value aborts instead of being recorded" $r
  n=$(find "$root/j/backups" -name 'data-*' 2>/dev/null | wc -l)
  [ "$n" -eq 0 ] && r=1 || r=0
  check "and leaves no archive behind" $r

  echo "case K: claiming a timer without a systemd environment must stop the run"
  mkdir -p "$root/k/data/state"
  cp "$root/a/data/state/data_db.json" "$root/k/data/state/data_db.json"
  printf 'KEY' > "$root/k/outside.key"
  out=$(env -u INVOCATION_ID -u JOURNAL_STREAM MV_BACKUP_TRIGGER=timer DATA="$root/k/data" DEST="$root/k/backups" WORKROOT="$root/k" ENC_KEY_FILE="$root/k/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "refusing to claim a timer" && r=1 || r=0
  check "timer without INVOCATION_ID aborts" $r

  echo "case L: manual inside a systemd unit must stop the run"
  mkdir -p "$root/l/data/state"
  cp "$root/a/data/state/data_db.json" "$root/l/data/state/data_db.json"
  printf 'KEY' > "$root/l/outside.key"
  out=$(INVOCATION_ID=deadbeef MV_BACKUP_TRIGGER=manual DATA="$root/l/data" DEST="$root/l/backups" WORKROOT="$root/l" ENC_KEY_FILE="$root/l/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "inside a systemd unit" && r=1 || r=0
  check "manual inside systemd aborts rather than mislabeling" $r

  echo "case Z: the live runtime config is missing"
  mkdir -p "$root/z/data/state" "$root/z/data/media"
  cp "$root/a/data/state/data_db.json" "$root/z/data/state/data_db.json"
  printf 'KEY' > "$root/z/outside.key"
  out=$(LIVE_ENV_FILE="$root/z/not-there.env" DATA="$root/z/data" DEST="$root/z/backups" WORKROOT="$root/z" ENC_KEY_FILE="$root/z/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "runtime config" && r=1 || r=0
  check "refuses when the live runtime config is missing" $r
  readable=$(find "$root/z/backups" -type f \( -name '*.tar.gz' -o -name '*.enc' \) 2>/dev/null | wc -l)
  [ "$readable" -eq 0 ] && r=1 || r=0
  check "refusal leaves no archive behind" $r

  echo "case MAC: a truncated ciphertext no longer matches its tag"
  mkdir -p "$root/mac/data/state" "$root/mac/data/media"
  cp "$root/a/data/state/data_db.json" "$root/mac/data/state/data_db.json"
  echo z > "$root/mac/data/media/r.jpg"
  printf 'ENCKEY-DISTINCT-abcdef' > "$root/mac/enc.key"
  out=$(DATA="$root/mac/data" DEST="$root/mac/backups" WORKROOT="$root/mac" ENC_KEY_FILE="$root/mac/enc.key" "$SELF" 2>&1); rc=$?
  menc=$(find "$root/mac/backups" -name '*.enc' | head -1)
  [ $rc -eq 0 ] && [ -n "$menc" ] && [ -f "$menc.mac" ] && r=1 || r=0
  check "a clean run writes the .mac sidecar" $r
  good=$(awk '{print $1}' "$menc.mac")
  now=$(mac_of "$MAC_KEY_FILE" "$menc")
  [ "$good" = "$now" ] && r=1 || r=0
  check "the tag matches the archive as written" $r
  half=$(( $(stat -c%s "$menc") / 2 ))
  head -c "$half" "$menc" > "$root/mac/cut.enc"
  cut=$(mac_of "$MAC_KEY_FILE" "$root/mac/cut.enc")
  [ "$cut" != "$good" ] && r=1 || r=0
  check "a half-length ciphertext produces a different tag (fails closed before decrypt)" $r

  echo "case WAL: a live database with -wal and -shm beside it"
  mkdir -p "$root/wal/data/state" "$root/wal/data/media"
  printf '{"users":[],"interests":[],"payments":[],"otps":{},"verified_phones":[],"views":[],"saves":[],"digest":[]}' > "$root/wal/data/state/data_db.json"
  echo w > "$root/wal/data/media/t.jpg"
  # The WAL only exists while a connection is open, so hold one open in the background for the
  # duration of the run: that is the real production condition, not a hand-made file.
  python3 - "$root/wal/data/state/identity_phase2.sqlite3" <<'PYWAL' &
import sqlite3, sys, time
con = sqlite3.connect(sys.argv[1]); con.execute("PRAGMA journal_mode=WAL")
con.execute("create table t(id integer primary key, v text)")
con.execute("insert into t(v) values('committed-and-only-in-wal')"); con.commit()
time.sleep(25)
PYWAL
  holder=$!
  for _i in 1 2 3 4 5 6 7 8 9 10; do [ -f "$root/wal/data/state/identity_phase2.sqlite3-wal" ] && break; sleep 0.3; done
  [ -f "$root/wal/data/state/identity_phase2.sqlite3-wal" ] && r=1 || r=0
  check "the fixture really has a -wal beside the database" $r
  printf 'ENCKEY-DISTINCT-abcdef' > "$root/wal/enc.key"
  out=$(DATA="$root/wal/data" DEST="$root/wal/backups" WORKROOT="$root/wal" ENC_KEY_FILE="$root/wal/enc.key" "$SELF" 2>&1); rc=$?
  wenc=$(find "$root/wal/backups" -name '*.enc' | head -1)
  [ $rc -eq 0 ] && [ -n "$wenc" ] && r=1 || r=0
  check "the run succeeds" $r
  side=$(openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/wal/enc.key" -in "$wenc" 2>/dev/null | tar -tzf - 2>/dev/null | grep -cE 'identity_phase2\.sqlite3-(wal|shm)')
  [ "$side" = "0" ] && r=1 || r=0
  check "no -wal or -shm reaches the archive" $r
  dbs=$(openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/wal/enc.key" -in "$wenc" 2>/dev/null | tar -tzf - 2>/dev/null | grep -cE 'identity_phase2\.sqlite3$')
  [ "$dbs" = "1" ] && r=1 || r=0
  check "exactly one database file, the snapshot" $r
  # and the snapshot still carries the row that was only in the WAL
  got=$(openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/wal/enc.key" -in "$wenc" 2>/dev/null | tar -xzOf - data/state/identity_phase2.sqlite3 2>/dev/null > "$root/wal/extracted.sqlite3"; python3 -c "
import sqlite3,sys
con=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True)
print(con.execute('select count(*) from t').fetchone()[0])" "$root/wal/extracted.sqlite3" 2>/dev/null)
  [ "$got" = "1" ] && r=1 || r=0
  check "the snapshot contains the commit that was only in the WAL" $r
  kill "$holder" 2>/dev/null; wait "$holder" 2>/dev/null

  echo "case MONO: a run whose member count fell below the recent maximum"
  mkdir -p "$root/mono/data/state" "$root/mono/data/media"
  printf '{"users":[{"id":1},{"id":2},{"id":3}],"interests":[],"payments":[],"otps":{},"verified_phones":[],"views":[],"saves":[],"digest":[]}' > "$root/mono/data/state/data_db.json"
  echo m > "$root/mono/data/media/s.jpg"
  printf 'ENCKEY-DISTINCT-abcdef' > "$root/mono/enc.key"
  out=$(DATA="$root/mono/data" DEST="$root/mono/backups" WORKROOT="$root/mono" ENC_KEY_FILE="$root/mono/enc.key" "$SELF" 2>&1); rc=$?
  check "first run with 3 members passes and records history" $([ $rc -eq 0 ] && [ -s "$root/mono/backups/manifest-history.txt" ] && echo 1 || echo 0)
  sleep 1   # a second run inside the same second would reuse the stamp directory
  printf '{"users":[{"id":1}],"interests":[],"payments":[],"otps":{},"verified_phones":[],"views":[],"saves":[],"digest":[]}' > "$root/mono/data/state/data_db.json"
  out=$(DATA="$root/mono/data" DEST="$root/mono/backups" WORKROOT="$root/mono" ENC_KEY_FILE="$root/mono/enc.key" "$SELF" 2>&1); rc=$?
  check "second run with 1 member FAILS on the monotonic check" $([ $rc -ne 0 ] && echo "$out" | grep -q "MONOTONIC BREACH" && echo 1 || echo 0)
  check "and writes MONOTONIC-BREACH.txt beside the archive" $(find "$root/mono/backups" -name MONOTONIC-BREACH.txt | grep -q . && echo 1 || echo 0)
  check "the archive it wrote is still there" $(find "$root/mono/backups" -name 'data-*.tar.gz.enc' | wc -l | grep -qx 2 && echo 1 || echo 0)

  set -e
  echo "self-test: $pass passed, $failn failed"
  [ "$failn" -eq 0 ]
  exit $?
fi

DATA="${DATA:-/home/ubuntu/manavivaha-data}"
DEST="${DEST:-/home/ubuntu/backups}"
KEEP_DAILY="${KEEP_DAILY:-7}"
KEEP_WEEKLY="${KEEP_WEEKLY:-4}"
MIN_FREE_MB="${MIN_FREE_MB:-5000}"
WORKROOT="${WORKROOT:-/home/ubuntu}"
ENC_KEY_FILE="${ENC_KEY_FILE:-}"          # required: openssl -pass file:
LIVE_ROOT="${LIVE_ROOT:-/home/ubuntu}"  # where releases and ecosystem files live
LIVE_ENV_FILE="${LIVE_ENV_FILE:-}"        # optional override: the runtime config file to ship
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

fail() { echo "FAIL: $*" >&2; exit 1; }

# FAIL CLOSED ON THE KEY. The key used to be optional, and a run without it wrote a
# plaintext tar.gz of member data into the backup root: that happened on this box at
# 2026-12-19T03:41:59Z, when the script was run by hand without the unit's environment.
# No key, an empty value, or an unreadable key path now stops the run BEFORE anything is
# written - no work directory, no archive, no log, nothing to sweep up afterwards.
if [ -z "$ENC_KEY_FILE" ]; then
  fail "refusing to back up: ENC_KEY_FILE is not set, and this script does not write unencrypted member data to disk. The unit passes ENC_KEY_FILE=/etc/manavivaha/backup-enc.key; a hand-run must pass it too."
fi
if [ ! -f "$ENC_KEY_FILE" ] || [ ! -r "$ENC_KEY_FILE" ]; then
  fail "refusing to back up: ENC_KEY_FILE=$ENC_KEY_FILE is not a readable file"
fi
[ -s "$ENC_KEY_FILE" ] || fail "refusing to back up: ENC_KEY_FILE=$ENC_KEY_FILE is empty"

# FAIL CLOSED ON THE MAC KEY TOO. Without it there is no authenticity, and an archive whose
# ciphertext was replaced would still pass the unkeyed sidecar check.
if [ ! -f "$MAC_KEY_FILE" ] || [ ! -r "$MAC_KEY_FILE" ]; then
  fail "refusing to back up: MAC_KEY_FILE=$MAC_KEY_FILE is missing or unreadable; this script writes an authenticity tag beside every archive and will not write one it cannot sign"
fi
[ -s "$MAC_KEY_FILE" ] || fail "refusing to back up: MAC_KEY_FILE=$MAC_KEY_FILE is empty"
if cmp -s "$ENC_KEY_FILE" "$MAC_KEY_FILE"; then
  fail "refusing to back up: MAC_KEY_FILE and ENC_KEY_FILE are the same bytes; an integrity key that is also the decryption key can be forged by anyone who can decrypt"
fi

OUT="$DEST/manavivaha-$STAMP"
WORK="$(mktemp -d "$WORKROOT/.mv-backup-$STAMP-XXXX")"
trap 'rm -rf "$WORK"' EXIT

# Provenance: who started this run. Guessed provenance is worse than none, so the
# value is validated and a contradiction stops the run instead of being recorded.
if [ -n "${INVOCATION_ID:-}${JOURNAL_STREAM:-}" ]; then SYSTEMD_RUN=1; else SYSTEMD_RUN=0; fi
case "${MV_BACKUP_TRIGGER:-}" in
  "")     if [ "$SYSTEMD_RUN" = 1 ]; then TRIGGER=timer; TRIGGER_SOURCE=inferred; else TRIGGER=manual; TRIGGER_SOURCE=inferred; fi ;;
  timer)  TRIGGER=timer;  TRIGGER_SOURCE=explicit ;;
  manual) TRIGGER=manual; TRIGGER_SOURCE=explicit ;;
  *)      fail "MV_BACKUP_TRIGGER must be 'timer' or 'manual', got '${MV_BACKUP_TRIGGER}'; refusing to record unverifiable provenance" ;;
esac
if [ "$TRIGGER" = timer ] && [ "$SYSTEMD_RUN" != 1 ]; then
  fail "trigger=timer but no systemd INVOCATION_ID/JOURNAL_STREAM in the environment; refusing to claim a timer started this run"
fi
if [ "$TRIGGER" = manual ] && [ "$SYSTEMD_RUN" = 1 ]; then
  fail "trigger=manual inside a systemd unit; the unit must pass MV_BACKUP_TRIGGER=timer (or leave it unset so it is inferred)"
fi
export MV_BACKUP_TRIGGER_RESOLVED="$TRIGGER"
export MV_BACKUP_TRIGGER_SOURCE="$TRIGGER_SOURCE"

# Retention is a PERIOD, not a count of archives. A count silently changes meaning the
# moment the schedule changes, which is exactly what happened on 2026-12-21: the timer went
# from six-hourly to hourly, and "the four most recent" went from a day to four hours.
# The published period is the last 24 hours plus the last 4 weekly anchors, which is
# KEEP_DAILY=24 KEEP_WEEKLY=4 with an hourly timer. As of 2026-12-21 the erasure, privacy
# and data-rights pages carry no backup-retention sentence at all; the previous version of
# this guard quoted one ("an encrypted backup every six hours, keeps the four most recent,
# about a day") that the site no longer publishes. If a period is ever published, publish
# this one.
# script's defaults. A unit that loses its Environment would silently keep seven and make
# the page false, so say so loudly and record what was actually used. Deliberately a
# warning, not a refusal: no backup at all is worse than a backup with the wrong count.
PUBLISHED_KEEP_DAILY=24
PUBLISHED_KEEP_WEEKLY=4
RETENTION_MATCHES_COPY=yes
if [ "$KEEP_DAILY" != "$PUBLISHED_KEEP_DAILY" ] || [ "$KEEP_WEEKLY" != "$PUBLISHED_KEEP_WEEKLY" ]; then
  RETENTION_MATCHES_COPY=no
  if [ "$DEST" = "/home/ubuntu/backups" ]; then
    echo "WARNING: retention is KEEP_DAILY=$KEEP_DAILY KEEP_WEEKLY=$KEEP_WEEKLY, which is not the published period of KEEP_DAILY=$PUBLISHED_KEEP_DAILY KEEP_WEEKLY=$PUBLISHED_KEEP_WEEKLY (the last 24 hours plus the last 4 weekly anchors). Check the unit's Environment." >&2
  fi
fi
export MV_BACKUP_RETENTION="daily=$KEEP_DAILY weekly=$KEEP_WEEKLY published_matches_copy=$RETENTION_MATCHES_COPY"

# The key must never travel inside the thing it encrypts. Checked before anything
# is written, because a key stored under the data or backup dir is either captured
# into the archive or sitting beside the file it protects. The key is guaranteed
# present and readable by the guard above, so this runs on every run.
if [ -n "$ENC_KEY_FILE" ]; then
  [ -f "$ENC_KEY_FILE" ] || fail "ENC_KEY_FILE set but not readable: $ENC_KEY_FILE"
  key_real=$(readlink -f "$ENC_KEY_FILE")
  for root in "$DATA" "$DEST" "$WORK"; do
    root_real=$(readlink -f "$root" 2>/dev/null || printf '%s' "$root")
    case "$key_real" in
      "$root_real"/*) fail "refusing to encrypt: the key ($key_real) lives inside $root_real, so it would be captured or sit beside the archive it protects" ;;
    esac
  done
fi
LOG="$DEST/backup-$STAMP.log"
mkdir -p "$OUT" "$DEST"
exec > >(tee -a "$LOG") 2>&1

echo "=== manavivaha backup $STAMP (host $(hostname)) ==="
[ -d "$DATA/state" ] || fail "no state dir at $DATA/state"
free_mb=$(df -Pm "$DEST" | awk 'NR==2{print $4}')
echo "free before: ${free_mb} MB in $DEST"
[ "$free_mb" -ge "$MIN_FREE_MB" ] || fail "only ${free_mb} MB free, below ${MIN_FREE_MB} MB guard; prune or expand before backing up"

# ---- stage a copy (sqlite files are snapshotted properly below, not copied raw)
mkdir -p "$WORK/data"
for d in state stores app-state posters runtime-env media; do
  [ -d "$DATA/$d" ] || { echo "skip missing dir: $d"; continue; }
  mkdir -p "$WORK/data/$d"
  if [ "$d" = state ]; then
    # SQLite's sidecars are excluded as well as the database files. The pattern that excluded only
    # '*.sqlite3' and '*.db' still matched 'identity_phase2.sqlite3-wal' and '-shm', so whenever a
    # connection happened to hold them open the archive got a fresh snapshot AND a stale WAL beside
    # it. Found on the 2026-12-22T031948Z archive: db_files=3, sidecars=2, in a set where every other
    # run had one file and none. A WAL that does not belong to the snapshot it travels with is at best
    # noise and at worst a restore that applies somebody else's frames.
    find "$DATA/state" -maxdepth 1 -type f ! -name '*.sqlite3' ! -name '*.sqlite3-*' ! -name '*.db' ! -name '*.db-*' ! -name '.*.tmp' -print0 \
      | xargs -0 -r cp -a -t "$WORK/data/state" --
  else
    cp -a "$DATA/$d/." "$WORK/data/$d/"
  fi
done

# ---- sqlite: consistent snapshot through the backup API (WAL-safe), then integrity check
shopt -s nullglob
for db in "$DATA"/state/*.sqlite3 "$DATA"/state/*.db; do
  [ -f "$db" ] || continue
  python3 - "$db" "$WORK/data/state/$(basename "$db")" <<'PY'
import os, sqlite3, sys
src, dst = sys.argv[1], sys.argv[2]
tmp = dst + ".tmp"
con = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
out = sqlite3.connect(tmp)
with out:
    con.backup(out)
out.execute("PRAGMA journal_mode=DELETE")
ok = out.execute("PRAGMA integrity_check").fetchone()[0]
out.close(); con.close()
if ok != "ok":
    raise SystemExit(f"integrity_check failed for {src}: {ok}")
os.replace(tmp, dst)
print("sqlite ok:", os.path.basename(dst), os.path.getsize(dst), "bytes")
PY
done

# ---- JSON files must parse; a torn read is re-copied once, then recorded as a warning
python3 - "$WORK/data" "$DATA" <<'PY'
import json, os, shutil, sys
staged_root, live_root = sys.argv[1], sys.argv[2]
warn = []
for root, _dirs, files in os.walk(staged_root):
    for name in files:
        if not name.endswith(".json"):
            continue
        p = os.path.join(root, name)
        try:
            with open(p, "rb") as fh:
                json.load(fh)
            continue
        except Exception as exc:
            rel = os.path.relpath(p, staged_root)
            live = os.path.join(live_root, rel)
            try:
                shutil.copy2(live, p)
                with open(p, "rb") as fh:
                    json.load(fh)
                print("re-read ok:", rel)
            except Exception as exc2:
                warn.append(f"{rel}: {exc} / {exc2}")
if warn:
    with open(os.path.join(os.path.dirname(staged_root), "JSON-WARNINGS.txt"), "w") as fh:
        fh.write("\n".join(warn) + "\n")
    print("WARNING unparsable JSON kept as-is:", len(warn))
    for w in warn:
        print("  ", w)
PY

# ---- secrets and runtime config travel with the archive so a rebuild is possible
#
# WHAT SHIPS, AND WHY IT IS NOT "EVERYTHING IN /home/ubuntu": until 2026-12-21 this
# block copied every ecosystem-*.json on the host. On this box that was eleven files
# covering six releases, none of them the one actually running, and run-api.env -
# where the live app's secrets actually live - was never copied at all. The result was
# an archive that looked configured and would have restored an older release's
# environment on top of today's members. So: ship the running release's runtime config,
# ship ecosystem files only for releases that are running, and say out loud what was
# skipped. A backup that cannot rebuild the app is not a backup.
mkdir -p "$WORK/env"
# The daemon that matters is the one running the site, and its PM2_HOME is whatever the live
# process was given - read it from /proc rather than guessing a home directory. Run as root,
# ask that daemon as its owning user: a root-owned pm2 CLI pointed at another user's PM2_HOME
# creates root-owned files inside it, which is its own kind of damage.
live_pm2_home=""
for _p in $(pgrep -f "uvicorn backend.main:app" 2>/dev/null); do
  # The redirect fails for a process this user cannot read, and a failing redirect is not silenced
  # by 2>/dev/null on the command it feeds - with set -e it aborted the whole run. A hand-run as
  # any non-root user therefore died at the first root-owned uvicorn it found. Skip what we cannot
  # read instead of dying on it.
  [ -r "/proc/$_p/environ" ] || continue
  _h=$(tr "\0" "\n" < "/proc/$_p/environ" 2>/dev/null | sed -n "s/^PM2_HOME=//p" | head -1)
  if [ -n "$_h" ]; then live_pm2_home="$_h"; break; fi
done
if command -v pm2 > /dev/null 2>&1; then
  if [ -n "$live_pm2_home" ] && [ "$(id -u)" = 0 ] && id manavivaha > /dev/null 2>&1; then
    runuser -u manavivaha -- env PM2_HOME="$live_pm2_home" pm2 jlist > "$WORK/env/pm2-jlist.json" || fail "pm2 jlist failed; the backup would not record what was running"
    echo "env: pm2 jlist from $live_pm2_home as manavivaha"
  elif [ -n "$live_pm2_home" ]; then
    PM2_HOME="$live_pm2_home" pm2 jlist > "$WORK/env/pm2-jlist.json" || fail "pm2 jlist failed; the backup would not record what was running"
    echo "env: pm2 jlist from $live_pm2_home"
  else
    pm2 jlist > "$WORK/env/pm2-jlist.json" || fail "pm2 jlist failed; the backup would not record what was running"
    echo "WARNING: could not read PM2_HOME from a live backend process; pm2 jlist used this shell's default daemon"
  fi
else
  echo "note: pm2 not installed on this host"
fi
# Which release is actually running? Ground truth first: the working directory of every
# live process under the live root. pm2 is a second opinion and cannot be the only one -
# on this box the apps run under a PM2_HOME that belongs to another user, so `pm2 jlist`
# as root and as ubuntu both answer [] while the app is plainly running. The archives
# prove it: env/pm2-jlist.json has been the two bytes "[]" in every one of them.
live_dirs=""
for d in /proc/[0-9]*/cwd; do
  t=$(readlink "$d" 2>/dev/null) || continue
  t=${t% (deleted)}
  case "$t" in
    "$LIVE_ROOT"/manavivaha-*|"$LIVE_ROOT"/releases/manavivaha-*) live_dirs="$live_dirs $t" ;;
  esac
done
if [ -s "$WORK/env/pm2-jlist.json" ]; then
  live_dirs="$live_dirs $(python3 - "$WORK/env/pm2-jlist.json" <<'PY'
import json, re, sys
try:
    apps = json.load(open(sys.argv[1]))
except Exception:
    sys.exit(0)
dirs = set()
for app in (apps if isinstance(apps, list) else []):
    env = app.get("pm2_env") or {}
    if env.get("status") != "online":
        continue
    cwd = str(env.get("pm_cwd") or app.get("pm_cwd") or "")
    if re.search(r"manavivaha-(?:back|front)-[0-9a-f]{8}", cwd):
        dirs.add(cwd)
print(" ".join(sorted(dirs)))
PY
)"
fi
live_dirs=$(printf '%s\n' $live_dirs | sort -u | tr '\n' ' ')
live_ids=$(printf '%s\n' $live_dirs | grep -oE 'manavivaha-(back|front)-[0-9a-f]{8}$' | sed 's/.*-//' | sort -u || true)
[ -n "$live_ids" ] && echo "env: running releases: $live_ids"
# A record of what was running that does not depend on pm2 being reachable.
ps -eo user=,pid=,ppid=,args= 2>/dev/null | grep -F -- "$LIVE_ROOT" > "$WORK/env/live-processes.txt" || true

# The runtime config: the live backend's run-api.env, copied byte for byte.
shipped_env=no
if [ -n "$LIVE_ENV_FILE" ]; then
  [ -f "$LIVE_ENV_FILE" ] || fail "LIVE_ENV_FILE=$LIVE_ENV_FILE is not a readable file; refusing to ship a backup whose runtime config is missing"
  cp -a "$LIVE_ENV_FILE" "$WORK/env/run-api.env" || fail "could not copy $LIVE_ENV_FILE"
  shipped_env=yes
  echo "env: runtime config from $LIVE_ENV_FILE"
else
  for dir in $live_dirs; do
    case "$dir" in
      *manavivaha-back-*) ;;
      *) continue ;;
    esac
    f="$dir/run-api.env"
    if [ -f "$f" ]; then
      cp -a "$f" "$WORK/env/run-api.env" || fail "could not copy $f"
      shipped_env=yes
      echo "env: runtime config from $f"
      break
    fi
  done
  [ "$shipped_env" = yes ] || echo "WARNING: no running backend release had a run-api.env under $LIVE_ROOT; the archive will carry no runtime secrets"
fi

# Ecosystem files: only for a release that is actually running.
if compgen -G "$LIVE_ROOT/ecosystem-*.json" > /dev/null; then
  for f in "$LIVE_ROOT"/ecosystem-*.json; do
    base=$(basename "$f")
    id=${base%.json}; id=${id##*-}
    if [ -z "$live_ids" ]; then
      echo "skipped ecosystem file: $base (no running release could be determined, so no ecosystem file is trusted)"
    elif printf '%s\n' $live_ids | grep -qx -- "$id"; then
      cp -a "$f" "$WORK/env/" || fail "could not copy $f"
    else
      echo "skipped stale ecosystem file: $base (release $id is not running)"
    fi
  done
else
  echo "note: no ecosystem-*.json on this host"
fi
[ -f /etc/caddy/Caddyfile ] && cp -a /etc/caddy/Caddyfile "$WORK/env/Caddyfile"

# The pm2 daemon that runs the site is NOT necessarily the one in the live root's home.
# On this box the apps run under /home/manavivaha/.pm2 while /home/ubuntu/.pm2 holds 14
# apps from older releases - so the archive was recording a daemon that does not serve
# the site, and env/pm2-jlist.json was the two bytes "[]" for the same reason. Prefer the
# daemon whose dump knows the running app.
pm2_dump_shipped=no
for d in /home/manavivaha/.pm2/dump.pm2 "$LIVE_ROOT/.pm2/dump.pm2"; do
  if [ -f "$d" ]; then
    cp -a "$d" "$WORK/env/dump.pm2" || fail "could not copy $d"
    echo "env: pm2 dump from $d"
    pm2_dump_shipped=yes
    break
  fi
done
[ "$pm2_dump_shipped" = yes ] || echo "note: no pm2 dump found to ship"

# The launcher is how the process is actually started: interpreter path, module, app-dir,
# port. On 2026-12-21 this file pointed at a deleted venv and took every photo on the site
# down; a rebuild that cannot read it would recreate that failure with nothing to compare
# against. It is required whenever a running backend release was found.
shipped_launcher=no
for dir in $live_dirs; do
  case "$dir" in
    *manavivaha-back-*) ;;
    *) continue ;;
  esac
  if [ -f "$dir/run-api.sh" ]; then
    cp -a "$dir/run-api.sh" "$WORK/env/run-api.sh" || fail "could not copy $dir/run-api.sh"
    echo "env: launcher from $dir/run-api.sh"
    shipped_launcher=yes
    break
  fi
done
if [ "$shipped_launcher" = no ] && [ -n "$live_ids" ]; then
  fail "refusing to ship a backup without the launcher: a running backend release was found ($live_ids) but no run-api.sh in it, so a rebuild would not know how the process is started"
fi
[ "$shipped_launcher" = yes ] || echo "note: no launcher shipped (no running backend release found)"
chmod -R go-rwx "$WORK/env"

# ---- manifest: counts, live releases, checksums
python3 - "$WORK" <<'PY'
import hashlib, json, os, subprocess, sys, time
work = sys.argv[1]
lines = [f"created_utc={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}"]
lines.append("trigger=" + os.environ.get("MV_BACKUP_TRIGGER_RESOLVED", "unknown"))
lines.append("trigger_source=" + os.environ.get("MV_BACKUP_TRIGGER_SOURCE", "unknown"))
lines.append("retention=" + os.environ.get("MV_BACKUP_RETENTION", "unknown"))
db_path = os.path.join(work, "data", "state", "data_db.json")
if os.path.exists(db_path):
    with open(db_path) as fh:
        db = json.load(fh)
    for key in ("users", "members", "payments", "orders", "interests", "views", "vendors", "registrations"):
        v = db.get(key)
        if isinstance(v, list):
            lines.append(f"count.{key}={len(v)}")
        elif isinstance(v, dict):
            lines.append(f"count.{key}={len(v)}")
    lines.append(f"db_bytes={os.path.getsize(db_path)}")
media = os.path.join(work, "data", "media")
n = 0
total = 0
for root, _d, files in os.walk(media):
    for f in files:
        n += 1
        total += os.path.getsize(os.path.join(root, f))
env_dir = os.path.join(work, "env")
try:
    env_names = sorted(os.listdir(env_dir))
except Exception:
    env_names = []
lines.append("env.run_api_env=" + ("present" if "run-api.env" in env_names else "missing"))
lines.append("env.ecosystem_files=" + str(sum(1 for x in env_names if x.startswith("ecosystem-"))))
lines.append("env.files=" + ",".join(env_names))
lines.append("env.launcher=" + ("present" if "run-api.sh" in env_names else "missing"))
lines.append("env.pm2_dump=" + ("present" if "dump.pm2" in env_names else "missing"))
lines.append(f"media_files={n}")
lines.append(f"media_bytes={total}")
try:
    jl = json.load(open(os.path.join(work, "env", "pm2-jlist.json")))
    for app in jl:
        lines.append(f"pm2.{app['name']}={app['pm2_env'].get('status')}:{app['pm2_env'].get('pm_cwd')}")
except Exception:
    pass
with open(os.path.join(work, "MANIFEST.txt"), "w") as fh:
    fh.write("\n".join(lines) + "\n")
sums = []
for root, _d, files in os.walk(work):
    for f in sorted(files):
        p = os.path.join(root, f)
        if p.endswith((".sha256", "MANIFEST.sha256")):
            continue
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        sums.append(f"{h.hexdigest()}  {os.path.relpath(p, work)}")
with open(os.path.join(work, "MANIFEST.sha256"), "w") as fh:
    fh.write("\n".join(sums) + "\n")
print("manifest files:", len(sums))
PY

# ---- archive
ARCHIVE="$OUT/data-$STAMP.tar.gz"
archive_members=(data env MANIFEST.txt)
[ -f "$WORK/MANIFEST.sha256" ] && archive_members+=(MANIFEST.sha256)
tar -C "$WORK" -czf "$ARCHIVE" "${archive_members[@]}" || { rm -f "$ARCHIVE"; fail "tar failed; no archive left behind"; }
tar -tzf "$ARCHIVE" > /dev/null || fail "archive is not readable after writing"
if [ -n "$ENC_KEY_FILE" ] && [ -f "$ENC_KEY_FILE" ]; then
  # list to a file, never a pipe: grep -q closes the pipe early, tar takes SIGPIPE,
  # and under pipefail that reads as "no match" - a guard that fails open.
  listing="$WORK/archive-listing.txt"
  tar -tzf "$ARCHIVE" > "$listing" || { rm -f "$ARCHIVE"; fail "could not list the archive before encrypting"; }
  key_base=$(basename "$ENC_KEY_FILE")
  if grep -Fxq -- "$key_base" "$listing" || grep -Fq -- "/$key_base" "$listing"; then
    rm -f "$ARCHIVE"
    fail "refusing to encrypt: the archive contains a file named $key_base"
  fi
  # Four guards around the encryption and, until 2026-12-21, none around the contents.
  # The contents are what failed: an archive of member data with no runtime config is
  # unrestorable, and a green backup check cannot tell the difference.
  if ! grep -Fxq -- "env/run-api.env" "$listing"; then
    rm -f "$ARCHIVE"
    fail "refusing to ship a backup without the live runtime config: env/run-api.env is not in the archive (no running backend release was found, or its run-api.env is missing)"
  fi
  if [ "${MV_TEST_FORCE_ENCRYPT_FAIL:-0}" = "1" ]; then
    enc_rc=1
  else
    openssl enc -aes-256-cbc -pbkdf2 -salt -in "$ARCHIVE" -out "$ARCHIVE.enc" -pass "file:$ENC_KEY_FILE"
    enc_rc=$?
  fi
  if [ "$enc_rc" -ne 0 ]; then
    rm -f "$ARCHIVE" "$ARCHIVE.enc"
    fail "encryption failed; plaintext removed so nothing unencrypted is left in $OUT"
  fi
  rm -f "$ARCHIVE"
  ARCHIVE="$ARCHIVE.enc"
fi
chmod 600 "$ARCHIVE"
( cd "$(dirname "$ARCHIVE")" && sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256" ) || fail "could not write the archive checksum sidecar"
# Authenticity tag over the ciphertext. Written after openssl has closed the file and after the
# checksum, computed by reading the .enc back from disk, then verified once from disk again so a
# short write cannot leave a tag that does not describe the file.
MAC=$(mac_of "$MAC_KEY_FILE" "$ARCHIVE") || fail "could not compute the archive MAC"
printf '%s  %s\n' "$MAC" "$(basename "$ARCHIVE")" > "$ARCHIVE.mac" || fail "could not write the archive MAC sidecar"
MAC_CHECK=$(mac_of "$MAC_KEY_FILE" "$ARCHIVE") || fail "could not re-read the archive for MAC verification"
[ "$MAC" = "$MAC_CHECK" ] || fail "the MAC read back from disk does not match the one just written; refusing to leave an archive whose tag does not describe it"
echo "mac: $MAC"
echo "archive: $ARCHIVE"
ls -l "$ARCHIVE"
cat "$WORK/MANIFEST.txt"

# ---- monotonic check: this manifest against the recent maximum of the previous ones
# A copy that lost something copies perfectly, so comparing the staged tree to the live tree cannot
# see a live tree that was already short. The earlier manifests can: members and media only fall on
# this site when someone asks for it, one or two at a time, not tens of percent. The baseline is the
# maximum over the last few runs rather than only the previous one, because a tree that shrinks two
# files per run never trips a check against yesterday. The archive is written and verified above, so
# a breach does not cost the night's backup: it fails the run after the backup exists and records why.
HISTORY="$DEST/manifest-history.txt"
prev_archive=$(find "$DEST" -maxdepth 2 -name 'data-*.tar.gz.enc' ! -name "data-$STAMP.tar.gz.enc" -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -1 | cut -d' ' -f2-)
prev_manifest="$WORK/prev-MANIFEST.txt"
if [ -s "$HISTORY" ]; then
  : > "$prev_manifest"
elif [ -n "$prev_archive" ] && openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$ENC_KEY_FILE" -in "$prev_archive" 2>/dev/null | tar -xzO MANIFEST.txt > "$prev_manifest" 2>/dev/null; then
  echo "monotonic: seeding the baseline from $(basename "$prev_archive")"
else
  : > "$prev_manifest"
  echo "monotonic: no history and no readable previous manifest; nothing to compare"
fi
python3 - "$WORK/MANIFEST.txt" "$prev_manifest" "$OUT" "$HISTORY" <<'PYEOF'
import os, sys
cur_path, prev_path, out_dir, hist_path = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
KEYS = ("media_files", "count.users", "count.payments", "count.interests", "count.views")
def load(p):
    d = {}
    if not os.path.exists(p):
        return d
    for line in open(p):
        if "=" in line:
            k, v = line.strip().split("=", 1)
            d[k] = v
    return d
cur = load(cur_path)
stamp = cur.get("created_utc", "")
rows = []
if os.path.exists(hist_path):
    for line in open(hist_path):
        parts = line.split()
        if not parts:
            continue
        d = {}
        for p in parts[1:]:
            if "=" in p:
                k, v = p.split("=", 1)
                d[k] = v
        rows.append((parts[0], d))
prev = load(prev_path)
line = " ".join([stamp] + ["%s=%s" % (k, cur.get(k, "")) for k in KEYS]) + "\n"
try:
    hist = open(hist_path).readlines()[-199:] if os.path.exists(hist_path) else []
    hist.append(line)
    open(hist_path, "w").writelines(hist)
except Exception as e:
    print("monotonic: could not record history: %s" % e)
if not rows and not prev:
    print("monotonic: first run recorded, nothing to compare yet")
    sys.exit(0)
base = {}
src = "the last %d runs" % min(len(rows), 8) if rows else "the previous archive"
for k in KEYS:
    vals = []
    for _s, d in rows[-8:]:
        try:
            vals.append(int(d[k]))
        except Exception:
            pass
    if not vals and k in prev:
        try:
            vals.append(int(prev[k]))
        except Exception:
            pass
    if vals:
        base[k] = max(vals)
notes, breaches = [], []
def check(key, tol_abs=0, tol_pct=0.0):
    a = base.get(key)
    try:
        b = int(cur[key])
    except Exception:
        return
    if a is None:
        return
    notes.append("%s: baseline %d, now %d (%+d)" % (key, a, b, b - a))
    allowed = max(tol_abs, int(a * tol_pct))
    if a - b > allowed:
        breaches.append("%s fell from a recent %d to %d; a fall of up to %d is treated as member activity" % (key, a, b, allowed))
check("media_files", tol_abs=2, tol_pct=0.01)
check("count.users")
check("count.payments")
check("count.interests", tol_abs=5, tol_pct=0.05)
check("count.views", tol_abs=5, tol_pct=0.05)
if "media_bytes" in base and "media_bytes" in cur:
    try:
        notes.append("media_bytes: baseline %d, now %d (%+d), reported not judged" % (base["media_bytes"], int(cur["media_bytes"]), int(cur["media_bytes"]) - base["media_bytes"]))
    except Exception:
        pass
for n in notes:
    print("monotonic: " + n)
if breaches:
    lines = ["A count fell further than member activity explains, so the live tree may have been short",
             "when this copy was made. The archive this run wrote is still in place and is named above.",
             ""] + breaches + [""]
    open(os.path.join(out_dir, "MONOTONIC-BREACH.txt"), "w").write("\n".join(lines))
    for b in breaches:
        print("MONOTONIC BREACH: " + b, file=sys.stderr)
    sys.exit(1)
print("monotonic: consistent with " + src)
PYEOF

# ---- retention: newest KEEP_DAILY, plus newest archive of each of the last KEEP_WEEKLY weeks
python3 - "$DEST" "$KEEP_DAILY" "$KEEP_WEEKLY" <<'PY'
import datetime, glob, os, shutil, sys
dest, keep_daily, keep_weekly = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
dirs = [d for d in glob.glob(os.path.join(dest, "manavivaha-*")) if os.path.isdir(d)]
dirs.sort(key=os.path.getmtime, reverse=True)
keep = set(dirs[:keep_daily])
weeks = {}
for d in dirs:
    iso = datetime.datetime.utcfromtimestamp(os.path.getmtime(d)).isocalendar()[:2]
    weeks.setdefault(iso, d)
for _iso, d in sorted(weeks.items(), reverse=True)[:keep_weekly]:
    keep.add(d)
for d in dirs:
    if d not in keep:
        shutil.rmtree(d)
        print("pruned", d)
print("kept", len(keep), "archives")
PY

# Plaintext archives are unencrypted member data on disk. Once this run has produced an
# encrypted archive AND that archive verifies, remove any leftover plaintext under the
# backup root, including ones from older runs that predate the key guard. Guarded so an
# unencrypted run never deletes its own output, and so a failed encrypt never triggers it.
if [ -n "${ENC_KEY_FILE:-}" ] && [ -f "$ARCHIVE" ] && [ -f "$ARCHIVE.sha256" ]; then
  if ( cd "$(dirname "$ARCHIVE")" && sha256sum -c "$(basename "$ARCHIVE").sha256" > /dev/null 2>&1 ); then
    swept=$(find "$DEST" -type f \( -name 'data-*.tar.gz' -o -name 'data-*.tar.gz.sha256' \) -print -delete | wc -l)
    echo "plaintext sweep: removed $swept stale plaintext file(s) after verifying $(basename "$ARCHIVE")"
  else
    echo "WARNING: new encrypted archive failed its own checksum; plaintext sweep skipped"
  fi
fi

echo "=== done $STAMP; free after: $(df -Pm "$DEST" | awk 'NR==2{print $4}') MB ==="

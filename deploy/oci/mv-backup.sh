#!/usr/bin/env bash
# Manavivaha production backup: consistent, verified, pruned. Read-only against live data.
# Install: /home/ubuntu/bin/mv-backup.sh  (root cron or ubuntu cron, see README)
set -Eeuo pipefail
umask 077

SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
if [ "${1:-}" = "--self-test" ]; then
  set +e
  root=$(mktemp -d /tmp/mv-backup-selftest-XXXXXX)
  trap 'rm -rf "$root"' EXIT
  pass=0; failn=0
  check() { if [ "$2" = 1 ]; then echo "  PASS $1"; pass=$((pass+1)); else echo "  FAIL $1"; failn=$((failn+1)); fi; }
  manifest_of() { local a; a=$(find "$1" -name 'data-*.tar.gz.enc' | head -1); [ -n "$a" ] || return 1; openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$2" -in "$a" 2>/dev/null | tar -xzO MANIFEST.txt 2>/dev/null; }

  # fixture: a normal small data dir
  mkdir -p "$root/a/data/state" "$root/a/data/media"
  printf '{"users":[],"interests":[],"payments":[],"otps":{},"verified_phones":[],"views":[],"saves":[],"digest":[]}' > "$root/a/data/state/data_db.json"
  echo x > "$root/a/data/media/p.jpg"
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

  set -e
  echo "case M: the login throttle's state is excluded, everything else still rides"
  mkdir -p "$root/m2/data/state" "$root/m2/data/media"
  cp "$root/a/data/state/data_db.json" "$root/m2/data/state/data_db.json"
  printf '{"users":21}' > "$root/m2/data/state/support_bot_state.json"
  printf '{"9876543210|203.0.113.9":{"fails":3,"locked_until":null}}' > "$root/m2/data/state/pw_fails.json"
  mkdir -p "$root/m2/data/app-state"
  printf '{"9876543210|203.0.113.9":{"fails":1}}' > "$root/m2/data/app-state/pw_fails.json"
  printf '{"tmp_but_real":1}' > "$root/m2/data/state/attempt_state.json"
  printf '{"truncated":' > "$root/m2/data/state/halfwritten.json.tmp"
  printf '{"hidden":' > "$root/m2/data/state/.hidden.json.tmp"
  echo z > "$root/m2/data/media/r.jpg"
  printf 'KEY' > "$root/m2/outside.key"
  out=$(MV_BACKUP_TRIGGER=manual DATA="$root/m2/data" DEST="$root/m2/backups" WORKROOT="$root/m2" ENC_KEY_FILE="$root/m2/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -eq 0 ] && r=1 || r=0
  check "the run completes with the throttle state present" $r
  enc=$(find "$root/m2/backups" -name '*.enc' | head -1)
  members=$(openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/m2/outside.key" -in "$enc" 2>/dev/null | tar -tzf - 2>/dev/null)
  echo "$members" | grep -q 'pw_fails.json' && r=0 || r=1
  check "no pw_fails.json in the archive, at any depth" $r
  echo "$members" | grep -q 'data/state/data_db.json' && r=1 || r=0
  check "the core database is still in the archive" $r
  echo "$members" | grep -q 'data/state/support_bot_state.json' && r=1 || r=0
  check "an ordinary state store is still in the archive" $r
  echo "$members" | grep -q 'data/media/r.jpg' && r=1 || r=0
  check "media is still in the archive" $r
  echo "$members" | grep -q '\.tmp$' && r=0 || r=1
  check "no half-written .tmp file in the archive, dot-prefixed or not" $r
  echo "$members" | grep -q 'data/state/attempt_state.json' && r=1 || r=0
  check "a state file whose name merely contains 'tmp' still rides" $r
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/m2/outside.key" -in "$enc" 2>/dev/null | tar -xzO 2>/dev/null | grep -q '9876543210' && r=0 || r=1
  check "no member phone number from the throttle state survives anywhere in the bytes" $r
  manifest_of "$root/m2/backups" "$root/m2/outside.key" | grep -q 'excluded_state_files=pw_fails.json' && r=1 || r=0
  check "and the manifest records what was left out" $r
  # the state-dir copy is never staged (the find skips it), so the sweep reports the one
  # that was staged from another directory - both are absent from the archive either way
  echo "$out" | grep -q 'excluded from the archive: pw_fails.json (1 file(s))' && r=1 || r=0
  check "the run says out loud how many it removed" $r

  echo "self-test: $pass passed, $failn failed"
  [ "$failn" -eq 0 ]
  exit $?
fi

DATA="${DATA:-/home/ubuntu/manavivaha-data}"
DEST="${DEST:-/home/ubuntu/backups}"
KEEP_DAILY="${KEEP_DAILY:-7}"
KEEP_WEEKLY="${KEEP_WEEKLY:-4}"
MIN_FREE_MB="${MIN_FREE_MB:-5000}"
# Login-throttle state, deliberately kept OUT of every archive. Named here so the
# staging step and the manifest both refer to one place (see the exclusion note).
EXCLUDED_STATE_FILE="${EXCLUDED_STATE_FILE:-pw_fails.json}"
WORKROOT="${WORKROOT:-/home/ubuntu}"
ENC_KEY_FILE="${ENC_KEY_FILE:-}"          # required: openssl -pass file:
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

# The published erasure page promises "an encrypted backup every six hours, keeps the
# four most recent, about a day". That sentence is only true at KEEP_DAILY=4 and
# KEEP_WEEKLY=0, and those values come from the unit's Environment rather than from this
# script's defaults. A unit that loses its Environment would silently keep seven and make
# the page false, so say so loudly and record what was actually used. Deliberately a
# warning, not a refusal: no backup at all is worse than a backup with the wrong count.
PUBLISHED_KEEP_DAILY=4
PUBLISHED_KEEP_WEEKLY=0
RETENTION_MATCHES_COPY=yes
if [ "$KEEP_DAILY" != "$PUBLISHED_KEEP_DAILY" ] || [ "$KEEP_WEEKLY" != "$PUBLISHED_KEEP_WEEKLY" ]; then
  RETENTION_MATCHES_COPY=no
  if [ "$DEST" = "/home/ubuntu/backups" ]; then
    echo "WARNING: retention is KEEP_DAILY=$KEEP_DAILY KEEP_WEEKLY=$KEEP_WEEKLY, but the published promise is KEEP_DAILY=$PUBLISHED_KEEP_DAILY KEEP_WEEKLY=$PUBLISHED_KEEP_WEEKLY. The erasure page says the four most recent are kept; that sentence is false at these values. Check the unit's Environment." >&2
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
    find "$DATA/state" -maxdepth 1 -type f ! -name '*.sqlite3' ! -name '*.db' ! -name '*.tmp' ! -name "$EXCLUDED_STATE_FILE" -print0 \
      | xargs -0 -r cp -a -t "$WORK/data/state" --
  else
    cp -a "$DATA/$d/." "$WORK/data/$d/"
  fi
done

# ---- EXCLUDED ON PURPOSE: the login throttle's state (EXCLUDED_STATE_FILE)
# That file maps "<10-digit phone>|<client ip>" to a failure count and a lock expiry, so
# a bundle carrying it carries members' phone numbers in clear next to the addresses that
# tried them - up to PW_STATE_MAX_BYTES (4 MB) of them. Nothing is lost by dropping it:
# every lock resets on restore, and a restored box with no lockouts is the correct
# starting state. It is excluded by name at any depth, not by narrowing a pattern, so the
# next reader sees it was considered instead of widening something and bringing it back.
excluded_n=$(find "$WORK/data" -type f -name "$EXCLUDED_STATE_FILE" -print -delete 2>/dev/null | wc -l)
[ "$excluded_n" -gt 0 ] && echo "excluded from the archive: $EXCLUDED_STATE_FILE ($excluded_n file(s))"
export MV_BACKUP_EXCLUDED_STATE_FILE="$EXCLUDED_STATE_FILE"

# ---- Half-written atomic writes are not state either. The old staging pattern was
# '.*.tmp', which only caught dot-prefixed temps; a writer that leaves
# <name>.json.tmp behind put a truncated JSON into the archive. Match every *.tmp,
# and keep a file whose name merely CONTAINS "tmp" (attempt_state.json) - the
# self-test asserts both halves of that.
tmp_n=$(find "$WORK/data" -type f -name '*.tmp' -print -delete 2>/dev/null | wc -l)
[ "$tmp_n" -gt 0 ] && echo "excluded from the archive: $tmp_n *.tmp file(s) (half-written atomic writes, not state)"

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
mkdir -p "$WORK/env"
if compgen -G "/home/ubuntu/ecosystem-*.json" > /dev/null; then
  cp -a /home/ubuntu/ecosystem-*.json "$WORK/env/" || fail "could not copy the ecosystem env files; refusing to ship a backup without the runtime config"
else
  echo "note: no ecosystem-*.json on this host"
fi
[ -f /etc/caddy/Caddyfile ] && cp -a /etc/caddy/Caddyfile "$WORK/env/Caddyfile"
[ -f /home/ubuntu/.pm2/dump.pm2 ] && cp -a /home/ubuntu/.pm2/dump.pm2 "$WORK/env/dump.pm2"
if command -v pm2 > /dev/null 2>&1; then
  pm2 jlist > "$WORK/env/pm2-jlist.json" || fail "pm2 jlist failed; the backup would not record what was running"
else
  echo "note: pm2 not installed on this host"
fi
chmod -R go-rwx "$WORK/env"

# ---- manifest: counts, live releases, checksums
python3 - "$WORK" <<'PY'
import hashlib, json, os, subprocess, sys, time
work = sys.argv[1]
lines = [f"created_utc={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}"]
lines.append("trigger=" + os.environ.get("MV_BACKUP_TRIGGER_RESOLVED", "unknown"))
lines.append("trigger_source=" + os.environ.get("MV_BACKUP_TRIGGER_SOURCE", "unknown"))
lines.append("retention=" + os.environ.get("MV_BACKUP_RETENTION", "unknown"))
lines.append("excluded_state_files=" + os.environ.get("MV_BACKUP_EXCLUDED_STATE_FILE", "none") + " (login throttle state; not carried, see mv-backup.sh)")
lines.append("excluded_tmp_files=*.tmp (half-written atomic writes, not carried; see mv-backup.sh)")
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
if find "$WORK/data" -type f -name "$EXCLUDED_STATE_FILE" -print -quit 2>/dev/null | grep -q .; then
  fail "$EXCLUDED_STATE_FILE is still staged; refusing to write an archive that carries the login throttle state"
fi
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
echo "archive: $ARCHIVE"
ls -l "$ARCHIVE"
cat "$WORK/MANIFEST.txt"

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

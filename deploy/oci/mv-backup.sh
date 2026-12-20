#!/usr/bin/env bash
# Manavivaha production backup: consistent, verified, pruned. Read-only against live data.
# Install: /home/ubuntu/bin/mv-backup.sh  (root cron or ubuntu cron, see README)
set -Eeuo pipefail
umask 077

SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"

# An archive that exists, is big enough, is young enough and matches its sidecar is still only a
# file. This answers the question the other checks cannot: does it open. Decrypt to stdout, list
# the tar, discard both. Under pipefail either half failing fails the check.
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
  if find "$root/e/backups" -name 'data-20200101T000000Z.tar.gz' | grep -q .; then r=1; else r=0; fi
  check "an uncovered leftover plaintext archive is KEPT, not swept" $r
  echo "$out" | grep -q "no encrypted archive with the same stamp opens" && r=1 || r=0
  check "and the run names it on stderr" $r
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

  echo "case O: an archive that does not open is not a backup"
  mkdir -p "$root/o/data/state"
  cp "$root/a/data/state/data_db.json" "$root/o/data/state/data_db.json"
  printf 'KEY' > "$root/o/outside.key"
  out=$(DATA="$root/o/data" DEST="$root/o/backups" WORKROOT="$root/o" ENC_KEY_FILE="$root/o/outside.key" KEEP_DAILY=4 KEEP_WEEKLY=0 "$SELF" 2>&1); rc=$?
  enc=$(find "$root/o/backups" -name 'data-*.tar.gz.enc' | head -1)
  ENC_KEY_FILE="$root/o/outside.key" "$SELF" --verify-archive "$enc" >/dev/null 2>&1 && r=1 || r=0
  check "a freshly written archive opens with its own key" $r
  head -c 300 "$enc" > "$root/o/short.enc"
  ENC_KEY_FILE="$root/o/outside.key" "$SELF" --verify-archive "$root/o/short.enc" >/dev/null 2>&1 && r=0 || r=1
  check "a truncated archive is reported as not opening" $r
  printf 'wrong-key-material\n' > "$root/o/other.key"
  ENC_KEY_FILE="$root/o/other.key" "$SELF" --verify-archive "$enc" >/dev/null 2>&1 && r=0 || r=1
  check "the same archive with the wrong key is reported as not opening" $r

  echo "case P: the plaintext sweep only removes what an encrypted archive covers"
  mkdir -p "$root/p/data/state"
  cp "$root/a/data/state/data_db.json" "$root/p/data/state/data_db.json"
  printf 'KEY' > "$root/p/outside.key"
  out=$(DATA="$root/p/data" DEST="$root/p/backups" WORKROOT="$root/p" ENC_KEY_FILE="$root/p/outside.key" KEEP_DAILY=9 KEEP_WEEKLY=0 "$SELF" 2>&1)
  first=$(find "$root/p/backups" -name 'data-*.tar.gz.enc' | head -1)
  s1=$(basename "$first" .tar.gz.enc)
  printf 'COVERED' > "$root/p/backups/$(basename "$(dirname "$first")")/$s1.tar.gz"
  mkdir -p "$root/p/backups/manavivaha-20200101T000000Z"
  printf 'UNCOVERED' > "$root/p/backups/manavivaha-20200101T000000Z/data-20200101T000000Z.tar.gz"
  out=$(DATA="$root/p/data" DEST="$root/p/backups" WORKROOT="$root/p" ENC_KEY_FILE="$root/p/outside.key" KEEP_DAILY=9 KEEP_WEEKLY=0 "$SELF" 2>&1)
  [ -f "$root/p/backups/$(basename "$(dirname "$first")")/$s1.tar.gz" ] && r=0 || r=1
  check "a plaintext archive with a proven encrypted counterpart is swept" $r
  [ -f "$root/p/backups/manavivaha-20200101T000000Z/data-20200101T000000Z.tar.gz" ] && r=1 || r=0
  check "a plaintext archive with no encrypted counterpart is kept" $r
  echo "$out" | grep -q "kept 1 without one" && r=1 || r=0
  check "and the run says so on its output" $r

  echo "case Q: a manifest that shrinks beyond tolerance stops the run"
  mkdir -p "$root/q/data/state" "$root/q/data/media"
  cp "$root/a/data/state/data_db.json" "$root/q/data/state/data_db.json"
  for i in 1 2 3 4 5; do echo "m$i" > "$root/q/data/media/p$i.jpg"; done
  printf 'KEY' > "$root/q/outside.key"
  out=$(DATA="$root/q/data" DEST="$root/q/backups" WORKROOT="$root/q" ENC_KEY_FILE="$root/q/outside.key" KEEP_DAILY=9 KEEP_WEEKLY=0 "$SELF" 2>&1); rc=$?
  check "a first run with no history passes" $([ $rc -eq 0 ] && echo 1 || echo 0)
  # move the first archive to an older stamp so the second run compares against it
  d1=$(dirname "$(find "$root/q/backups" -name 'data-*.tar.gz.enc' | head -1)")
  mv "$d1" "$root/q/backups/manavivaha-20200101T000000Z"
  mv "$root/q/backups/manavivaha-20200101T000000Z"/data-*.tar.gz.enc "$root/q/backups/manavivaha-20200101T000000Z/data-20200101T000000Z.tar.gz.enc"
  rm -f "$root/q/data/media/p2.jpg" "$root/q/data/media/p3.jpg" "$root/q/data/media/p4.jpg" "$root/q/data/media/p5.jpg"
  out=$(DATA="$root/q/data" DEST="$root/q/backups" WORKROOT="$root/q" ENC_KEY_FILE="$root/q/outside.key" KEEP_DAILY=9 KEEP_WEEKLY=0 "$SELF" 2>&1); rc=$?
  check "a media drop beyond tolerance fails the run" $([ $rc -ne 0 ] && echo 1 || echo 0)
  ls "$root/q"/backups/*/MONOTONIC-BREACH.txt >/dev/null 2>&1 && r=1 || r=0
  check "and the breach is recorded beside the archive" $r
  n=$(find "$root/q/backups" -name 'data-*.tar.gz.enc' | wc -l)
  check "and the archive from the failing run is still written" $([ "$n" -eq 2 ] && echo 1 || echo 0)
  enc_last=$(find "$root/q/backups" -name 'data-*.tar.gz.enc' ! -name 'data-20200101T000000Z.tar.gz.enc' | head -1)
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/q/outside.key" -in "$enc_last" 2>/dev/null | tar -tzf - | grep -q '^manifest-history.txt$' && r=1 || r=0
  check "the baseline travels inside the archive" $r

  echo "case R: a staged copy that lost a file is called out"
  mkdir -p "$root/r/data/state" "$root/r/data/media"
  cp "$root/a/data/state/data_db.json" "$root/r/data/state/data_db.json"
  for i in 1 2 3; do echo "m$i" > "$root/r/data/media/p$i.jpg"; done
  printf 'KEY' > "$root/r/outside.key"
  out=$(MV_TEST_SHORT_STAGE=1 DATA="$root/r/data" DEST="$root/r/backups" WORKROOT="$root/r" ENC_KEY_FILE="$root/r/outside.key" KEEP_DAILY=9 KEEP_WEEKLY=0 "$SELF" 2>&1); rc=$?
  check "the run still completes and keeps its archive" $([ $rc -eq 0 ] && echo 1 || echo 0)
  echo "$out" | grep -q "the staged copy is short of the live tree" && r=1 || r=0
  check "and says the staged copy is short" $r
  enc_r=$(find "$root/r/backups" -name 'data-*.tar.gz.enc' | head -1)
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/r/outside.key" -in "$enc_r" 2>/dev/null | tar -xzO MANIFEST.txt | grep -q '^staged_short=yes$' && r=1 || r=0
  check "and records staged_short=yes in the manifest" $r
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/r/outside.key" -in "$enc_r" 2>/dev/null | tar -xzO MANIFEST.txt | grep -q '^live.media_files=3$' && r=1 || r=0
  check "and records the live count beside the staged one" $r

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
    find "$DATA/state" -maxdepth 1 -type f ! -name '*.sqlite3' ! -name '*.db' ! -name '.*.tmp' -print0 \
      | xargs -0 -r cp -a -t "$WORK/data/state" --
  else
    cp -a "$DATA/$d/." "$WORK/data/$d/"
  fi
done

# Test hook: simulate a staged copy that lost a file, so the live-versus-staged comparison can be
# proved to fire rather than assumed to. Never set outside the selftest.
if [ "${MV_TEST_SHORT_STAGE:-0}" = "1" ]; then
  find "$WORK/data/media" -type f 2>/dev/null | head -1 | xargs -r rm -f
fi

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

# The baseline travels with the data. The history of previous runs goes into the archive, so a
# restored box has a real baseline on its first backup instead of a blank one, and the thing the
# monotonic check compares against survives the disaster it is meant to detect.
[ -f "$DEST/manifest-history.txt" ] && cp "$DEST/manifest-history.txt" "$WORK/manifest-history.txt"

# ---- manifest: counts, live releases, checksums
python3 - "$WORK" "$DATA" <<'PY'
import hashlib, json, os, subprocess, sys, time
work, live = sys.argv[1], sys.argv[2]
db = {}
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
lines.append(f"media_files={n}")
lines.append(f"media_bytes={total}")

# The staged copy is what gets archived, and the manifest counts the staged copy. That makes the
# manifest a true record of the archive and says nothing about whether the archive matches the
# box. So count the live tree as well and put both numbers in the manifest. A staged count that
# comes out BELOW the live one means the copy lost something, and that is worth saying loudly.
# It cannot see a live tree that was already short - the copy reproduces that faithfully and the
# two numbers agree - which is what the monotonic check against earlier runs is for.
def media_counts(root):
    count = 0
    size = 0
    for r, _dirs, files in os.walk(os.path.join(root, "media")):
        for f in files:
            fp = os.path.join(r, f)
            try:
                size += os.path.getsize(fp)
            except OSError:
                continue
            count += 1
    return count, size

staged_short = "no"
try:
    live_n, live_total = media_counts(live)
    lines.append(f"live.media_files={live_n}")
    lines.append(f"live.media_bytes={live_total}")
    if live_n > n or live_total > total:
        staged_short = "yes"
        print("WARNING: the staged copy is short of the live tree: media_files staged %d, live %d; media_bytes staged %d, live %d" % (n, live_n, total, live_total), file=sys.stderr)
    live_db_path = os.path.join(live, "state", "data_db.json")
    if os.path.exists(live_db_path):
        try:
            live_db = json.load(open(live_db_path))
            for key in ("users", "members", "payments", "orders", "interests", "views", "vendors", "registrations"):
                lv = live_db.get(key)
                if not isinstance(lv, (list, dict)):
                    continue
                lines.append(f"live.count.{key}={len(lv)}")
                sv = db.get(key) if isinstance(db, dict) else None
                if isinstance(sv, (list, dict)) and len(sv) < len(lv):
                    staged_short = "yes"
                    print("WARNING: the staged copy holds fewer %s than the live state file: staged %d, live %d" % (key, len(sv), len(lv)), file=sys.stderr)
        except Exception as e:
            print("WARNING: could not read the live state file to compare counts: %s" % e, file=sys.stderr)
except Exception as e:
    print("WARNING: could not count the live tree to compare with the staged copy: %s" % e, file=sys.stderr)
lines.append(f"staged_short={staged_short}")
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
[ -f "$WORK/manifest-history.txt" ] && archive_members+=(manifest-history.txt)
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
  # The archive is only a backup if it opens. A file that decrypts and lists now is a backup
  # tonight; the same file discovered on the night it is needed is a hope. The check is cheap
  # on an archive this size and it is the only one that touches the ciphertext with the key.
  if ! archive_opens "$ARCHIVE" "$ENC_KEY_FILE"; then
    mv "$ARCHIVE" "$ARCHIVE.broken" 2>/dev/null || true
    fail "the archive does not decrypt and list with the key that just encrypted it; renamed to $(basename "$ARCHIVE").broken so it cannot be mistaken for a good backup. Nothing was written that can be restored."
  fi
  echo "archive opens: decrypt and list verified with the key"
fi
chmod 600 "$ARCHIVE"
( cd "$(dirname "$ARCHIVE")" && sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256" ) || fail "could not write the archive checksum sidecar"
echo "archive: $ARCHIVE"
ls -l "$ARCHIVE"
cat "$WORK/MANIFEST.txt"

# ---- monotonic check: this manifest against the recent maximum of the previous ones
# A copy that lost something copies perfectly, so comparing the staged tree to the live tree
# cannot see a live tree that was already short. The earlier manifests can: media and members
# only fall on this site when a member asks for it, which is one or two files, not tens of
# percent. The baseline is the maximum over the last few runs rather than only the previous
# one, because a tree that shrinks two files per run never trips a check against yesterday.
# The archive is already written and verified above, so a breach does not cost the night's
# backup: it fails the run after the backup exists, and records why beside it.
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
    a, b = base.get(key), None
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

# Plaintext archives are unencrypted member data on disk, so they must go. But deleting by
# filename pattern alone is how a snapshot disappears with nothing to replace it: on 19 December
# a hand-run without the key wrote data-20261219T034159Z.tar.gz, no encrypted archive covered that
# period, and a later sweep removed it by pattern with no way to know. A plaintext archive is now
# only removed when an encrypted archive with the SAME stamp sits beside it AND that encrypted
# archive decrypts and lists. Anything else is left in place and named on stderr, so the next
# person decides with the facts rather than discovering the gap later.
if [ -n "${ENC_KEY_FILE:-}" ] && [ -f "$ARCHIVE" ] && [ -f "$ARCHIVE.sha256" ]; then
  if archive_opens "$ARCHIVE" "$ENC_KEY_FILE"; then
    swept=0; kept_plain=0
    while IFS= read -r pt; do
      [ -n "$pt" ] || continue
      pt_stamp=$(basename "$pt" | sed -n 's/^data-\(.*\)\.tar\.gz$/\1/p')
      enc_same="$(dirname "$pt")/data-$pt_stamp.tar.gz.enc"
      if [ -n "$pt_stamp" ] && [ -f "$enc_same" ] && archive_opens "$enc_same" "$ENC_KEY_FILE"; then
        rm -f -- "$pt" "$pt.sha256"
        swept=$((swept+1))
      else
        kept_plain=$((kept_plain+1))
        echo "WARNING: plaintext archive left in place, no encrypted archive with the same stamp opens beside it: $pt" >&2
      fi
    done < <(find "$DEST" -type f -name 'data-*.tar.gz' 2>/dev/null)
    echo "plaintext sweep: removed $swept plaintext archive(s) with a proven encrypted counterpart, kept $kept_plain without one"
  else
    echo "WARNING: the new encrypted archive does not open; plaintext sweep skipped" >&2
  fi
fi

echo "=== done $STAMP; free after: $(df -Pm "$DEST" | awk 'NR==2{print $4}') MB ==="

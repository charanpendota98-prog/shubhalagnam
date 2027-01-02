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

  echo "case Y: throttle state and tmp scratch files are not shipped"
  mkdir -p "$root/y/data/state" "$root/y/data/media/nested"
  cp "$root/a/data/state/data_db.json" "$root/y/data/state/data_db.json"
  printf '{"pairs":{"0000000000|203.0.113.9":{"fails":1}}}\n' > "$root/y/data/state/pw_fails.json"
  printf 'partial' > "$root/y/data/state/data_db.json.abc123.tmp"
  printf 'partial' > "$root/y/data/media/nested/photo.jpg.tmp"
  echo k > "$root/y/data/media/keep.jpg"
  printf 'KEY' > "$root/y/outside.key"
  out=$(DATA="$root/y/data" DEST="$root/y/backups" WORKROOT="$root/y" ENC_KEY_FILE="$root/y/outside.key" "$SELF" 2>&1); rc=$?
  enc=$(find "$root/y/backups" -name '*.enc' | head -1)
  [ $rc -eq 0 ] && [ -n "$enc" ] && r=1 || r=0
  check "a state dir holding pw_fails.json still backs up" $r
  listing="$root/y/listing.txt"
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/y/outside.key" -in "$enc" 2>/dev/null | tar -tz 2>/dev/null > "$listing"
  grep -q "pw_fails.json" "$listing" && r=0 || r=1
  check "the archive carries no pw_fails.json" $r
  grep -q "\.tmp$" "$listing" && r=0 || r=1
  check "the archive carries no *.tmp at any depth" $r
  if grep -qx "data/state/data_db.json" "$listing" && grep -qx "data/media/keep.jpg" "$listing"; then r=1; else r=0; fi
  check "everything else in those directories is still shipped" $r

  echo "case X: the operating machinery ships with the archive"
  mkdir -p "$root/x/data/state" "$root/x/data/media" "$root/x/hbin" "$root/x/hlocal" "$root/x/hunits/mv-backup.service.d"
  cp "$root/a/data/state/data_db.json" "$root/x/data/state/data_db.json"
  printf '#!/bin/bash\necho restore\n' > "$root/x/hbin/mv-restore.sh"
  printf '#!/bin/bash\necho flip\n' > "$root/x/hbin/mv-flip.sh"
  printf '#!/bin/bash\necho stale\n' > "$root/x/hbin/mv-flip.sh.bak-20260101T000000Z"
  printf '#!/bin/bash\necho rotate\n' > "$root/x/hlocal/mv-log-rotate.sh"
  printf '[Unit]\nDescription=x\n' > "$root/x/hunits/mv-backup.service"
  printf '[Service]\nEnvironment=A=1\n' > "$root/x/hunits/mv-backup.service.d/70-x.conf"
  printf '[Unit]\nDescription=p\n' > "$root/x/hunits/pm2-manavivaha.service"
  printf 'KEY' > "$root/x/outside.key"
  out=$(DATA="$root/x/data" DEST="$root/x/backups" WORKROOT="$root/x" ENC_KEY_FILE="$root/x/outside.key" \
        HOST_BIN="$root/x/hbin" HOST_LOCALBIN="$root/x/hlocal" HOST_UNITS="$root/x/hunits" "$SELF" 2>&1); rc=$?
  enc=$(find "$root/x/backups" -name '*.enc' | head -1)
  [ $rc -eq 0 ] && [ -n "$enc" ] && r=1 || r=0
  check "a run with machinery present still backs up" $r
  listing="$root/x/listing.txt"
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/x/outside.key" -in "$enc" 2>/dev/null | tar -tz 2>/dev/null > "$listing"
  grep -qx "host/bin/mv-restore.sh" "$listing" && r=1 || r=0
  check "the archive carries the bin scripts" $r
  grep -qx "host/localbin/mv-log-rotate.sh" "$listing" && r=1 || r=0
  check "the archive carries /usr/local/bin/mv-log-rotate.sh" $r
  if grep -qx "host/systemd/mv-backup.service" "$listing" && grep -qx "host/systemd/pm2-manavivaha.service" "$listing"; then r=1; else r=0; fi
  check "the archive carries the unit files" $r
  grep -q "mv-backup.service.d/70-x.conf" "$listing" && r=1 || r=0
  check "the archive carries the unit drop-ins" $r
  # Both halves in one assertion: "no .bak" alone is satisfied by an empty archive, which is the
  # failure this case exists to catch, so the live script must be present for it to count.
  if grep -qx "host/bin/mv-flip.sh" "$listing" && ! grep -q "\.bak" "$listing"; then r=1; else r=0; fi
  check "the live script ships and a stale .bak copy does not" $r

  echo "case W: a state file the script has never heard of, and a subdirectory, both ship"
  # Self-contained machinery and runtime config: these cases assert on the CONTENTS of the archive, so
  # they must not depend on whether the host running the self-test has /home/ubuntu/bin or a live env.
  mkdir -p "$root/w/hostbin" "$root/w/live"
  printf '#!/bin/sh\n' > "$root/w/hostbin/mv-x.sh"
  printf 'export SELFTEST=1\n' > "$root/w/live/run-api.env"
  export HOST_BIN="$root/w/hostbin" HOST_LOCALBIN="$root/w/none" HOST_UNITS="$root/w/none"
  export LIVE_ROOT="$root/w/live" LIVE_ENV_FILE="$root/w/live/run-api.env"
  mkdir -p "$root/w/data/state/grants-private" "$root/w/data/media"
  cp "$root/a/data/state/data_db.json" "$root/w/data/state/data_db.json"
  printf '{"mode":"MODE_PRIVATE","grants":{"m1":{"birth":false}}}\n' > "$root/w/data/state/profile_grants.json"
  printf '{"note":"a state file invented after this script was written"}\n' > "$root/w/data/state/a_file_that_did_not_exist_yesterday.json"
  printf '{"deep":true}\n' > "$root/w/data/state/grants-private/deep.json"
  printf '{"pairs":{}}\n' > "$root/w/data/state/pw_fails.json"
  printf 'half' > "$root/w/data/state/scratch.tmp"
  mkdir -p "$root/w/data/state/erasure" && printf '{"ledger":1}\n' > "$root/w/data/state/erasure/ledger.jsonl"
  printf '{"event":"account_erased","tsap_id":"TSAP-TEST","at":"2027-01-02T00:00:00"}\n' > "$root/w/data/state/erasure/audit.jsonl"
  printf '{"tsap_id":"TSAP-TEST","at":"2027-01-02T00:00:00","outstanding":1}\n' > "$root/w/data/state/erasure/escalations.jsonl"
  # The three shapes a flat `find | xargs cp -t DIR` staging got wrong, planted here so the archive
  # listing below has to answer them: a file one level down, two files with the SAME basename in
  # different subdirectories (which used to collide and lose one), and a half-written .tmp.
  mkdir -p "$root/w/data/state/erasure/nested" "$root/w/data/state/erasure/a" "$root/w/data/state/erasure/b"
  printf '{"ledger":2}\n' > "$root/w/data/state/erasure/nested/old-ledger.jsonl"
  printf 'A\n' > "$root/w/data/state/erasure/a/ledger.jsonl"
  printf 'B\n' > "$root/w/data/state/erasure/b/ledger.jsonl"
  printf '{"ledger":3}\n' > "$root/w/data/state/erasure/ledger.jsonl.tmp"
  # A real database, so the sqlite exclusion is MEASURED rather than asserted: the raw file is left
  # out of the tar and the backup-API snapshot goes in under the same name.
  python3 - "$root/w/data/state/proof.sqlite3" <<'PYDB'
import sqlite3, sys
con = sqlite3.connect(sys.argv[1])
con.execute("create table t(x integer, y text)")
con.executemany("insert into t values(?,?)", [(1, "a"), (2, "b")])
con.commit(); con.close()
PYDB
  printf 'KEY' > "$root/w/outside.key"
  out=$(DATA="$root/w/data" DEST="$root/w/backups" WORKROOT="$root/w" ENC_KEY_FILE="$root/w/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -eq 0 ] && r=1 || r=0
  check "the backup still succeeds" $r
  wenc=$(find "$root/w/backups" -name 'data-*.tar.gz.enc' | head -1)
  if [ -n "$wenc" ] && openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/w/outside.key" -in "$wenc" 2>/dev/null | tar -tz 2>/dev/null > "$root/w/listing"; then r=1; else r=0; fi
  check "the archive can be listed" $r
  grep -qx "data/state/a_file_that_did_not_exist_yesterday.json" "$root/w/listing" && r=1 || r=0
  check "a state file created after the script was written is carried" $r
  grep -qx "data/state/profile_grants.json" "$root/w/listing" && r=1 || r=0
  check "profile_grants.json is carried" $r
  grep -qx "data/state/grants-private/deep.json" "$root/w/listing" && r=1 || r=0
  check "a state SUBDIRECTORY and its contents are carried" $r
  if grep -qx "data/state/pw_fails.json" "$root/w/listing" || grep -qx "data/state/scratch.tmp" "$root/w/listing"; then r=0; else r=1; fi
  check "throttle state and tmp scratch are still not carried" $r
  # INVERTED ON 2026-12-26. This case used to require the ledger to be ABSENT, on the grounds that
  # the carrier gave it its own copy. The carrier was never installed, so absence meant no copy
  # anywhere. The case now requires the ledger to be PRESENT, and it is the case that will fail if
  # somebody reinstates the exclusion without installing the carrier.
  if grep -qx "data/state/erasure/ledger.jsonl" "$root/w/listing"; then r=1; else r=0; fi
  check "the erasure ledger is an ARCHIVE MEMBER at data/state/erasure/ledger.jsonl" $r
  grep -qx "data/state/erasure/nested/old-ledger.jsonl" "$root/w/listing" && r=1 || r=0
  check "a ledger file one level down keeps its PATH in the archive" $r
  if grep -qx "data/state/erasure/a/ledger.jsonl" "$root/w/listing" && grep -qx "data/state/erasure/b/ledger.jsonl" "$root/w/listing"; then r=1; else r=0; fi
  check "two files with the same basename in different subdirectories BOTH survive" $r
  if grep -qx "data/state/erasure/ledger.jsonl.tmp" "$root/w/listing"; then r=0; else r=1; fi
  check "a *.tmp under erasure is dropped, which is the behaviour the comment names" $r
  # The two records beside the ledger, decided 2027-01-02: carried by the archive, never written back
  # by a restore. Asserted by name, because the staging tars the directory and a future --exclude
  # could drop them without touching a line that mentions them.
  if grep -qx "data/state/erasure/audit.jsonl" "$root/w/listing"; then r=1; else r=0; fi
  check "the erasure AUDIT log is an ARCHIVE MEMBER at data/state/erasure/audit.jsonl" $r
  if grep -qx "data/state/erasure/escalations.jsonl" "$root/w/listing"; then r=1; else r=0; fi
  check "the erasure ESCALATIONS file is an ARCHIVE MEMBER at data/state/erasure/escalations.jsonl" $r
  # THE SQLITE EXCLUSION, MEASURED. It is excluded from the tar because it is snapshotted through the
  # sqlite backup API further down, and the snapshot lands under the SAME NAME - so a restore reader
  # gets a consistent database at the path they expect, not a differently named file they must know
  # about. Both halves are asserted: the member exists, and what comes out of the archive opens and
  # still holds its rows.
  if grep -qx "data/state/proof.sqlite3" "$root/w/listing"; then r=1; else r=0; fi
  check "a sqlite database is carried, under its own name, as a snapshot" $r
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/w/outside.key" -in "$wenc" > "$root/w/plain.tar" 2>/dev/null || true
  tar -xOf "$root/w/plain.tar" data/state/proof.sqlite3 > "$root/w/proof.out" 2>/dev/null || true
  if python3 - "$root/w/proof.out" <<'PYDB'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
assert c.execute("select count(*) from t").fetchone()[0] == 2
assert c.execute("pragma integrity_check").fetchone()[0] == "ok"
PYDB
  then r=1; else r=0; fi
  check "the sqlite member extracted from the archive opens, integrity ok, rows intact" $r
  wman=$(manifest_of "$root/w/backups" "$root/w/outside.key")
  echo "$wman" | grep -qx "state.profile_grants=present" && r=1 || r=0
  check "the manifest says the grants store was present" $r
  echo "$wman" | grep -Fqx "state.excluded=pw_fails.json,*.tmp,*.sqlite3,*.db" && r=1 || r=0
  check "the manifest names every exclusion" $r

  echo "case V: the manifest says absent when no member has ever saved a setting"
  mkdir -p "$root/v/data/state" "$root/v/data/media"
  cp "$root/a/data/state/data_db.json" "$root/v/data/state/data_db.json"
  echo z > "$root/v/data/media/r.jpg"
  printf 'KEY' > "$root/v/outside.key"
  out=$(DATA="$root/v/data" DEST="$root/v/backups" WORKROOT="$root/v" ENC_KEY_FILE="$root/v/outside.key" "$SELF" 2>&1); rc=$?
  vman=$(manifest_of "$root/v/backups" "$root/v/outside.key")
  [ $rc -eq 0 ] && echo "$vman" | grep -qx "state.profile_grants=absent" && r=1 || r=0
  check "with no grants file the manifest says absent, not nothing" $r

  echo "case U: the drop guard fires instead of shipping a smaller archive"
  mkdir -p "$root/u/data/state" "$root/u/data/media"
  cp "$root/a/data/state/data_db.json" "$root/u/data/state/data_db.json"
  printf '{"x":1}\n' > "$root/u/data/state/somebody_elses_file.json"
  echo z > "$root/u/data/media/s.jpg"
  printf 'KEY' > "$root/u/outside.key"
  # The hook removes one file from the STAGED copy after staging, which is what a bad exclusion list
  # would do silently. The run must fail and name the file, and must leave no archive behind.
  out=$(MV_BACKUP_SELFTEST_DROP=somebody_elses_file.json DATA="$root/u/data" DEST="$root/u/backups" WORKROOT="$root/u" ENC_KEY_FILE="$root/u/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "would have been dropped: somebody_elses_file.json" && r=1 || r=0
  check "a dropped state entry fails the run and is named" $r
  uenc=$(find "$root/u/backups" -name '*.enc' 2>/dev/null | wc -l)
  [ "$uenc" -eq 0 ] && r=1 || r=0
  check "the refusal leaves no archive behind" $r

  echo "case AA: a symlink under the erasure directory refuses the run"
  mkdir -p "$root/aa/data/state/erasure" "$root/aa/data/media"
  cp "$root/a/data/state/data_db.json" "$root/aa/data/state/data_db.json"
  printf '{"ledger":1}\n' > "$root/aa/data/state/erasure/ledger.jsonl"
  ln -s ledger.jsonl "$root/aa/data/state/erasure/ledger-link.jsonl"
  echo z > "$root/aa/data/media/x.jpg"
  printf 'KEY' > "$root/aa/outside.key"
  out=$(DATA="$root/aa/data" DEST="$root/aa/backups" WORKROOT="$root/aa" ENC_KEY_FILE="$root/aa/outside.key" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "a symlink exists under" && r=1 || r=0
  check "a symlinked ledger refuses the backup and says why" $r
  aenc=$(find "$root/aa/backups" -name '*.enc' 2>/dev/null | wc -l)
  [ "$aenc" -eq 0 ] && r=1 || r=0
  check "the symlink refusal leaves no archive behind" $r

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
    # THE STATE DIRECTORY IS TAKEN WHOLE AND RECURSIVELY. DO NOT REPLACE THIS WITH A LIST OF NAMES.
    # The code creates state files at runtime: profile_grants.json is created the first time any member
    # saves a birth-visibility setting, with profile_grants_log.jsonl beside it, and the settings inside
    # it are every member's per-viewer privacy choice. A list written today cannot know about a file the
    # code has not created yet, and a file missing from a named list is invisible while a file missing
    # from a directory is not. This version copies the directory, so a file that appears tomorrow is
    # carried tomorrow. The previous version copied only top-level files (-maxdepth 1 -type f), which
    # would have dropped anything the code put one level down, silently and for the same reason.
    #
    # Excluded here, by name, each with its reason. The guard immediately below is the authority on this
    # list: if the two ever disagree, the run fails instead of shipping a smaller archive.
    #   *.sqlite3, *.db   snapshotted through the sqlite backup API further down, not copied raw
    #   pw_fails.json     login-throttle state: member phone numbers beside the client address that
    #                     tried each one. No rebuild value, and this archive is the one place it would
    #                     sit in clear.
    #   *.tmp             half-written scratch copies
    #   (nothing else)    the erasure ledger IS carried here, deliberately, since 2026-12-26, and it
    #                     is the ONLY copy - not a redundant one to be tidied away later.
    #                     What it used to say: erasure/ was excluded because mv-erasure-ledger-carry.sh
    #                     gave it "its own encrypted off-box copy with a hash chain". Check that claim
    #                     before trusting it again. The script lives on branch
    #                     feat/backup-carries-alert-record (deploy/host/mv-erasure-ledger-carry.sh), is
    #                     NOT on main, NOT installed on the box, and nothing has ever produced
    #                     erasure-*.tar.gz.enc. Worse, it has no transport even where it does run: it
    #                     writes to /home/ubuntu/erasure-carry, on the same disk, with no rclone, no
    #                     Drive call, no destination and no retry, and its own last line says the object
    #                     must be copied back by hand before a rebuild. A successful carry there moves
    #                     the ledger from one path on the dying disk to another path on the same dying
    #                     disk.
    #                     So: the ledger was in NO copy at all, a restore lost the record of every
    #                     erasure after the backup point - the one record that stops erased data coming
    #                     back - and this archive is now the primary protection. The exclusion may
    #                     return only when something moves the ledger OFF the box and that has been
    #                     verified, and the comment then names where the copy lives and what proves it.
    # WHAT INCLUDING IT OBLIGES, and it is not free: A RESTORE MUST NOT REPLACE THE LEDGER WITH THE
    # ARCHIVE'S COPY. The union is the only safe direction. An erasure ledger is additive; re-applying
    # an erasure deletes data we might have been allowed to keep, while un-applying one keeps data we
    # were obligated to delete and brings the member back with every check green. So a restore merges
    # the archive's ledger with the box's by stamp, deduplicates by line, and re-verifies the chain
    # from GENESIS over the merged result before anything is served - a merged chain that does not
    # verify is a refusal, not a warning, because tamper evidence that covers one file at a time is
    # not tamper evidence. A member erased and later re-registered is re-erased by the union, which is
    # the safe side, and the runbook must say so in one sentence. That work is owed now that this
    # archive carries the ledger.
    # TWO DECISIONS THE TAR WOULD OTHERWISE MAKE SILENTLY, and both were found by running the staging
    # on a scratch tree rather than by reading it:
    #   A SYMLINK UNDER erasure/ REFUSES THE RUN. tar stores a link, not its target, so the archive
    #   would carry a ledger member that cannot be read while every listing still showed it present.
    #   Refusing is the only behaviour that cannot be mistaken for a complete backup. The ledger must
    #   be a regular file. This is checked for erasure/ only: a symlink elsewhere in state is stored
    #   as a link, which is this script's behaviour before and after this change.
    #   A *.tmp UNDER erasure/ IS DROPPED, deliberately, by the *.tmp exclusion above. A .tmp is a
    #   write that has not been renamed into place, so it is not a committed record, and carrying a
    #   torn line would put a record into the archive that the chain verification must then reject.
    #   Named here because an unnamed drop is exactly how the erasure exclusion this comment replaced
    #   began.
    # THE OTHER TWO RECORDS IN THAT DIRECTORY TRAVEL WITH IT, decided 2027-01-02, and for the same
    # reason the ledger does: <state root>/erasure/audit.jsonl is the erasure audit line and
    # escalations.jsonl records an erasure that was outstanding too long. Neither is written back by
    # a restore - the escalation exists precisely so a restore cannot bury it - and neither may be
    # lost with a dead box, which is what "not archived" would mean for them. The staging above
    # carries them without a rule of their own because it tars the whole directory; this note is here
    # so that a future exclusion cannot drop them quietly, and case W asserts both by name.
    #   A READER OF A RESTORED ARCHIVE MUST DROP A FINAL LINE THAT DOES NOT PARSE. Both are appended
    #   with one write and an fsync per line, so an archive taken mid-append can end on a torn line.
    #   Dropping it loses nothing that was ever committed; keeping it puts half a record into the
    #   record. (There is no hash chain over either file - only ledger.jsonl is replayed, and it is
    #   read line by line - so nothing else rejects a torn line for you.)
    if [ -d "$DATA/state/erasure" ]; then
      erasure_links=$(find "$DATA/state/erasure" -type l 2>/dev/null | head -3 | tr '\n' ' ')
      [ -z "$erasure_links" ] || fail "refusing to back up: a symlink exists under $DATA/state/erasure ($erasure_links); tar would carry the link and not the ledger, and the archive would look complete. Make the ledger a regular file."
    fi
    ( cd "$DATA/state" && tar -cf - \
        --exclude='*.sqlite3' --exclude='*.db' \
        --exclude='pw_fails.json' --exclude='*.tmp' \
        . ) | tar -xf - -C "$WORK/data/state"
  else
    cp -a "$DATA/$d/." "$WORK/data/$d/"
  fi
done

# Self-test hook, and it can only ever cause a REFUSAL, never a silent pass: it removes one named file
# from the staged copy so case U can prove the drop guard fires. Empty in every real run.
if [ -n "${MV_BACKUP_SELFTEST_DROP:-}" ]; then
  rm -f "$WORK/data/state/$MV_BACKUP_SELFTEST_DROP"
fi

# ---- nothing may be dropped without being named ----
# Every entry in the live state dir must be either in the staged copy or match an exclusion above.
# This is the assertion that makes the fix durable rather than a one-off: a state file the code creates
# later is carried automatically, and a future exclusion cannot be silent, because the run fails naming
# what it would have dropped. It covers subdirectories as well as files.
state_missing=$(python3 - "$DATA/state" "$WORK/data/state" <<'PY'
import os, sys
live, staged = sys.argv[1], sys.argv[2]
EXCL_NAMES = {"pw_fails.json"}
EXCL_SUFFIX = (".tmp", ".sqlite3", ".db")
EXCL_DIRS = set()  # the erasure ledger is carried since 2026-12-26 and is the only copy; see the staging comment

def excluded(rel, is_dir):
    base = os.path.basename(rel)
    if is_dir:
        return base in EXCL_DIRS
    return base in EXCL_NAMES or base.endswith(EXCL_SUFFIX)

missing = []
for root, dirs, files in os.walk(live):
    rel_root = os.path.relpath(root, live)
    keep = []
    for d in sorted(dirs):
        rel = d if rel_root == "." else os.path.join(rel_root, d)
        if excluded(rel, True):
            continue
        keep.append(d)
        if not os.path.isdir(os.path.join(staged, rel)):
            missing.append(rel + "/")
    dirs[:] = keep
    for f in sorted(files):
        rel = f if rel_root == "." else os.path.join(rel_root, f)
        if excluded(rel, False):
            continue
        if not os.path.exists(os.path.join(staged, rel)):
            missing.append(rel)
for m in missing:
    print(m)
sys.exit(1 if missing else 0)
PY
) || true
if [ -n "$state_missing" ]; then
  printf '%s\n' "$state_missing" | sed 's/^/  would have been dropped: /' >&2
  fail "refusing to ship a backup that dropped state entries: each one listed above is in the live state dir, is not in the archive, and is not in the named exclusion list in this script. Add it to the archive, or add it to the exclusion list with its reason."
fi

# Never staged: the login-throttle state (pw_fails.json) records member phone numbers beside
# the client address that tried each one, and a *.tmp file is a half-written scratch copy.
# Neither has any rebuild value, and the archive is the one place they would sit in clear.
# Named rather than a broad pattern, and proved by the self-test case that asserts both are
# absent from a real archive while everything else in those directories still ships.
find "$WORK/data" -type f \( -name 'pw_fails.json' -o -name '*.tmp' \) -delete

# ---- operating machinery: the scripts and units that actually run this box.
# data/ is the application and env/ is its runtime configuration, but the machinery that starts,
# flips, verifies, rotates and restores it lives in /home/ubuntu/bin, /usr/local/bin and
# /etc/systemd/system, and exists in no repository. A restore that returns the application without
# it returns a service nobody can operate. The paths are variables so the self-test can prove the
# copy hermetically rather than by looking at the live host.
HOST_BIN="${HOST_BIN:-/home/ubuntu/bin}"
HOST_LOCALBIN="${HOST_LOCALBIN:-/usr/local/bin}"
HOST_UNITS="${HOST_UNITS:-/etc/systemd/system}"
mkdir -p "$WORK/host/bin" "$WORK/host/localbin" "$WORK/host/systemd"
host_scripts=0
if [ -d "$HOST_BIN" ]; then
  while IFS= read -r -d '' f; do
    # Named junk, skipped on purpose: a stale .bak beside the live script invites a restorer to
    # put the wrong copy back. Everything else in that directory ships, including mv-backup.sh.
    case "$(basename "$f")" in
      *.bak|*.bak[0-9]*|*.bak-*|*.orig|*.new|*.new.*) continue ;;
    esac
    cp -a "$f" "$WORK/host/bin/" || fail "could not copy $f"
    host_scripts=$((host_scripts+1))
  done < <(find "$HOST_BIN" -maxdepth 1 -type f -print0)
fi
if [ -f "$HOST_LOCALBIN/mv-log-rotate.sh" ]; then
  cp -a "$HOST_LOCALBIN/mv-log-rotate.sh" "$WORK/host/localbin/" || fail "could not copy $HOST_LOCALBIN/mv-log-rotate.sh"
  host_scripts=$((host_scripts+1))
fi
host_units=0
for u in "$HOST_UNITS"/mv-*.service "$HOST_UNITS"/mv-*.timer "$HOST_UNITS"/pm2-*.service; do
  [ -f "$u" ] || continue
  cp -a "$u" "$WORK/host/systemd/" || fail "could not copy $u"
  host_units=$((host_units+1))
done
# Drop-ins carry the real settings (retention override, on-failure alert, the yield-to-live caps),
# so a unit file without its .d directory would restore a different behaviour than the one running.
for d in "$HOST_UNITS"/mv-*.service.d "$HOST_UNITS"/pm2-*.service.d; do
  [ -d "$d" ] || continue
  cp -a "$d" "$WORK/host/systemd/" || fail "could not copy $d"
done
echo "host: $host_scripts script(s), $host_units unit file(s), drop-ins included"
[ "$host_scripts" -gt 0 ] || fail "refusing to ship a backup with no operating machinery: nothing readable in $HOST_BIN"
chmod -R go-rwx "$WORK/host"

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

# Ecosystem files: BOTH naming conventions, the same live-release rule applied to each.
#
# WHY BOTH, AND WHY THIS WAS A HOLE RATHER THAN A PREFERENCE. mv-eco.py writes
# eco-<role>-<sha8>.json, and mv-flip.sh takes four of those paths as positional arguments and reads
# apps[0].cwd out of two of them. This block used to glob ecosystem-*.json only, and to ship a file
# only when the token after its last dash was a running release id. The two rules never met: every
# eco-<role>-<sha8>.json was invisible to the glob, and every ecosystem-*.json on the box belongs to
# an older colour and was skipped as stale. So the archive recorded env.ecosystem_files=0 and a
# restore produced a database and an app that could not be started - the flip refuses without an eco.
# Both patterns ship now, the trailing-token rule is applied identically to both, and every skip says
# WHY, because the old line read the same whether a file was stale or nothing matched at all.
# ---- ecosystem selection begin (test-ecosystem-shipped.sh runs this exact text) ----
eco_index="$WORK/.ecosystem-index"
: > "$eco_index"
export MV_ECO_PATTERNS="eco-*.json,ecosystem-*.json"
eco_found=0; eco_shipped=0; eco_skipped=0
shopt -s nullglob
for f in "$LIVE_ROOT"/eco-*.json "$LIVE_ROOT"/ecosystem-*.json; do
  base=$(basename "$f")
  eco_found=$((eco_found+1))
  # role and sha are parsed here, from the name, and recorded in the manifest, so the restore path
  # never re-derives a role from a filename it might read differently.
  case "$base" in
    eco-*-*.json)      rest=${base#eco-}; rest=${rest%.json}; eco_role=${rest%-*}; eco_sha=${rest##*-} ;;
    ecosystem-*.json)  rest=${base#ecosystem-}; rest=${rest%.json}
                       case "$rest" in
                         *-*) eco_role=${rest%-*}; eco_sha=${rest##*-} ;;
                         *)   eco_role=ecosystem; eco_sha=$rest ;;
                       esac ;;
    *) eco_role=unknown; eco_sha="" ;;
  esac
  if [ -z "$live_ids" ]; then
    eco_skipped=$((eco_skipped+1))
    echo "skipped ecosystem file: $base (reason: no running release could be determined, so no ecosystem file is trusted)"
  elif [ -n "$eco_sha" ] && printf '%s\n' $live_ids | grep -qx -- "$eco_sha"; then
    cp -a "$f" "$WORK/env/" || fail "could not copy $f"
    eco_shipped=$((eco_shipped+1))
    printf '%s\t%s\t%s\n' "$base" "$eco_role" "$eco_sha" >> "$eco_index"
    echo "shipped ecosystem file: $base (role=$eco_role sha=$eco_sha, release is running)"
  else
    eco_skipped=$((eco_skipped+1))
    echo "skipped stale ecosystem file: $base (reason: release ${eco_sha:-<unparsed>} is not running; running are: ${live_ids:-none})"
  fi
done
shopt -u nullglob
export MV_ECO_FOUND="$eco_found" MV_ECO_SHIPPED="$eco_shipped" MV_ECO_SKIPPED="$eco_skipped"
echo "env: ecosystem candidates=$eco_found shipped=$eco_shipped skipped=$eco_skipped patterns=$MV_ECO_PATTERNS"
if [ "$eco_found" -eq 0 ]; then
  echo "WARNING: nothing matched either ecosystem pattern ($MV_ECO_PATTERNS) under $LIVE_ROOT; a restore of this archive would have no ecosystem, and mv-flip.sh cannot start a colour without one"
elif [ "$eco_shipped" -eq 0 ]; then
  echo "WARNING: ecosystem candidates were found but none belongs to a running release ($live_ids); a restore of this archive would have no ecosystem for the colour that is actually serving"
fi
# ---- ecosystem selection end ----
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
# Ecosystem: the count AND the patterns searched, so a zero says which glob returned nothing instead
# of reading as a finding. Role and sha come from the index the shell wrote, parsed once, in one place.
_eco_index = os.path.join(work, ".ecosystem-index")
_eco_rows = []
try:
    with open(_eco_index) as _fh:
        for _line in _fh:
            _p = _line.rstrip("\n").split("\t")
            if len(_p) == 3 and _p[0]:
                _eco_rows.append(_p)
except Exception:
    _eco_rows = []
lines.append("env.ecosystem_files=" + str(len(_eco_rows)))
lines.append("env.ecosystem_patterns=" + os.environ.get("MV_ECO_PATTERNS", "unknown"))
lines.append("env.ecosystem_found=" + os.environ.get("MV_ECO_FOUND", "unknown"))
lines.append("env.ecosystem_skipped=" + os.environ.get("MV_ECO_SKIPPED", "unknown"))
for _base, _role, _sha in _eco_rows:
    lines.append("env.eco=" + _role + ":" + _sha + ":" + _base)
lines.append("env.files=" + ",".join(env_names))
lines.append("env.launcher=" + ("present" if "run-api.sh" in env_names else "missing"))
lines.append("env.pm2_dump=" + ("present" if "dump.pm2" in env_names else "missing"))
lines.append(f"media_files={n}")
lines.append(f"media_bytes={total}")
# The state directory, recorded so a restore can tell "the settings were not there" from "the settings
# were lost". profile_grants.json holds every member's per-viewer birth-visibility mode and grant; an
# archive that does not say whether it was present cannot be restored safely, because the default mode
# is public and a silent default discloses what a member chose to withhold.
_st = os.path.join(work, "data", "state")
def _has(name):
    return os.path.exists(os.path.join(_st, name))
lines.append("state.profile_grants=" + ("present" if _has("profile_grants.json") else "absent"))
# The hash, so a restore can prove the bytes it read are the bytes that were backed up rather than a
# store that parses but says something else.
_gp = os.path.join(_st, "profile_grants.json")
if os.path.exists(_gp):
    with open(_gp, "rb") as _fh:
        lines.append("state.profile_grants_sha256=" + hashlib.sha256(_fh.read()).hexdigest())
lines.append("state.profile_grants_log=" + ("present" if _has("profile_grants_log.jsonl") else "absent"))
_sf = _sd = 0
for _root, _dirs, _files in os.walk(_st):
    _sf += len(_files)
    _sd += len(_dirs)
lines.append(f"state.files={_sf}")
lines.append(f"state.dirs={_sd}")
lines.append("state.excluded=pw_fails.json,*.tmp,*.sqlite3,*.db")
lines.append("state.erasure=carried: it is IN this archive and is the only copy; the off-box carrier (branch feat/backup-carries-alert-record) is not installed and has no transport off the box")
try:
    jl = json.load(open(os.path.join(work, "env", "pm2-jlist.json")))
    for app in jl:
        lines.append(f"pm2.{app['name']}={app['pm2_env'].get('status')}:{app['pm2_env'].get('pm_cwd')}")
except Exception:
    pass
with open(os.path.join(work, "MANIFEST.txt"), "w") as fh:
    fh.write("\n".join(lines) + "\n")
# The index is an input to the manifest, not a thing to ship or to checksum.
try:
    os.remove(_eco_index)
except Exception:
    pass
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
archive_members=(data env host MANIFEST.txt)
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

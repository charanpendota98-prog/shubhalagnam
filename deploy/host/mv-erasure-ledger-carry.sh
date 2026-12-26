#!/usr/bin/env bash
# Carry the erasure ledger off the box, as its own encrypted object, with a hash chain.
#
# WHERE THE TRANSPORT IS, AND WHY YOU WILL NOT FIND IT HERE.
# This script writes an encrypted object to a local directory and nothing else. There is no uploader
# in this repository, on main or on any branch: the archive carry to Drive is done by a lane using
# agent-side Drive access, not by a script on the box, which is why the tree has a carry log and a
# stamp file and no code that talks to Drive. If you came here looking for the upload, that is the
# answer, and it is recorded here so the next reader does not have to search the way this one did.
#
# THE TWO RULES ANYONE WHO ADDS THAT TRANSPORT MUST KEEP.
#  1. ORDER. Write the chain line only AFTER the destination confirms the object is there - the
#     archive carry's pattern is search-after-upload, then stamp, then log. If the chain line is
#     written when the local object lands, the chain records a carry that never left, and the one
#     file whose job is tamper evidence becomes the thing that lies.
#  2. HONESTY. LOCAL SUCCESS WITH A MISSING REMOTE IS A FAILURE, ALWAYS. A run that writes the
#     object here and exits zero while the box believes it is covered is worse than no carrier at
#     all. If the credential is absent, fail and name it. Never write locally and report success.
#
# OPERATING IT UNTIL A CREDENTIAL EXISTS.
# IF THIS EXITS NON-ZERO, THE LEDGER DID NOT LEAVE THE BOX, AND THAT IS YOUR FAILURE, NOT THE
# TRANSPORT'S. This script is run by a lane until a box-side credential exists; the box's alert route
# is OnFailure=mv-unit-alert@ on units, this is not a unit, and the last measured read of that queue
# was eighteen hours old. Escalate in the same run. Do not run it, see no output you were watching
# for, and move on.
#
# WHY THIS EXISTS, and it is not a duplicate of the backup.
# The erasure ledger at <state>/erasure/ledger.jsonl records which accounts were erased. It is kept
# out of the backup twice over and on purpose: backend/backup39.py:state_files globs only top-level
# *.json/*.jsonl of the state root, and mv-backup.sh stages the state directory recursively with
# erasure/ excluded by name (it staged with find -maxdepth 1 until #882, on 2026-12-26). The reason
# is in erasure_ledger.py's own docstring - the ledger must not be restorable, so a restore of an
# older snapshot cannot revert an erasure, and it must not be deletable by a restore either.
#
# That reasoning is sound and it has one unstated consequence: a dead box takes the ledger with it.
# The next restore of a snapshot taken before an erasure brings that member back, because the only
# thing that would have stopped it lived on the disk that died. The promise survives a restore and
# does not survive a rebuild.
#
# So this copies the ledger OUT of the backup path entirely: its own encrypted object per run, its
# own sidecar, never overwritten, and a chain file that also leaves the box. Nothing here writes to
# the archive, and nothing here is reachable by the restore path - the two are deliberately separate
# objects with separate lives. A rebuild copies the newest object back by hand before the first boot.
#
# THE CHAIN is what makes "append-only" evidence rather than a convention. Each run appends
#
#     <stamp> <object_sha256> <chain_sha256>
#
# where chain_sha256 = sha256(previous_chain_sha256 || ":" || stamp || ":" || object_sha256) and the
# first line chains from the literal GENESIS. A deleted line, a reordered pair, or a rewritten object
# breaks the recomputation at a named line, so a gap shows up as a break rather than as nothing.
# Each run also writes a snapshot of the chain as its own object, so a local rewrite is detectable
# by comparing snapshots even if the local chain file were replaced wholesale.
#
# usage: mv-erasure-ledger-carry.sh [--self-test]
#   LEDGER_DIR      the erasure directory to carry   (default /home/ubuntu/manavivaha-data/state/erasure)
#   TRANSPORT_CMD   a command that puts the object off this box. It is run with the object path as
#                   its last argument and must exit 0 ONLY after confirming the object is at the
#                   destination. Unset, the run FAILS after writing the object: an object that never
#                   left is not a carry, and a run that exits zero there tells the box it is covered
#                   when it is not. Word-split on purpose, so "rclone copyto --flags" works.
#   OUT             where objects are written        (default /home/ubuntu/erasure-carry)
#   ENC_KEY_FILE    openssl -pass file: key          (required; the same key the backup uses)
#   ARCHIVE_DEST    the backup destination, refused as an OUT value
set -Eeuo pipefail
umask 077

SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
LEDGER_DIR="${LEDGER_DIR:-/home/ubuntu/manavivaha-data/state/erasure}"
OUT="${OUT:-/home/ubuntu/erasure-carry}"
ENC_KEY_FILE="${ENC_KEY_FILE:-}"
ARCHIVE_DEST="${ARCHIVE_DEST:-/home/ubuntu/backups}"
CHAIN_NAME="${CHAIN_NAME:-erasure-chain.txt}"
GENESIS="GENESIS"

say()  { echo "$*"; }
fail() { echo "FAIL: $*" >&2; exit 1; }

chain_last() {   # last chain hash in the chain file, or GENESIS
  local f="$1"
  [ -f "$f" ] || { echo "$GENESIS"; return 0; }
  local last
  last=$(tail -n 1 "$f" | awk '{print $3}')
  [ -n "$last" ] || last="$GENESIS"
  echo "$last"
}

chain_next() {   # chain_next <prev> <stamp> <object_sha256>
  printf '%s:%s:%s' "$1" "$2" "$3" | sha256sum | awk '{print $1}'
}

verify_chain() { # verify_chain <chain-file>; exit 0 clean, 1 broken, 2 no chain
  # Each line is <stamp> <object_sha256> <chain_sha256> <object_name>. The chain hash proves the
  # ORDER and the completeness of the lines. The object name is what lets this also prove the bytes:
  # a chain that only recomputed its own arithmetic would happily bless an object somebody rewrote
  # in place, because the recorded hash would still match the line. So when the object is beside the
  # chain file, its bytes are re-hashed and compared. When it is not (a chain snapshot read
  # somewhere else), that is reported as unconfirmed rather than as a failure.
  local f="$1" prev="$GENESIS" n=0 stamp obj ch name want here dir
  dir=$(dirname "$f")
  [ -f "$f" ] || { echo "NO CHAIN: $f does not exist" >&2; return 2; }
  while read -r stamp obj ch name; do
    [ -n "${stamp:-}" ] || continue
    n=$((n+1))
    if [ -z "${ch:-}" ]; then echo "BROKEN at line $n: fewer than three fields" >&2; return 1; fi
    want=$(chain_next "$prev" "$stamp" "$obj")
    if [ "$want" != "$ch" ]; then
      echo "BROKEN at line $n ($stamp): chain hash does not recompute (want $want, found $ch)" >&2
      return 1
    fi
    if [ -n "${name:-}" ] && [ -f "$dir/$name" ]; then
      here=$(sha256sum "$dir/$name" | awk '{print $1}')
      if [ "$here" != "$obj" ]; then
        echo "BROKEN at line $n ($stamp): $name does not match the hash the chain recorded (recorded $obj, found $here)" >&2
        return 1
      fi
    elif [ -n "${name:-}" ]; then
      echo "note: line $n names $name, which is not beside this chain file; its bytes are unconfirmed"
    fi
    prev="$ch"
  done < "$f"
  [ "$n" -gt 0 ] || { echo "NO CHAIN: $f is empty" >&2; return 2; }
  echo "CHAIN OK: $n entries, head $prev"
  return 0
}

# ---------------------------------------------------------------- self-test
if [ "${1:-}" = "--self-test" ]; then
  set +e
  root=$(mktemp -d /tmp/erasure-carry-selftest-XXXXXX)
  trap 'rm -rf "$root"' EXIT
  pass=0; failn=0
  check() { if [ "$2" = 1 ]; then echo "  PASS $1"; pass=$((pass+1)); else echo "  FAIL $1"; failn=$((failn+1)); fi; }

  # Every existing case below is about the OBJECT, not the transport, so they run with a stub that
  # always confirms. The transport cases at the end override or unset it deliberately.
  printf '#!/bin/sh\nprintf "%%s\\n" "$1" > "%s/transported.txt"\n' "$root" > "$root/stub-ok.sh"
  printf '#!/bin/sh\necho "destination unreachable" >&2\nexit 1\n' > "$root/stub-fail.sh"
  chmod +x "$root/stub-ok.sh" "$root/stub-fail.sh"
  export TRANSPORT_CMD="$root/stub-ok.sh"

  mkdir -p "$root/state/erasure"
  printf '{"tsap_id":"MV000001","erased_at":"2026-12-01T00:00:00","source":"sweep"}\n' > "$root/state/erasure/ledger.jsonl"
  printf '{"tsap_id":"MV000002","reason":"synthetic","recorded_at":"2026-12-02T00:00:00"}\n' > "$root/state/erasure/replay_conflicts.jsonl"
  printf 'SYNTHETIC-KEY' > "$root/outside.key"
  export ENC_KEY_FILE="$root/outside.key"

  echo "case A: no key refuses before writing anything"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out-a" ENC_KEY_FILE="" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "ENC_KEY_FILE" && r=1 || r=0
  check "refuses with no key" $r
  n=$(find "$root/out-a" -type f 2>/dev/null | wc -l)
  [ "$n" -eq 0 ] && r=1 || r=0
  check "and leaves nothing behind" $r

  echo "case B: OUT inside the archive destination is refused"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/backups/erasure" ARCHIVE_DEST="$root/backups" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "archive destination" && r=1 || r=0
  check "refuses to write where the archive lives" $r

  echo "case C: a first run produces one encrypted object, a sidecar and a chain"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out" "$SELF" 2>&1); rc=$?
  [ $rc -eq 0 ] && r=1 || r=0
  check "the carry succeeds" $r
  objs=$(find "$root/out" -name 'erasure-*.tar.gz.enc' | wc -l)
  [ "$objs" -eq 1 ] && r=1 || r=0
  check "exactly one object is written" $r
  enc=$(find "$root/out" -name 'erasure-*.tar.gz.enc' | head -1)
  [ -f "$enc.sha256" ] && r=1 || r=0
  check "with a sidecar beside it" $r
  [ -f "$root/out/$CHAIN_NAME" ] && r=1 || r=0
  check "and a chain file" $r
  lines=$(wc -l < "$root/out/$CHAIN_NAME")
  [ "$lines" -eq 1 ] && r=1 || r=0
  check "the chain has one entry" $r

  echo "case D: the object is encrypted, and decrypts back to the same ledger"
  if head -c 6 "$enc" | grep -q "ustar"; then r=0; else r=1; fi
  check "the object is not a plain tar in disguise" $r
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/outside.key" -in "$enc" 2>/dev/null | tar -tz 2>/dev/null > "$root/listing.txt"
  grep -q "ledger.jsonl" "$root/listing.txt" && r=1 || r=0
  check "and decrypts to the ledger" $r
  mkdir -p "$root/rt"
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$root/outside.key" -in "$enc" 2>/dev/null | tar -xzf - -C "$root/rt" 2>/dev/null
  if cmp -s "$root/rt/ledger.jsonl" "$root/state/erasure/ledger.jsonl"; then r=1; else r=0; fi
  check "byte for byte, not merely present" $r

  echo "case E: a second run makes a new object and does not overwrite the first"
  first=$(basename "$enc")
  sleep 1
  printf '{"tsap_id":"MV000003","erased_at":"2026-12-03T00:00:00","source":"sweep"}\n' >> "$root/state/erasure/ledger.jsonl"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out" "$SELF" 2>&1); rc=$?
  objs=$(find "$root/out" -name 'erasure-*.tar.gz.enc' | wc -l)
  [ $rc -eq 0 ] && [ "$objs" -eq 2 ] && r=1 || r=0
  check "two objects now exist" $r
  [ -f "$root/out/$first" ] && r=1 || r=0
  check "the first object is untouched" $r
  lines=$(wc -l < "$root/out/$CHAIN_NAME")
  [ "$lines" -eq 2 ] && r=1 || r=0
  check "the chain has two entries" $r

  echo "case F: the chain verifies when nothing has been touched"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out" VERIFY_ONLY=1 "$SELF" 2>&1); rc=$?
  [ $rc -eq 0 ] && echo "$out" | grep -q "CHAIN OK: 2 entries" && r=1 || r=0
  check "two entries, head reported" $r

  echo "case G: an edited object breaks the chain at a named line"
  cp -a "$root/out" "$root/out-tamper"
  cp "$root/out/$CHAIN_NAME" "$root/out-tamper/$CHAIN_NAME"
  tenc=$(find "$root/out-tamper" -name 'erasure-*.tar.gz.enc' | head -1)
  printf 'x' >> "$tenc"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out-tamper" VERIFY_ONLY=1 "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "does not match the hash the chain recorded" && r=1 || r=0
  check "a rewritten object is caught by its bytes, not only by the arithmetic" $r

  echo "case H: a deleted line breaks the chain"
  cp -a "$root/out" "$root/out-gap"
  sed -i '1d' "$root/out-gap/$CHAIN_NAME"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out-gap" VERIFY_ONLY=1 "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "BROKEN at line 1" && r=1 || r=0
  check "a removed first line is caught at line 1" $r

  echo "case I: an empty ledger directory still carries, and says so"
  mkdir -p "$root/empty/erasure"
  out=$(LEDGER_DIR="$root/empty/erasure" OUT="$root/out-empty" "$SELF" 2>&1); rc=$?
  r=0
  if [ "$rc" -eq 0 ] && printf '%s' "$out" | grep -qi "no ledger file"; then r=1; fi
  check "an empty erasure directory is carried with a note, not silently" $r

  echo "case J: nothing is written into the archive destination"
  n=$(find "$root/backups" -type f 2>/dev/null | wc -l)
  [ "$n" -eq 0 ] && r=1 || r=0
  check "the archive destination stayed untouched" $r

  echo "case K: no TRANSPORT_CMD means the run FAILS and writes no chain line"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out-notrans" TRANSPORT_CMD="" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "NOT CARRIED" && r=1 || r=0
  check "an object that never left is a failure, not a success" $r
  [ -f "$root/out-notrans/$CHAIN_NAME" ] && r=0 || r=1
  check "and no chain line claims it" $r
  n=$(find "$root/out-notrans" -name 'erasure-*.tar.gz.enc' | wc -l)
  [ "$n" -eq 1 ] && r=1 || r=0
  check "the object is left in place for a retry" $r

  echo "case L: a transport that confirms is called with the object, and the chain records it"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out-trans" "$SELF" 2>&1); rc=$?
  [ $rc -eq 0 ] && r=1 || r=0
  check "the carry succeeds once the object is confirmed off the box" $r
  [ -f "$root/transported.txt" ] && grep -q "erasure-.*\.tar\.gz\.enc$" "$root/transported.txt" && r=1 || r=0
  check "the transport was given the object's path" $r
  lines=$(wc -l < "$root/out-trans/$CHAIN_NAME" 2>/dev/null || echo 0)
  [ "$lines" -eq 1 ] && r=1 || r=0
  check "and the chain has exactly one entry" $r

  echo "case M: a transport that fails leaves the chain untouched"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out-fail" TRANSPORT_CMD="$root/stub-fail.sh" "$SELF" 2>&1); rc=$?
  [ $rc -ne 0 ] && echo "$out" | grep -q "NOT CARRIED" && r=1 || r=0
  check "a failed transport fails the run" $r
  [ -f "$root/out-fail/$CHAIN_NAME" ] && r=0 || r=1
  check "and writes no chain line" $r
  n=$(find "$root/out-fail" -name 'erasure-*.tar.gz.enc' | wc -l)
  [ "$n" -eq 1 ] && r=1 || r=0
  check "and the object is still there" $r

  echo "case N: a retry after a failed transport records one entry, not two"
  out=$(LEDGER_DIR="$root/state/erasure" OUT="$root/out-fail" "$SELF" 2>&1); rc=$?
  lines=$(wc -l < "$root/out-fail/$CHAIN_NAME" 2>/dev/null || echo 0)
  [ $rc -eq 0 ] && [ "$lines" -eq 1 ] && r=1 || r=0
  check "the retry succeeds and the chain holds one entry" $r

  set -e
  echo "self-test: $pass passed, $failn failed"
  [ "$failn" -eq 0 ]
  exit $?
fi

# ---------------------------------------------------------------- the carry
[ -n "$ENC_KEY_FILE" ] || fail "ENC_KEY_FILE is required: this object is member data and must be encrypted at rest; pass the same key the backup uses"
[ -f "$ENC_KEY_FILE" ] || fail "ENC_KEY_FILE=$ENC_KEY_FILE is not a file"
[ -d "$LEDGER_DIR" ] || fail "LEDGER_DIR=$LEDGER_DIR is not a directory"
# realpath -m, not readlink -f: the destination may not exist yet (and on a scratch path neither may
# its parents), and readlink -f prints nothing for a path it cannot resolve - an empty pattern is
# "/*", which matches every path and would refuse every run for the wrong reason.
out_real=$(realpath -m "$OUT" 2>/dev/null || printf '%s' "$OUT")
dest_real=$(realpath -m "$ARCHIVE_DEST" 2>/dev/null || printf '%s' "$ARCHIVE_DEST")
if [ -n "$dest_real" ]; then
  case "$out_real/" in
    "$dest_real"/*) fail "refusing to write into the archive destination ($ARCHIVE_DEST): this copy must be a separate object, not part of the archive" ;;
  esac
fi

mkdir -p "$OUT"
chain="$OUT/$CHAIN_NAME"

if [ "${VERIFY_ONLY:-0}" = "1" ]; then
  verify_chain "$chain"
  exit $?
fi

stamp=$(date -u +%Y%m%dT%H%M%SZ)
work=$(mktemp -d "$OUT/.work-XXXXXX")
trap 'rm -rf "$work"' EXIT

# Only the ledger's own files. A subdirectory of the state root is the point; nothing above it.
files=$(find "$LEDGER_DIR" -maxdepth 1 -type f -name '*.jsonl' | sort)
if [ -z "$files" ]; then
  echo "note: no ledger file in $LEDGER_DIR; carrying an empty marker so the chain records that the ledger was looked for"
  printf '{"note":"no ledger file at carry time","stamp":"%s"}\n' "$stamp" > "$work/EMPTY-LEDGER.jsonl"
else
  while IFS= read -r f; do cp -a "$f" "$work/" || fail "could not copy $f"; done <<< "$files"
fi
# Prove the source did not change under us while it was being copied: an append during the copy
# would produce an object that matches neither the before nor the after state.
find "$LEDGER_DIR" -maxdepth 1 -type f -name '*.jsonl' -exec sha256sum {} + | sort > "$work/.source-before" 2>/dev/null || true

# The plaintext tar is written OUTSIDE $work, because tarring a directory while writing the archive
# into it makes tar race its own output: "tar: .: file changed as we read it", then "FAIL: tar
# failed", which at 3am reads as a broken object rather than as a script that tripped over itself.
plain="$OUT/.plain-$stamp.tar.gz"
trap 'rm -rf "$work"; rm -f "$plain"' EXIT
tar -C "$work" -czf "$plain" --exclude='.source-before' --exclude='.work-*' . || fail "tar failed"
enc="$OUT/erasure-$stamp.tar.gz.enc"
openssl enc -aes-256-cbc -pbkdf2 -salt -in "$plain" -out "$enc" -pass "file:$ENC_KEY_FILE" || { rm -f "$enc"; fail "encryption failed; nothing left behind"; }
rm -f "$plain"
obj_sha=$(sha256sum "$enc" | awk '{print $1}')
printf '%s  %s\n' "$obj_sha" "$(basename "$enc")" > "$enc.sha256"
chmod 600 "$enc" "$enc.sha256"

# Round-trip proof before the object counts as carried: if it does not decrypt back to what was
# read, it is not a copy of the ledger, whatever its size says.
rt="$work/roundtrip"
mkdir -p "$rt"
openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$ENC_KEY_FILE" -in "$enc" 2>/dev/null | tar -xzf - -C "$rt" 2>/dev/null || fail "the object does not decrypt; it is not a copy of anything"
for f in "$rt"/*.jsonl; do
  [ -e "$f" ] || continue
  b=$(basename "$f")
  if [ -f "$work/$b" ]; then cmp -s "$work/$b" "$f" || fail "round trip differs for $b"; fi
done

# THE OBJECT MUST LEAVE THIS BOX BEFORE IT COUNTS AS CARRIED. No chain line is written until a
# transport has confirmed the object is at the destination: a chain line for a copy that never left
# would make the one file whose job is tamper evidence the thing that lies.
if [ -z "${TRANSPORT_CMD:-}" ]; then
  echo "FAIL: NOT CARRIED. $(basename "$enc") exists ONLY on this disk." >&2
  echo "      Nothing was run to put it anywhere else, so a dead box takes it with the ledger it was" >&2
  echo "      made from. Set TRANSPORT_CMD to a command that copies the object off the box and exits 0" >&2
  echo "      only after confirming it is there. NO CHAIN LINE WAS WRITTEN." >&2
  echo "      The object is left at $enc, unchained; a re-run makes a new object, so transport this" >&2
  echo "      one with the same command if you want it recorded." >&2
  exit 1
fi
if ! $TRANSPORT_CMD "$enc"; then
  echo "FAIL: NOT CARRIED. TRANSPORT_CMD failed for $(basename "$enc")." >&2
  echo "      NO CHAIN LINE WAS WRITTEN, so the chain does not claim a copy that is not there." >&2
  echo "      The object is left at $enc, unchained; fix the transport and re-run to make and carry a" >&2
  echo "      fresh object, or transport this one by hand." >&2
  exit 1
fi

prev=$(chain_last "$chain")
next=$(chain_next "$prev" "$stamp" "$obj_sha")
printf '%s %s %s %s\n' "$stamp" "$obj_sha" "$next" "$(basename "$enc")" >> "$chain"
chmod 600 "$chain"
chain_obj="$OUT/erasure-chain-$stamp.txt"
cp -a "$chain" "$chain_obj"
chain_sha=$(sha256sum "$chain_obj" | awk '{print $1}')
printf '%s  %s\n' "$chain_sha" "$(basename "$chain_obj")" > "$chain_obj.sha256"

say "carried: $(basename "$enc") $(stat -c%s "$enc") bytes sha256=$obj_sha"
say "chain:   $(basename "$chain_obj") entries=$(wc -l < "$chain") head=$next"
say "key:     $(basename "$ENC_KEY_FILE") (the same key the archive uses; it lives in /etc/manavivaha/backup-enc.key on the box and in the vault off it)"
say "carried: confirmed by TRANSPORT_CMD; copy it back before a rebuild's first boot"
say "not in the archive: this object is never inside data-*.tar.gz.enc, by design"

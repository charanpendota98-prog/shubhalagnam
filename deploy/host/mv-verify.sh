#!/usr/bin/env bash
# mv-verify.sh - decide whether an encrypted backup may be decrypted at all.
#
# This runs BEFORE anything decrypts. It checks, in this order:
#   1. the unkeyed sha256 sidecar (catches a corrupted or stale copy),
#   2. the keyed HMAC over the ciphertext (catches a replaced ciphertext, and a truncated one,
#      because a MAC over the exact bytes of a shorter file is a different MAC).
# Only then does it tell the caller the archive is safe to open.
#
# Why the MAC and not just the sha256: the sidecar is unkeyed, so anyone who can write the backup
# directory can rewrite the ciphertext and the sidecar together. The MAC key is a different file
# from the encryption key and does not live beside the archives, so a limited-write attacker cannot
# forge one. It does not protect against root on the box: root can read both keys.
#
# Exit: 0 verified, 1 the archive is not what it claims, 2 usage, 3 the MAC key or tag is missing.
#
# Usage: mv-verify.sh --archive data-<stamp>.tar.gz.enc [--key /etc/manavivaha/backup-enc.key]
#                     [--mac-key /etc/manavivaha/backup-mac.key] [--decrypt-check]
set -Eeuo pipefail

if [ "${1:-}" = "--self-test" ]; then
  # Runs anywhere: every case is built under one temp directory, nothing reads /etc or the backup
  # directory. A verifier whose tests can only run on the box is a verifier nobody can check.
  set +e
  W=$(mktemp -d "${TMPDIR:-/tmp}/mv-verify-selftest-XXXXXX") || exit 70
  trap 'rm -rf "$W"' EXIT
  pass=0; failn=0
  ck() { if [ "$2" = 1 ]; then echo "  PASS $1"; pass=$((pass+1)); else echo "  FAIL $1"; failn=$((failn+1)); fi; }
  macof() { python3 - "$1" "$2" <<'PYM'
import hashlib, hmac, sys
key = open(sys.argv[1], "rb").read().strip()
print(hmac.new(key, open(sys.argv[2], "rb").read(), hashlib.sha256).hexdigest())
PYM
  }
  printf 'MACKEY-0123456789' > "$W/mac.key"
  printf 'ENCKEY-9876543210' > "$W/enc.key"
  head -c 4096 /dev/urandom > "$W/a.enc"
  ( cd "$W" && sha256sum a.enc > a.enc.sha256 && printf '%s  a.enc\n' "$(macof "$W/mac.key" "$W/a.enc")" > a.enc.mac )

  bash "$0" --archive "$W/a.enc" --key "$W/enc.key" --mac-key "$W/mac.key" >/dev/null 2>&1
  ck "a good archive verifies" $([ $? -eq 0 ] && echo 1 || echo 0)

  head -c 2048 "$W/a.enc" > "$W/b.enc"; cp "$W/a.enc.sha256" "$W/b.enc.sha256"; cp "$W/a.enc.mac" "$W/b.enc.mac"
  bash "$0" --archive "$W/b.enc" --key "$W/enc.key" --mac-key "$W/mac.key" >/dev/null 2>&1
  ck "a truncated archive fails on the checksum" $([ $? -eq 1 ] && echo 1 || echo 0)

  # the attacker rewrites the unkeyed sidecar to match; only the MAC is left
  ( cd "$W" && sha256sum b.enc > b.enc.sha256 )
  out=$(bash "$0" --archive "$W/b.enc" --key "$W/enc.key" --mac-key "$W/mac.key" 2>&1); rc=$?
  ck "with the checksum rewritten, the MAC still refuses" $([ $rc -eq 1 ] && echo "$out" | grep -q "MAC mismatch" && echo 1 || echo 0)

  rm -f "$W/c.enc"*; cp "$W/a.enc" "$W/c.enc"; cp "$W/a.enc.sha256" "$W/c.enc.sha256"
  out=$(bash "$0" --archive "$W/c.enc" --key "$W/enc.key" --mac-key "$W/mac.key" 2>&1); rc=$?
  ck "no MAC sidecar refuses with exit 3" $([ $rc -eq 3 ] && echo "$out" | grep -q "no MAC sidecar" && echo 1 || echo 0)

  printf 'OTHERKEY-0000' > "$W/other.key"
  out=$(bash "$0" --archive "$W/a.enc" --key "$W/enc.key" --mac-key "$W/other.key" 2>&1); rc=$?
  ck "the wrong MAC key refuses" $([ $rc -eq 1 ] && echo 1 || echo 0)

  out=$(bash "$0" --archive "$W/a.enc" --key "$W/enc.key" --mac-key "$W/missing.key" 2>&1); rc=$?
  ck "a missing MAC key refuses with exit 3" $([ $rc -eq 3 ] && echo 1 || echo 0)

  out=$(bash "$0" --archive "$W/a.enc" --key "$W/enc.key" --mac-key "$W/mac.key" --decrypt-check 2>&1); rc=$?
  ck "with --decrypt-check a non-archive refuses rather than passing on the MAC alone" $([ $rc -eq 1 ] && echo "$out" | grep -q "does not open" && echo 1 || echo 0)

  echo "self-test: $pass passed, $failn failed"
  [ "$failn" -eq 0 ]
  exit $?
fi

ARCHIVE=""; ENC_KEY="${ENC_KEY_FILE:-/etc/manavivaha/backup-enc.key}"
MAC_KEY="${MAC_KEY_FILE:-/etc/manavivaha/backup-mac.key}"; DECRYPT_CHECK=0
while [ $# -gt 0 ]; do
  case "$1" in
    --archive) ARCHIVE="$2"; shift 2 ;;
    --key) ENC_KEY="$2"; shift 2 ;;
    --mac-key) MAC_KEY="$2"; shift 2 ;;
    --decrypt-check) DECRYPT_CHECK=1; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
[ -n "$ARCHIVE" ] || { echo "usage: $0 --archive <file.tar.gz.enc> [--key K] [--mac-key K]" >&2; exit 2; }
[ -f "$ARCHIVE" ] || { echo "REFUSING: no archive at $ARCHIVE" >&2; exit 1; }

SIDE="$ARCHIVE.sha256"; MACFILE="$ARCHIVE.mac"

# 1. Unkeyed checksum: the sidecar names the file, the digest is compared against the file we were
#    given (not against whatever name the sidecar carries).
[ -f "$SIDE" ] || { echo "REFUSING: no checksum sidecar at $SIDE; this format has no other truncation check" >&2; exit 1; }
WANT=$(awk '!/^#/ && NF {print $1; exit}' "$SIDE")
GOT=$(sha256sum "$ARCHIVE" | awk '{print $1}')
[ -n "$WANT" ] && [ "$WANT" = "$GOT" ] || { echo "REFUSING: sha256 mismatch for $(basename "$ARCHIVE"): sidecar $WANT, file $GOT" >&2; exit 1; }

# 2. Keyed MAC over the ciphertext. A missing tag is a refusal, not a warning: an archive that
#    predates the MAC is not authentic, and the caller should say so rather than assume it is fine.
if [ ! -f "$MACFILE" ]; then
  echo "REFUSING: no MAC sidecar at $MACFILE; this archive has no authenticity tag (written before the MAC existed, or the tag was removed)" >&2
  exit 3
fi
if [ ! -f "$MAC_KEY" ] || [ ! -r "$MAC_KEY" ]; then
  echo "REFUSING: MAC key $MAC_KEY is missing or unreadable" >&2
  exit 3
fi
TAGGED=$(awk 'NF {print $1; exit}' "$MACFILE")
NOW=$(python3 - "$MAC_KEY" "$ARCHIVE" <<'PY'
import hashlib, hmac, sys
key = open(sys.argv[1], "rb").read().strip()
print(hmac.new(key, open(sys.argv[2], "rb").read(), hashlib.sha256).hexdigest())
PY
)
[ -n "$TAGGED" ] || { echo "REFUSING: the MAC sidecar carries no tag" >&2; exit 3; }
if [ "$TAGGED" != "$NOW" ]; then
  echo "REFUSING: MAC mismatch for $(basename "$ARCHIVE"). The ciphertext is not the one that was signed - truncated, replaced, or written by a different key. Nothing was decrypted." >&2
  exit 1
fi

# 3. Optional: prove it opens. Off by default because it costs a full decrypt; the restore path
#    turns it on, and a caller that only needs authenticity leaves it off.
if [ "$DECRYPT_CHECK" = 1 ]; then
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$ENC_KEY" -in "$ARCHIVE" 2>/dev/null | tar -tzf - >/dev/null 2>&1 || {
    echo "REFUSING: MAC and checksum pass but the archive does not open with $ENC_KEY" >&2; exit 1; }
fi

echo "verified: $(basename "$ARCHIVE") sha256 ok, mac ok$([ "$DECRYPT_CHECK" = 1 ] && echo ', opens')"
exit 0

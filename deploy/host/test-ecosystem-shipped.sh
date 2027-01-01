#!/usr/bin/env bash
# test-ecosystem-shipped.sh - does this archive carry an ecosystem the flip would accept?
#
# THE QUESTION IS THE TODO'S OWN SENTENCE, not "did the backup find a file": the shipped ecosystem,
# taken alone out of the archive, has to be one mv-flip.sh would accept as one of its four positional
# arguments, and the tree its apps[0].cwd names has to be one the archive says is running. "The backup
# found a file" is not that, and an archive that carries zero ecosystem files passes every weaker test
# while restoring into an app that cannot start.
#
# WHY THIS EXISTS. mv-backup.sh globbed ecosystem-*.json only, while mv-eco.py writes
# eco-<role>-<sha8>.json and the flip takes four of those. Every archive recorded
# env.ecosystem_files=0 and nobody noticed, because the manifest recorded a count rather than a verdict.
#
# USAGE
#   bash test-ecosystem-shipped.sh --archive data-<stamp>.tar.gz.enc --key <passphrase-file>
#   bash test-ecosystem-shipped.sh --select-only --live-root DIR --live-ids "sha8 sha8"
#
# --select-only runs the selection block lifted verbatim out of deploy/oci/mv-backup.sh against a
# directory, so the test exercises the shipped logic rather than a copy of it.
#
# EXIT 0 = every shipped ecosystem would be accepted. 1 = it would not. 2 = could not run.
set -uo pipefail

ARCHIVE=""; KEY=""; SELECT=0; LIVE_ROOT=""; LIVE_IDS=""
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
BACKUP="$SCRIPT_DIR/../oci/mv-backup.sh"
while [ $# -gt 0 ]; do
  case "$1" in
    --archive)    ARCHIVE="$2"; shift 2 ;;
    --key)        KEY="$2"; shift 2 ;;
    --select-only) SELECT=1; shift ;;
    --live-root)  LIVE_ROOT="$2"; shift 2 ;;
    --live-ids)   LIVE_IDS="$2"; shift 2 ;;
    --backup)     BACKUP="$2"; shift 2 ;;
    *) echo "usage: $0 --archive <file.enc> --key <keyfile> | --select-only --live-root DIR --live-ids \"<sha8> ...\"" >&2; exit 2 ;;
  esac
done
[ -r "$BACKUP" ] || { echo "CANNOT RUN: no backup script at $BACKUP" >&2; exit 2; }

# The selection block, lifted by its own markers. If the markers are missing the test refuses rather
# than silently testing nothing.
block=$(awk '/^# ---- ecosystem selection begin/ {f=1; next} /^# ---- ecosystem selection end/ {f=0} f' "$BACKUP")
[ -n "$block" ] || { echo "CANNOT RUN: $BACKUP has no ecosystem selection block (markers missing)" >&2; exit 2; }

if [ "$SELECT" = 1 ]; then
  [ -d "$LIVE_ROOT" ] || { echo "CANNOT RUN: --live-root $LIVE_ROOT is not a directory" >&2; exit 2; }
  W=$(mktemp -d /tmp/ecosel-XXXXXX); trap 'rm -rf "$W"' EXIT
  mkdir -p "$W/env"
  out=$(
    set -uo pipefail
    WORK="$W"; live_ids="$LIVE_IDS"
    fail(){ echo "FAIL: $*" >&2; exit 9; }
    # shellcheck disable=SC2086
    eval "$block"
  )
  rc=$?
  [ $rc -eq 0 ] || { echo "$out"; echo "SELECTION FAILED (exit $rc)"; exit 1; }
  echo "$out"
  shipped=$(printf '%s\n' "$out" | grep -c '^shipped ecosystem file:' || true)
  echo "--- files in env/ ---"
  ls -1 "$W/env" 2>/dev/null | sed 's/^/  /'
  echo "--- index the manifest would read ---"
  sed 's/^/  /' "$W/.ecosystem-index" 2>/dev/null
  echo "shipped=$shipped"
  exit 0
fi

[ -n "$ARCHIVE" ] && [ -n "$KEY" ] || { echo "usage: $0 --archive <file.enc> --key <keyfile>" >&2; exit 2; }
[ -r "$ARCHIVE" ] || { echo "CANNOT RUN: archive not readable: $ARCHIVE" >&2; exit 2; }
[ -r "$KEY" ]     || { echo "CANNOT RUN: key not readable: $KEY" >&2; exit 2; }

W=$(mktemp -d /tmp/ecotest-XXXXXX)
trap 'rm -rf "$W"' EXIT
openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$ARCHIVE" -out "$W/a.tar.gz" 2>"$W/err" || {
  echo "CANNOT RUN: openssl exited $?: $(head -1 "$W/err")" >&2; exit 2; }
mkdir -p "$W/box"
tar -xzf "$W/a.tar.gz" -C "$W/box" env MANIFEST.txt 2>"$W/err" || {
  echo "CANNOT RUN: the archive has no env/ or MANIFEST.txt: $(head -1 "$W/err")" >&2; exit 2; }
shred -u "$W/a.tar.gz" 2>/dev/null || rm -f "$W/a.tar.gz"

fails=0; checks=0
pass(){ checks=$((checks+1)); echo "  PASS  $*"; }
bad(){  checks=$((checks+1)); fails=$((fails+1)); echo "  FAIL  $*"; }

shipped_files=$(cd "$W/box/env" 2>/dev/null && ls -1 eco-*.json ecosystem-*.json 2>/dev/null | sort || true)
manifest_count=$(sed -n 's/^env\.ecosystem_files=//p' "$W/box/MANIFEST.txt" 2>/dev/null)
patterns=$(sed -n 's/^env\.ecosystem_patterns=//p' "$W/box/MANIFEST.txt" 2>/dev/null)
live_pm2=$(sed -n 's/^pm2\.[^=]*=online:\(.*\)$/\1/p' "$W/box/MANIFEST.txt" 2>/dev/null | grep -oE 'manavivaha-(back|front)-[0-9a-f]{8}$' | sed 's/.*-//' | sort -u | tr '\n' ' ')

echo "archive: $(basename "$ARCHIVE")"
echo "manifest says: env.ecosystem_files=${manifest_count:-<absent>} patterns=${patterns:-<absent>}"
echo "manifest says running releases: ${live_pm2:-<none recorded>}"

if [ -z "$shipped_files" ]; then
  bad "the archive carries no ecosystem file at all - a restore gets a database and an app that cannot start"
else
  echo "shipped ecosystem files:"
  printf '%s\n' "$shipped_files" | sed 's/^/  /'
fi

if [ -z "$manifest_count" ]; then
  bad "MANIFEST has no env.ecosystem_files line, so a restore cannot tell whether zero was a finding or an omission"
elif [ "$manifest_count" != "$(printf '%s\n' "$shipped_files" | grep -c . || true)" ]; then
  bad "MANIFEST says $manifest_count ecosystem file(s) but env/ holds $(printf '%s\n' "$shipped_files" | grep -c . || true)"
else
  pass "MANIFEST's ecosystem count matches what is in env/"
fi
[ -n "$patterns" ] && pass "MANIFEST records the patterns searched: $patterns" || bad "MANIFEST does not say which patterns were searched, so a zero cannot be read"

while read -r f; do
  [ -n "$f" ] || continue
  p="$W/box/env/$f"
  # 1. a role and sha recorded in the manifest, so the restore path never re-derives them
  rec=$(sed -n "s/^env\.eco=\([^:]*\):\([^:]*\):${f}\$/\\1 \\2/p" "$W/box/MANIFEST.txt")
  if [ -z "$rec" ]; then bad "$f: no env.eco=<role>:<sha>:<file> record in MANIFEST"
  else pass "$f: manifest records role/sha as $rec"; fi
  # 2. valid JSON with an apps[0].cwd - the two things mv-flip.sh reads
  cwd=$(python3 -c "import json,sys;print((json.load(open(sys.argv[1])).get('apps') or [{}])[0].get('cwd',''))" "$p" 2>/dev/null)
  if [ -z "$cwd" ]; then bad "$f: apps[0].cwd missing or unreadable - mv-flip.sh would read nothing from it"
  else
    pass "$f: apps[0].cwd=$cwd"
    # 3. the cwd names a release the archive says is running
    id=$(printf '%s' "$cwd" | grep -oE 'manavivaha-(back|front)-[0-9a-f]{8}$' | sed 's/.*-//')
    if [ -z "$id" ]; then bad "$f: apps[0].cwd does not name a manavivaha release tree"
    elif [ -n "$live_pm2" ] && ! printf '%s\n' $live_pm2 | grep -qx -- "$id"; then
      bad "$f: apps[0].cwd names release $id, which the archive does not record as running (${live_pm2:-none})"
    else pass "$f: apps[0].cwd names release $id, which the archive records as running"; fi
  fi
  # 4. the tree itself: said plainly, because it is NOT in the archive by design
  echo "  NOTE  $f: the release tree itself is not carried in this archive (it holds data/ and host/); a restore recreates it with build-release.sh. This check therefore proves the eco names a running release, not that the tree is present."
done <<EOF
$shipped_files
EOF

echo "checks=$checks fails=$fails"
[ "$fails" -eq 0 ]

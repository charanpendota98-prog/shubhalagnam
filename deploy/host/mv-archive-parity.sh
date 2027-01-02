#!/usr/bin/env bash
# mv-archive-parity.sh - run deploy/host/test_deploy_parity.sh against an archive the box produced,
# and say only what disagrees.
#
# WHY THIS EXISTS
# test_deploy_parity.sh compares the repo's copy of a script or unit with the copy the box runs, and it
# is the check that would have caught the backup units living only on the box for four days. Nothing
# runs it: CI has neither the box nor an archive, so the merge lane found all seven workflow files and
# none of them mention it. This gives it a trigger on the schedule the backup lane already keeps: every
# archive carries host/bin and host/systemd, so an archive IS the box's copy of those files.
#
# READ-ONLY, AND NOT A GATE ON THE BACKUP. It downloads and decrypts a copy of an archive that has
# already left the box and has already been verified by the carry. It cannot change the carry, and a
# mismatch here is a report, never a refusal to carry.
#
# INPUTS (the two things the caller has to fetch, because they come from the tools CLI):
#   --archive PATH   the .enc file, already downloaded beside its .sha256 sidecar
#   --key PATH       the openssl passphrase file, materialised from the vault by the caller
#
# WHO RUNS IT. The backup lane's hourly sweep wake runs it after a sweep that exited 0, once per new
# archive: it compares the newest archive stamp on Drive with parity-last-checked.txt and skips the run
# when that archive has already been checked. By hand:
#   bash deploy/host/mv-archive-parity.sh --archive /path/data-<stamp>.tar.gz.enc --key <keyfile> --repo <clone>
# Nothing in CI runs it: it needs a downloaded archive and the decryption key, and a merge gate has
# neither. It is registered in frontend/scripts/gate-parity.json for that reason, the same way the
# test it drives is. The archive must sit beside its .sha256 sidecar; the sidecar is verified before
# anything is decrypted.
#
# OUTPUT: one line per mismatch, with the repo path, both sha256 values and both line counts, then a
# machine line. Exit 0 = every row in parity or skipped by construction, or every mismatch is on the
# known list. Exit 1 = at least one unexplained mismatch. Exit 2 = the check could not run.
# A clean run reads like: parity archive=20261226T001814Z checked=23 parity=22 skipped=1 unexplained=0
# known=0 test_exit=0 - green, and it says what it skipped instead of hiding it.
#
# A known mismatch lives in parity-known.txt beside this script. A line is five tab-separated fields:
#   path <TAB> repo_sha256 <TAB> archive_sha256 <TAB> reason <TAB> expires-YYYY-MM-DD
# It is reported once as KNOWN instead of unexplained, and it only matches while BOTH shas are exactly
# the pair that was accepted: if either side changes - the box gets a new copy, or main moves - the row
# goes back to being an unexplained MISMATCH on its own, with no one having to remember to delete a
# line. The expiry is a second net: past that date the line stops matching even if nothing changed, so
# a known item cannot sit there forever unnoticed. THE EXPIRY IS REQUIRED, not optional: a four-field
# row is malformed, because an omitted date would otherwise mean "forever" and nobody would have
# decided that. A row that genuinely should be permanent gets a far-future date someone wrote on
# purpose. A malformed row is named on stderr and cannot quiet anything.
set -uo pipefail

ARCHIVE=""; KEY=""; REPO="${REPO:-}"   # pass --repo; there is no default, because the default would be a stale clone
KNOWN="$(cd "$(dirname "$0")" && pwd)/parity-known.txt"
while [ $# -gt 0 ]; do
  case "$1" in
    --archive) ARCHIVE="$2"; shift 2 ;;
    --key)     KEY="$2"; shift 2 ;;
    --repo)    REPO="$2"; shift 2 ;;
    --known)   KNOWN="$2"; shift 2 ;;
    *) echo "usage: $0 --archive <file.enc> --key <keyfile> [--repo DIR] [--known FILE]" >&2; exit 2 ;;
  esac
done
[ -n "$ARCHIVE" ] && [ -n "$KEY" ] || { echo "usage: $0 --archive <file.enc> --key <keyfile>" >&2; exit 2; }
[ -r "$ARCHIVE" ] || { echo "PARITY NOT RUN: archive not readable: $ARCHIVE" >&2; exit 2; }
[ -r "$KEY" ]     || { echo "PARITY NOT RUN: key not readable: $KEY" >&2; exit 2; }
[ -f "$REPO/deploy/host/test_deploy_parity.sh" ] || { echo "PARITY NOT RUN: no repo at ${REPO:-<unset>}; pass --repo <clone with deploy/host/test_deploy_parity.sh>" >&2; exit 2; }

SIDE="$ARCHIVE.sha256"
[ -f "$SIDE" ] || { echo "PARITY NOT RUN: no sidecar at $SIDE" >&2; exit 2; }

W=$(mktemp -d /tmp/mv-parity-XXXXXX)
cleanup() { rm -rf "$W"; }   # the decrypted tree is member data: it never outlives this command
trap cleanup EXIT

( cd "$(dirname "$ARCHIVE")" && sha256sum -c "$(basename "$SIDE")" >/dev/null 2>&1 ) || {
  echo "PARITY NOT RUN: sidecar mismatch for $(basename "$ARCHIVE"); nothing decrypted" >&2; exit 2; }

openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$ARCHIVE" -out "$W/data.tar.gz" 2>"$W/err" || {
  echo "PARITY NOT RUN: openssl exited $?: $(head -1 "$W/err")" >&2; exit 2; }
mkdir -p "$W/box"
tar -xzf "$W/data.tar.gz" -C "$W/box" host/bin host/systemd 2>"$W/err" || {
  echo "PARITY NOT RUN: the archive carries no host/bin or host/systemd: $(head -1 "$W/err")" >&2; exit 2; }
[ -d "$W/box/host/bin" ] || { echo "PARITY NOT RUN: no host/bin in the archive" >&2; exit 2; }

OUT=$(bash "$REPO/deploy/host/test_deploy_parity.sh" --repo-root "$REPO" --box-root "$W/box/host/bin" 2>&1)
rc=$?

# One record per file the test looked at: path, verdict, box side, repo side. Parsed in one pass so a
# path with a dot in it cannot break a sed range, which is how the first version of this went wrong.
REPORT=$(printf '%s\n' "$OUT" | awk '
  function flush() { if (path != "" && verdict != "") printf "%s\t%s\t%s\t%s\n", path, verdict, box, repo }
  /^--- / { flush(); path = substr($0, 5); verdict = ""; box = ""; repo = ""; next }
  /^box : / { box = $0; sub(/^box : /, "", box); sub(/  \/.*/, "", box); next }
  /^repo: / { repo = $0; sub(/^repo: /, "", repo); sub(/  \/.*/, "", repo); next }
  /^PARITY:/ { verdict = "PARITY"; next }
  /^DIVERGED:/ { verdict = "DIVERGED"; next }
  /^UNREADABLE:/ { verdict = "UNREADABLE"; next }
  /^SKIPPED:/ { verdict = "SKIPPED"; next }
  END { flush() }
')

today=$(date -u +%Y-%m-%d)
# A line that cannot be read is named once, up front, and can quiet nothing. Without this the same
# warning would repeat on every mismatching row and a malformed line would still look like a pass.
if [ -f "$KNOWN" ]; then
  awk -F'\t' '/^[[:space:]]*#/ { next } NF == 0 { next } (NF < 5 || $5 == "" || $5 !~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/) {
        printf "parity-known.txt line %d is malformed and quiets nothing (needs path, repo sha, archive sha, reason, and an expires-YYYY-MM-DD that is actually written): %s\n", NR, $1 > "/dev/stderr" }' "$KNOWN"
fi
unexplained=0; known_seen=0; skipped=0; parity=0; checked=0; lines=""
while IFS=$'\t' read -r path verdict box repo; do
  [ -n "${path:-}" ] || continue
  checked=$((checked+1))
  if [ "$verdict" = "PARITY" ]; then parity=$((parity+1)); continue; fi
  # SKIPPED is the test saying the comparison is impossible by construction (an absolute box path is
  # not carried in an archive). It is not a mismatch and it is not hidden: the count is on the
  # machine line, and the test prints the reason on the row itself.
  if [ "$verdict" = "SKIPPED" ]; then skipped=$((skipped+1)); continue; fi
  rsha=$(printf '%s' "$repo" | awk '{print $NF}')
  asha=$(printf '%s' "$box"  | awk '{print $NF}')
  reason=""
  if [ -f "$KNOWN" ]; then
    reason=$(awk -F'\t' -v p="$path" -v r="$rsha" -v a="$asha" -v today="$today" '
               /^[[:space:]]*#/ { next }
               NF == 0 { next }
               NF < 5 || $5 == "" || $5 !~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/ { next }
               $1==p && $2==r && $3==a && $5>=today { print $4; exit }' "$KNOWN")
  fi
  if [ -n "$reason" ]; then
    known_seen=$((known_seen+1))
    lines="$lines"$'\n'"KNOWN     $path  repo[$repo] archive[$box]  - $reason"
  else
    unexplained=$((unexplained+1))
    lines="$lines"$'\n'"MISMATCH  $path  repo[$repo] archive[$box]  - $verdict"
  fi
done <<EOF
$REPORT
EOF

stamp=$(basename "$ARCHIVE" .tar.gz.enc); stamp=${stamp#data-}
printf '%s\n' "$lines" | sed '/^$/d'
echo "parity archive=${stamp} checked=${checked} parity=${parity} skipped=${skipped} unexplained=${unexplained} known=${known_seen} test_exit=${rc}"
[ "$unexplained" -eq 0 ]

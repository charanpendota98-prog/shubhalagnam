#!/usr/bin/env bash
# mv-snapshot.sh - take a rollback copy of one or more files, and REFUSE if you cannot.
#
# Why this exists: on 2026-12-23 a snapshot directory was created without sudo, the mkdir failed,
# the install ran anyway, and for about a minute the rollback copy did not exist. It was recovered
# because the original had been pulled to the operator's own side first, which is luck dressed as
# process. A snapshot step that can fail and not stop the install is not a snapshot step.
#
# Usage:  mv-snapshot.sh <name> <file> [file...]
#         e.g. mv-snapshot.sh mv-flip /home/ubuntu/bin/mv-flip.sh
#
# Writes /home/ubuntu/unit-snapshots/<name>-<UTC>/ holding each file at its basename, plus
# SHA256SUMS. On success prints the directory and each file's sha256 and exits 0.
#
# It exits non-zero, removes the half-made directory, and says why, if: the directory cannot be
# created, a source is missing or unreadable, a copy does not exist afterwards, or a copy's sha256
# differs from its source. CALLERS MUST STOP ON NON-ZERO. That is the whole point: the install
# does not proceed without a copy.
#
# NOTHING HERE RUNS INSIDE A PIPELINE. The first version of this tool put its verification loop on
# the left of a pipe, so "exit 2" ended a subshell, the pipeline returned tee's 0, and the script
# printed SNAPSHOT OK after refusing. A guard whose exit status is read through a pipeline is the
# exact failure this file exists to prevent, so the sums go to a temp file and the checks return
# directly.
set -uo pipefail

[ $# -ge 2 ] || { echo "usage: mv-snapshot.sh <name> <file> [file...]" >&2; exit 64; }
NAME="$1"; shift

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
DIR="/home/ubuntu/unit-snapshots/${NAME}-${STAMP}"
SUMS=$(mktemp /tmp/mv-snapshot-sums-XXXXXX)

refuse(){ # $1 = reason
  echo "SNAPSHOT REFUSED: $1 - DO NOT INSTALL" >&2
  sudo -n rm -rf "$DIR" 2>/dev/null
  rm -f "$SUMS" 2>/dev/null
  exit 2
}

mkdir -p /home/ubuntu/unit-snapshots 2>/dev/null
sudo -n mkdir -p "$DIR" 2>/dev/null || refuse "cannot create $DIR"

for f in "$@"; do
  [ -f "$f" ] || refuse "$f does not exist"
  sudo -n cp -a "$f" "$DIR/$(basename "$f")" 2>/dev/null || refuse "cannot copy $f into $DIR"
  src=$(sha256sum "$f" 2>/dev/null | awk '{print $1}')
  dst=$(sudo -n sha256sum "$DIR/$(basename "$f")" 2>/dev/null | awk '{print $1}')
  [ -n "$src" ] || refuse "cannot read a sha256 for $f"
  [ -n "$dst" ] || refuse "the copy of $f has no sha256"
  [ "$src" = "$dst" ] || refuse "$f copied as $dst but the source is $src"
  printf "%s  %s\n" "$dst" "$(basename "$f")" >> "$SUMS"
done

sudo -n cp "$SUMS" "$DIR/SHA256SUMS" 2>/dev/null || refuse "cannot write SHA256SUMS into $DIR"
rm -f "$SUMS"

echo "SNAPSHOT OK: $DIR"
sudo -n cat "$DIR/SHA256SUMS"
exit 0

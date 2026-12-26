#!/usr/bin/env bash
# install-preflight-flip.sh - put this repo's preflight on the box, with a backup and a hash check.
#
# Run it ON the box, from a checkout of this repo:
#   sudo deploy/host/install-preflight-flip.sh <expected-sha256> [--dry-run]
#
# The expected hash is an argument and not a default on purpose. A sync whose whole claim is "these
# are the bytes the box runs" is auditable by a sha and nothing else, so the installer refuses to
# move a file whose hash it was not told to expect.
set -euo pipefail

EXPECTED="${1:-}"
DRY=""
[ "${2:-}" = "--dry-run" ] && DRY=1
TARGET=/home/ubuntu/bin/mv-preflight-flip.sh
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/mv-preflight-flip.sh"

if [ -z "$EXPECTED" ]; then
  echo "usage: $0 <expected-sha256> [--dry-run]" >&2
  exit 2
fi
[ -f "$SRC" ] || { echo "refusing: no $SRC" >&2; exit 2; }

got=$(sha256sum "$SRC" | cut -d' ' -f1)
[ "$got" = "$EXPECTED" ] || { echo "refusing: $SRC is $got, not $EXPECTED" >&2; exit 1; }
bash -n "$SRC" || { echo "refusing: $SRC does not parse" >&2; exit 1; }

if [ -f "$TARGET" ]; then
  echo "box copy now:  $(sha256sum "$TARGET" | cut -d' ' -f1)  $(wc -l < "$TARGET") lines"
else
  echo "box copy now:  absent ($TARGET does not exist)"
fi
echo "to install:    $got  $(wc -l < "$SRC") lines"

if [ -n "$DRY" ]; then
  echo "dry run: would back up $TARGET to $TARGET.bak.<UTC timestamp>, then install $got"
  exit 0
fi

if [ -f "$TARGET" ]; then
  backup="$TARGET.bak.$(date -u +%Y%m%dT%H%M%SZ)"
  cp -p "$TARGET" "$backup"
  echo "backup:        $backup ($(sha256sum "$backup" | cut -d' ' -f1))"
fi

install -m 755 "$SRC" "$TARGET.new"
mv -f "$TARGET.new" "$TARGET"

after=$(sha256sum "$TARGET" | cut -d' ' -f1)
if [ "$after" != "$EXPECTED" ]; then
  echo "FAILED: $TARGET is $after, not $EXPECTED. Restore the backup named above." >&2
  exit 1
fi
echo "installed:     $TARGET is $EXPECTED"
echo
echo "Then prove it as the flip does, not as a repo test:"
echo "  bash $TARGET static <args the flip passes>    # the pid reads must name a pid, or say why not"

#!/usr/bin/env bash
# install.sh - put the tracked host scripts on the box, and refuse when what is installed has
# drifted from what the tree says. The point is not the copy: it is that the file the box runs
# is a checked artifact of a commit instead of a hand-edited file nobody can review.
#   install.sh          install, then verify each installed sha against the tree
#   install.sh --check  report drift only, change nothing
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DEST=${DEST:-/home/ubuntu/bin}
FILES="mv-flip.sh mv-flip-refusals.sh mv-pm2.sh mv-migration-gate.py migrations.manifest.json"
# Not every file lives beside this script: the manifest belongs to deploy/, not deploy/host/, because
# it describes the deploy path rather than one host script. Resolve each source where it actually is,
# so a --check can compare it instead of reporting an empty tree sha.
src_of(){ case "$1" in migrations.manifest.json) printf "%s/../migrations.manifest.json" "$HERE" ;; *) printf "%s/%s" "$HERE" "$1" ;; esac; }
mode=install; [ "${1:-}" = "--check" ] && mode=check
rc=0
for f in $FILES; do
  src=$(src_of "$f"); dst="$DEST/$f"
  a=$(sha256sum "$src" | cut -d" " -f1)
  if [ -f "$dst" ]; then b=$(sha256sum "$dst" | cut -d" " -f1); else b=absent; fi
  if [ "$a" = "$b" ]; then echo "  ok        $f  $a"; continue; fi
  if [ "$mode" = check ]; then echo "  DRIFT     $f  tree=$a installed=$b"; rc=1; continue; fi
  install -m 0755 "$src" "$dst" || { echo "  FAILED    $f"; rc=1; continue; }
  c=$(sha256sum "$dst" | cut -d" " -f1)
  if [ "$a" = "$c" ]; then echo "  installed $f  $a"; else echo "  FAILED    $f after install: $a != $c"; rc=1; fi
done
exit $rc

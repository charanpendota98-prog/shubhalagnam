#!/usr/bin/env bash
# install.sh - put the tracked host scripts on the box, and refuse when what is installed has
# drifted from what the tree says. The point is not the copy: it is that the file the box runs
# is a checked artifact of a commit instead of a hand-edited file nobody can review.
#   install.sh          install, then verify each installed sha against the tree
#   install.sh --check  report drift only, change nothing
#
# It also refuses to install a script whose sourced dependency is missing: a script that sources a
# file the box does not have fails at run time, on the live host, in the middle of a deploy, as a
# command not found in a step that was supposed to be atomic.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DEST=${DEST:-/home/ubuntu/bin}
FILES="mv-flip.sh mv-flip-refusals.sh mv-pm2.sh mv-migration-gate.py migrations.manifest.json"
# Not every file lives beside this script: the manifest belongs to deploy/, not deploy/host/, because
# it describes the deploy path rather than one host script. Resolve each source where it actually is,
# so a --check can compare it instead of reporting an empty tree sha.
src_of(){ case "$1" in migrations.manifest.json) printf "%s/../migrations.manifest.json" "$HERE" ;; *) printf "%s/%s" "$HERE" "$1" ;; esac; }

# The basenames a shell script sources, one per line. A path built from a variable cannot be
# resolved statically and is skipped by name (it would be reported as "$VAR"), which is stated here
# rather than left as a silent gap: test_flip_refusals.sh is such a case and is a test, not a
# script this installer puts on the box.
deps_of(){
  grep -E '^[[:space:]]*(source|\.)[[:space:]]' "$1" 2>/dev/null \
    | sed -E 's/.*\///; s/["'"'"']//g' \
    | awk 'NF && $1 !~ /^\$/ {print $1}'
}

dep_guard(){ # $1 = file about to be installed; sets bad=1 on refusal
  local f="$1" src base tsrc
  src=$(src_of "$f")
  case "$src" in *.sh) ;; *) return 0 ;; esac
  while IFS= read -r base; do
    [ -n "$base" ] || continue
    case " $FILES " in *" $base "*) continue ;; esac
    if [ ! -f "$DEST/$base" ]; then
      echo "  REFUSED   $f sources $base, which is not in FILES and is not installed at $DEST/$base"
      bad=1; continue
    fi
    tsrc="$HERE/$base"
    if [ -f "$tsrc" ] && [ "$(sha256sum "$tsrc" | cut -d' ' -f1)" != "$(sha256sum "$DEST/$base" | cut -d' ' -f1)" ]; then
      echo "  REFUSED   $f sources $base, and the installed copy does not match the tree sha"
      bad=1
    fi
  done < <(deps_of "$src")
}

mode=install; [ "${1:-}" = "--check" ] && mode=check
rc=0
for f in $FILES; do
  src=$(src_of "$f"); dst="$DEST/$f"
  if [ ! -f "$src" ]; then echo "  MISSING   $f  (no such file in the tree at $src)"; rc=1; continue; fi
  bad=0; dep_guard "$f"; [ "$bad" = 1 ] && { rc=1; continue; }
  a=$(sha256sum "$src" | cut -d" " -f1)
  if [ -f "$dst" ]; then b=$(sha256sum "$dst" | cut -d" " -f1); else b=absent; fi
  if [ "$a" = "$b" ]; then echo "  ok        $f  $a"; continue; fi
  if [ "$mode" = check ]; then echo "  DRIFT     $f  tree=$a installed=$b"; rc=1; continue; fi
  install -m 0755 "$src" "$dst" || { echo "  FAILED    $f"; rc=1; continue; }
  c=$(sha256sum "$dst" | cut -d" " -f1)
  if [ "$a" = "$c" ]; then echo "  installed $f  $a"; else echo "  FAILED    $f after install: $a != $c"; rc=1; fi
done
exit $rc

#!/usr/bin/env bash
# Name every file where a live release directory and origin/main disagree.
#
# Why this exists: on 2026-12-21 the photo-gate fix (6121cf97) was running in
# production and was not on main. A rebuild from main would have silently lost it,
# and nothing would have said so until members were told their photos were the
# problem. The flip routine checked the other direction only, and by hand. Two
# directions, one check: what runs and what is recorded must be compared, not assumed.
#
# Read-only: it never writes to the release, and the only git work it does is a
# fetch and hash lookups.
#
# Usage: mv-release-drift.sh <live-release-dir>
#        e.g. mv-release-drift.sh /home/ubuntu/manavivaha-back-0149d03b
# Exit:  0 = release agrees with main, 1 = files differ or exist on one side only.
set -Eeuo pipefail

REPO="${REPO:-/home/ubuntu/shubhalagnam}"
REL="${1:-}"
if [ -z "$REL" ] || [ ! -d "$REL" ]; then
  echo "usage: $0 <live-release-dir>" >&2
  exit 2
fi
case "$(basename "$REL")" in
  manavivaha-back-*) SUB=backend ;;
  *)
    echo "only backend releases are comparable: the frontend release is a built artefact, not source" >&2
    exit 2
    ;;
esac
if ! git -C "$REPO" rev-parse --git-dir > /dev/null 2>&1; then
  echo "not a git repository: $REPO" >&2
  exit 2
fi
if ! git -C "$REPO" fetch -q origin main 2>/dev/null; then
  echo "warning: could not fetch origin; comparing against the local origin/main" >&2
fi
MAIN=$(git -C "$REPO" rev-parse origin/main)

live_only=(); main_only=(); differ=()

# Every source file main tracks under the compared subtree.
while IFS= read -r path; do
  f="$REL/$path"
  if [ ! -f "$f" ]; then
    main_only+=("$path")
    continue
  fi
  want=$(git -C "$REPO" rev-parse "$MAIN:$path")
  have=$(git -C "$REPO" hash-object -- "$f")
  [ "$want" = "$have" ] || differ+=("$path")
done < <(git -C "$REPO" ls-tree -r --name-only "$MAIN" -- "$SUB")

# Every source file in the release, whether or not main has it.
while IFS= read -r f; do
  path="$SUB/${f#"$REL/$SUB/"}"
  git -C "$REPO" cat-file -e "$MAIN:$path" 2>/dev/null || live_only+=("$path")
done < <(find "$REL/$SUB" -type f \( -name '*.py' -o -name '*.sql' -o -name '*.json' \) \
           ! -path '*/__pycache__/*' ! -name '*.pyc' 2>/dev/null)

echo "live release: $REL"
echo "compared to:  origin/main $MAIN"
echo
echo "live but NOT on main (${#live_only[@]}) - a rebuild from main loses these:"
for p in "${live_only[@]:-}"; do [ -n "$p" ] && echo "  $p"; done
echo "on main but NOT live (${#main_only[@]}) - merged and not deployed:"
for p in "${main_only[@]:-}"; do [ -n "$p" ] && echo "  $p"; done
echo "differs (${#differ[@]}) - same path, different content:"
for p in "${differ[@]:-}"; do [ -n "$p" ] && echo "  $p"; done
echo
if [ "${#live_only[@]}" -eq 0 ] && [ "${#main_only[@]}" -eq 0 ] && [ "${#differ[@]}" -eq 0 ]; then
  echo "result: the release and origin/main agree"
  exit 0
fi
echo "result: ${#live_only[@]} live-only, ${#main_only[@]} main-only, ${#differ[@]} differing"
exit 1

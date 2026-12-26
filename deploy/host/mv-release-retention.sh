#!/usr/bin/env bash
# mv-release-retention.sh - keep the newest release directories, reclaim the rest.
#
# Why: on 2026-12-21 /home/ubuntu/releases held 47 directories and 5.1 GB on a box at
# 76% disk, where a full disk has taken this site down before. Every one of them is
# named with a sha and can be rebuilt from git, which is what makes this housekeeping
# rather than data loss. A cleanup that needs a person to remember it is the same
# defect as a backup that needs a person to run it, so this runs weekly from mv-release-retention.timer (cron is not installed on this box).
#
# Safety, in this order:
#   * the newest KEEP directories are never touched (a rollback needs the previous one)
#   * anything younger than AGE_DAYS is never touched
#   * anything named by Caddy, a systemd unit, a script in /home/ubuntu/bin, the pm2
#     dump, or the working directory of a running process is never touched
#   * it prints every decision and deletes nothing without --apply
#
# Usage: mv-release-retention.sh [--apply]
set -Eeuo pipefail

ROOT="${ROOT:-/home/ubuntu/releases}"
KEEP="${KEEP:-3}"
AGE_DAYS="${AGE_DAYS:-7}"
APPLY=0
case "${1:-}" in
  --apply) APPLY=1 ;;
  ""|--dry-run) APPLY=0 ;;
  *) echo "usage: $0 [--apply]" >&2; exit 2 ;;
esac
[ -d "$ROOT" ] || { echo "no such directory: $ROOT" >&2; exit 2; }

# What is referenced, and therefore must survive.
refs=""
add_refs() {
  local found
  found=$(grep -rhoE 'manavivaha-(back|front)-[A-Za-z0-9._-]+' "$@" 2>/dev/null | sort -u || true)
  if [ -n "$found" ]; then refs="$refs $found"; fi
  return 0
}
add_refs /etc/caddy/Caddyfile
add_refs /etc/systemd/system
add_refs /home/ubuntu/bin
add_refs /home/ubuntu/.pm2/dump.pm2
for p in /proc/[0-9]*; do
  c=$(readlink "$p/cwd" 2>/dev/null) || continue
  case "$c" in
    *manavivaha-*) refs="$refs $(basename "$c")" ;;
  esac
done

mapfile -t dirs < <(find "$ROOT" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' | sort -rn | cut -d' ' -f2-)
kept=0; gone=0; referenced=0
echo "release retention: root=$ROOT keep=$KEEP age_days=$AGE_DAYS apply=$APPLY"
for i in "${!dirs[@]}"; do
  d="${dirs[$i]}"
  name=$(basename "$d")
  if [ "$i" -lt "$KEEP" ]; then
    echo "  keep (newest $KEEP): $name"
    kept=$((kept+1))
    continue
  fi
  age_days=$(( ( $(date +%s) - $(stat -c %Y "$d") ) / 86400 ))
  if [ "$age_days" -lt "$AGE_DAYS" ]; then
    echo "  keep (${age_days}d old, under ${AGE_DAYS}d): $name"
    kept=$((kept+1))
    continue
  fi
  if printf '%s\n' $refs | grep -qx -- "$name"; then
    echo "  KEEP (referenced): $name"
    referenced=$((referenced+1))
    continue
  fi
  size=$(du -sh "$d" 2>/dev/null | cut -f1)
  if [ "$APPLY" = 1 ]; then
    rm -rf -- "$d"
    echo "  deleted ($size): $name"
  else
    echo "  would delete ($size): $name"
  fi
  gone=$((gone+1))
done
echo "release retention: kept=$kept referenced_kept=$referenced ${APPLY:+}$([ "$APPLY" = 1 ] && echo deleted || echo would_delete)=$gone"

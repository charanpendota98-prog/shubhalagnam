#!/usr/bin/env bash
# Proves the scheduled backup actually happened, rather than that the timer is configured.
# Compares the newest archive's age against the expected interval and verifies its sidecar.
# Writes a health file next to the archives so the off-box courier can alert on it.
#
# exit 0 = healthy, 1 = stale or broken (systemd marks the unit failed either way)
set -Eeuo pipefail

DEST="${DEST:-/home/ubuntu/backups}"
EXPECTED_HOURS="${EXPECTED_HOURS:-6}"
GRACE_MIN="${GRACE_MIN:-45}"
MIN_BYTES="${MIN_BYTES:-1000000}"
HEALTH="${HEALTH:-$DEST/backup-health.json}"

now=$(date +%s)
newest=""
if [ -d "$DEST" ]; then
  # Sort into a file, then read the first line from that file.
  #
  # `find ... | sort -nr | head -1` looks correct and is not: head exits after its one line, sort is
  # still writing, the write lands on a closed pipe, sort dies with status 2, and under
  # `set -Eeuo pipefail` that aborts the whole watchdog. It is not theoretical - it is exactly how
  # mv-backup-watchdog.service failed at 2026-12-22T17:22:10Z with
  #   sort: fflush failed: 'standard output': Broken pipe / sort: write error
  # while the backup it was checking was healthy. The longer the archive list, the likelier the race:
  # KEEP_DAILY was raised to 96 the same day and the list had grown from 38 archives to 43.
  # A file has no reader to close early, so this form cannot fail that way.
  listing=$(mktemp) || exit 1
  find "$DEST" -maxdepth 2 -type f \( -name 'data-*.tar.gz.enc' -o -name 'data-*.tar.gz' \) -printf '%T@ %p\n' 2>/dev/null | sort -nr > "$listing"
  newest=$(sed -n '1{s/^[^ ]* //;p;}' "$listing")
  rm -f "$listing"
fi

status="ok"; reason=""
age_min=null; size=null; sidecar="none"

if [ -z "$newest" ]; then
  status="missing"; reason="no archive found under $DEST"
else
  size=$(stat -c%s "$newest")
  age_min=$(( (now - $(stat -c%Y "$newest")) / 60 ))
  limit=$(( EXPECTED_HOURS * 60 + GRACE_MIN ))
  if [ "$size" -lt "$MIN_BYTES" ]; then
    status="truncated"; reason="newest archive is only $size bytes"
  elif [ "$age_min" -gt "$limit" ]; then
    status="stale"; reason="newest archive is ${age_min} minutes old, limit ${limit}"
  fi
  if [ -f "$newest.sha256" ]; then
    if ( cd "$(dirname "$newest")" && sha256sum -c "$(basename "$newest").sha256" > /dev/null 2>&1 ); then
      sidecar="verified"
    else
      sidecar="FAILED"
      [ "$status" = "ok" ] && { status="checksum"; reason="sidecar does not verify for $(basename "$newest")"; }
    fi
  else
    sidecar="absent"
    [ "$status" = "ok" ] && { status="checksum"; reason="no sidecar for $(basename "$newest")"; }
  fi
fi

# Which script produced the newest archive is recorded here, not inferred from a listing.
SCRIPT_SHA=$(sha256sum /home/ubuntu/bin/mv-backup.sh 2>/dev/null | cut -d" " -f1)

mkdir -p "$(dirname "$HEALTH")"
cat > "$HEALTH" <<JSON
{
 "checked_at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
 "scope": "box only",
 "scope_note": "This check only sees this machine. A green here means the local archive is present, recent and verifies - it does NOT mean the off-box copy in Drive is current.",
 "status": "$status",
 "reason": "$reason",
 "newest_archive": "${newest:-}",
 "newest_age_minutes": $age_min,
 "newest_bytes": ${size:-null},
 "expected_hours": $EXPECTED_HOURS,
 "grace_minutes": $GRACE_MIN,
 "sidecar": "$sidecar",
 "script_path": "/home/ubuntu/bin/mv-backup.sh",
 "script_sha256": "$SCRIPT_SHA",
}
JSON

if [ "$status" = "ok" ]; then
  echo "backup health ok: newest $(basename "$newest"), ${age_min} min old, sidecar $sidecar"
  exit 0
fi
echo "BACKUP HEALTH $status: $reason" >&2
exit 1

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
# The carry stamp: written by whatever moves an archive off the box, after its sidecar verifies and
# after the object exists at the destination. The box cannot see the destination without a credential
# at rest, so this is the question it can answer honestly: has anything left this machine lately.
CARRY_STAMP="${CARRY_STAMP:-$DEST/.last-offbox-upload.json}"
CARRY_MAX_MIN="${CARRY_MAX_MIN:-150}"

# THIS UNIT MUST ALWAYS WRITE A HEALTH FILE, INCLUDING WHEN IT DIES. Three times now it has failed
# with no output: the closed-pipe bug twice on 2026-12-22 (sort writing to a reader that had exited)
# and a `set -o pipefail` abort in the script-sha line on 2026-12-23. Patching each line with || true
# fixes the instance, not the class. So: record where we died, and write a failing health record from
# an EXIT trap if the normal path never got to write one. A check that dies silently is worse than no
# check, because the last thing in the health file still says everything was fine.
ERRLINE=""
trap 'ERRLINE=$LINENO' ERR
HEALTH_WRITTEN=0
on_exit() {
  local rc=$?
  if [ "${HEALTH_WRITTEN:-0}" -eq 0 ]; then
    mkdir -p "$(dirname "$HEALTH")" 2>/dev/null || true
    cat > "$HEALTH" 2>/dev/null <<JSON || true
{
 "checked_at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
 "scope": "box only",
 "status": "crashed",
 "reason": "the check died before writing its report (exit $rc${ERRLINE:+, line $ERRLINE})",
 "scope_note": "A crashed check proves nothing about the backup. It means this unit failed and said so, which is the only thing it can be trusted to mean."
}
JSON
  fi
}
trap on_exit EXIT

now=$(date +%s)
newest=""
if [ -d "$DEST" ]; then
  # Sort into a file, then read the first line from that file. `... | sort -nr | head -1` looks
  # correct and is not: head exits after its one line, sort is still writing, the write lands on a
  # closed pipe, sort exits 2, and under `set -Eeuo pipefail` that aborts the whole watchdog. That is
  # how the installed copy failed at 2026-12-22T17:22:10Z ("sort: fflush failed: 'standard output':
  # Broken pipe") while the backup it was checking was healthy. A file has no reader that can close
  # early. Nothing else in this script changes.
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

# ---- did anything actually leave the machine? ----
# 150 minutes by default: measured archive-to-upload lag on 2026-12-23 was 50, 53, 52 and 53 minutes
# across four carries, so this tolerates one missed carry plus jitter and fires before a second.
carry_status="unknown"; carry_age=null; carry_uploaded=""
if [ -r "$CARRY_STAMP" ]; then
  carry_uploaded=$(sed -n 's/.*"uploaded_utc"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$CARRY_STAMP" | head -1)
  if [ -n "$carry_uploaded" ]; then
    if carry_epoch=$(date -u -d "$carry_uploaded" +%s 2>/dev/null); then
      carry_age=$(( (now - carry_epoch) / 60 ))
      if [ "$carry_age" -gt "$CARRY_MAX_MIN" ]; then carry_status="late"; else carry_status="ok"; fi
    else
      carry_status="unreadable"
    fi
  else
    carry_status="unreadable"
  fi
else
  carry_status="missing"
fi

# A carry problem is reported as the unit's own failure, so the existing OnFailure=mv-unit-alert@
# raises it the same way a stale archive does. Nothing new to wire.
if [ "$carry_status" != "ok" ] && [ "$status" = "ok" ]; then
  case "$carry_status" in
    late)       status="carry_late";    reason="nothing has been carried off the box for ${carry_age} minutes, limit ${CARRY_MAX_MIN}" ;;
    missing)    status="carry_missing"; reason="no carry stamp at $CARRY_STAMP: no upload has ever been recorded from this machine" ;;
    unreadable) status="carry_unreadable"; reason="carry stamp at $CARRY_STAMP has no readable uploaded_utc" ;;
  esac
fi

# ---- has the alert record actually been read? ----
# mv-unit-alert@ writes one <stamp>-<unit>.txt here when a unit fails. A lane that is not on this
# box reads that record and touches a .acked marker beside each alert it has read, so the record
# carries its own proof of a read and this check needs no stamp of its own to go stale.
#
# What it reports is how long the OLDEST UNREAD alert has been waiting, and two decisions are worth
# keeping:
#  * No unread alert is healthy, however old the last read is. A record nobody has opened for a week
#    is empty, and an empty record cannot hurt anyone; a full one can. Only the second is a failure.
#  * This watchdog's own alerts are counted and aged here but never promote to failure. Its failure
#    is what writes them, so failing on their being unread would loop every timer tick once the
#    reader is dead - a monitor that shouts at itself. They are still in the health file, which the
#    courier carries off the box, so a stalled read shows up where a person looks.
ALERTS_DIR="${ALERTS_DIR:-/var/lib/manavivaha/alerts}"
ALERT_MAX_MIN="${ALERT_MAX_MIN:-150}"
alert_last_read_age=null; alert_last_read_show="never"
alert_unread_count=0; alert_oldest_unread_age=null; alert_foreign_unread_age=null
alert_newest=""
if [ -d "$ALERTS_DIR" ]; then
  alisting=$(mktemp) || exit 1
  find "$ALERTS_DIR" -maxdepth 1 -type f -name '*.txt' -printf '%T@ %f\n' 2>/dev/null | sort -n > "$alisting"
  newest_ack=$(find "$ALERTS_DIR" -maxdepth 1 -type f -name '*.acked' -printf '%T@\n' 2>/dev/null | sort -n | tail -1)
  if [ -n "$newest_ack" ]; then
    alert_last_read_age=$(( (now - ${newest_ack%.*}) / 60 ))
    alert_last_read_show="${alert_last_read_age} min ago"
  fi
  while read -r ats aname; do
    [ -z "${aname:-}" ] && continue
    alert_newest="$aname"
    [ -f "$ALERTS_DIR/$aname.acked" ] && continue
    alert_unread_count=$(( alert_unread_count + 1 ))
    aage=$(( (now - ${ats%.*}) / 60 ))
    [ "$alert_oldest_unread_age" = "null" ] && alert_oldest_unread_age=$aage
    case "$aname" in
      *mv-backup-watchdog*) : ;;
      *) [ "$alert_foreign_unread_age" = "null" ] && alert_foreign_unread_age=$aage ;;
    esac
  done < "$alisting"
  rm -f "$alisting"
fi
alert_status="ok"
[ "$alert_unread_count" -gt 0 ] && alert_status="unread"
if [ "$alert_foreign_unread_age" != "null" ] && [ "$alert_foreign_unread_age" -gt "$ALERT_MAX_MIN" ]; then
  alert_status="overdue"
fi
# Promoted the same way a late carry is: the unit's own failure, raised by the existing
# OnFailure=mv-unit-alert@. Nothing new to wire.
if [ "$alert_status" = "overdue" ] && [ "$status" = "ok" ]; then
  status="alert_unread"
  reason="an unread alert has been waiting ${alert_foreign_unread_age} minutes, limit ${ALERT_MAX_MIN}"
fi

# Which script produced the newest archive is recorded here, not inferred from a listing.
# || true, and it is a fix rather than tidiness: under set -o pipefail this assignment returns
# sha256sum's status when the file is unreadable, set -e then aborts the whole watchdog before it
# writes the health file, and the unit fails with no reason recorded. Found 2026-12-23 by running the
# box copy on a machine without /home/ubuntu/bin/mv-backup.sh: it exited 1 and wrote nothing.
SCRIPT_SHA=$(sha256sum /home/ubuntu/bin/mv-backup.sh 2>/dev/null | cut -d" " -f1 || true)

mkdir -p "$(dirname "$HEALTH")"
HEALTH_WRITTEN=1
cat > "$HEALTH" <<JSON
{
 "checked_at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
 "scope": "box only",
 "scope_note": "This check only sees this machine. A green here means the local archive is present, recent and verifies, and that something wrote a recent carry stamp - it does NOT mean the destination holds it. Nothing on this machine uploads: the stamp is written by whatever runs the carry, and a carry that failed without writing one looks the same as one that never started.",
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
 "offbox": {
  "stamp": "$CARRY_STAMP",
  "uploaded_utc": "${carry_uploaded:-}",
  "age_minutes": $carry_age,
  "status": "$carry_status",
  "limit_minutes": $CARRY_MAX_MIN
 },
 "alerts": {
  "dir": "$ALERTS_DIR",
  "newest_alert": "${alert_newest:-}",
  "last_read_age_minutes": $alert_last_read_age,
  "unread_count": $alert_unread_count,
  "oldest_unread_age_minutes": ${alert_oldest_unread_age},
  "oldest_unread_not_self_age_minutes": ${alert_foreign_unread_age},
  "status": "$alert_status",
  "limit_minutes": $ALERT_MAX_MIN,
  "note": "A read is proved by a .acked marker beside each alert, not by a stamp this script keeps. No unread alert is healthy however old the last read is. This watchdog's own alerts are counted but never promote to failure, because its failure is what writes them."
 }
}
JSON

if [ "$status" = "ok" ]; then
  echo "backup health ok: newest $(basename "$newest"), ${age_min} min old, sidecar $sidecar; last carry ${carry_age} min ago; alerts ${alert_unread_count} unread, last read ${alert_last_read_show}"
  exit 0
fi
echo "BACKUP HEALTH $status: $reason" >&2
exit 1

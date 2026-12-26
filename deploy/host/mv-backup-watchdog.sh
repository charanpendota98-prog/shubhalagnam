#!/usr/bin/env bash
# Proves three things, and keeps them apart: that the hourly archive was actually made, that what was
# made has left the machine, and that the alert record has been read.
#
# WHY THIS CHANGED ON 2026-12-25
# The carry check watched only the AGE OF THE STAMP, with a 150-minute limit, while archives are made
# hourly. So it tolerated two consecutive missed hours before it said anything: at the first miss the
# stamp was about 60 minutes old and this check stayed green. Two archives, data-20261225T031947Z and
# data-20261225T041514Z, existed only on the box for over an hour and the deploy-prep lane found them,
# not this check. A watchdog that cannot see the first miss is not watching.
#
# What was added to the installed copy, and nothing else was taken away from it:
#
#  1. THE NUMBER. CARRY_MAX_MIN 150 -> 90. Tuned to the ARCHIVE interval (60 minutes) plus a margin,
#     not to the carry cadence, because the archive is the thing at risk. A single missed hour fires.
#  2. THE CHECK THAT NEEDS NO ARITHMETIC. List the archives on the box and compare them, by name, to
#     the archives known to have been carried off it. The stamp is a claim about the last success; the
#     difference between the two listings is the actual state, and the two disagreeing IS the failure.
#     A stamp 5 minutes old with a 3-hour-old archive still sitting here is a carry that skipped, and
#     no age threshold can see that.
#  3. THE ARCHIVE-AGE LIMIT. 6 hours plus 45 minutes of grace was 405 minutes, six missed hourly
#     archives before this said anything. Now 2 hours plus 30 (150 minutes): the second consecutive
#     miss fires. Six missed hours silently is worse than one missed carry, because a carry can be
#     retried and an archive that was never made cannot.
#  4. TWO RECORDS OF A REPAIR. When the carrier keeps a carry log, a catch-up compares what this check
#     had flagged with what the carrier says it carried, and the health file says whether they agree.
#
# THE EPOCH, and it is the reason the listing can be trusted rather than flooding: the carry log opens
# with a header line, "# epoch <utc> <archive-name>", written once and never rewritten, and this check
# compares only archives created AFTER that instant. The box keeps about 96 archives; a log started
# today cannot name what left the box last week, so anything older than the epoch is UNKNOWN - not
# counted as behind and not counted as carried. A set comparison that does not say where its set starts
# is the same class of claim as a green check that does not say what it looked at, so the health file
# carries carried_set_epoch beside carried_set_source, and says how many archives fell before it.
#
# exit 0 = healthy, 1 = stale or broken (systemd marks the unit failed either way)
set -Eeuo pipefail

DEST="${DEST:-/home/ubuntu/backups}"
# 2026-12-25: was 6 hours + 45 grace, i.e. 405 minutes, six missed hourly archives. Two hours plus
# 30 minutes of grace fires on the second consecutive miss and still leaves an hour of slack over a
# 60-minute timer.
EXPECTED_HOURS="${EXPECTED_HOURS:-2}"
GRACE_MIN="${GRACE_MIN:-30}"
MIN_BYTES="${MIN_BYTES:-1000000}"
HEALTH="${HEALTH:-$DEST/backup-health.json}"
# The carry stamp: written by whatever moves an archive off the box, after its sidecar verifies and
# after the object exists at the destination. The box cannot see the destination without a credential
# at rest, so this is the question it can answer honestly: has anything left this machine lately.
CARRY_STAMP="${CARRY_STAMP:-$DEST/.last-offbox-upload.json}"
# The carry log, written by the same carrier: a header line "# epoch <utc> <archive-name>", then one
# "<utc> <archive-name>" line per carried archive, appended and never rewritten. Missing file is
# tolerated; the check then falls back to the stamp and says so in carried_set_source.
CARRY_LOG="${CARRY_LOG:-$DEST/.offbox-carry.log}"
# 2026-12-25: was 150. Archives are hourly; 90 minutes is the archive interval plus half of it again,
# so one missed carry crosses the line within one check period of the miss.
CARRY_MAX_MIN="${CARRY_MAX_MIN:-90}"
# An archive on the box that is not in the carried set and is older than this is a finding on its own,
# whatever the stamp says. Two hours: one missed carry plus the time a person needs to notice and act.
BACKLOG_MAX_MIN="${BACKLOG_MAX_MIN:-120}"
# What the last run saw, so a repair can be named instead of passing as a quiet hour.
STATE="${STATE:-$DEST/.backup-watchdog-state.json}"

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

is_num() { case "${1:-}" in ''|*[!0-9]*) return 1 ;; *) return 0 ;; esac; }

# The archive's own name carries its creation time, which is the reading we want: an mtime can be moved
# by a copy, the name cannot.
name_epoch() {
  local n="$1" s
  s=$(sed -n 's/^data-\([0-9]\{8\}T[0-9]\{6\}Z\).*/\1/p' <<<"$n")
  [ -n "$s" ] || return 1
  date -u -d "${s:0:4}-${s:4:2}-${s:6:2}T${s:9:2}:${s:11:2}:${s:13:2}Z" +%s 2>/dev/null || return 1
}

now=$(date +%s)
newest=""; newest_name=""
archives=()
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
  while read -r _mt p; do
    [ -n "${p:-}" ] || continue
    archives+=("$(basename "$p")")
  done < "$listing"
  rm -f "$listing"
  if [ -n "$newest" ]; then newest_name=$(basename "$newest"); fi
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
carry_status="unknown"; carry_age=null; carry_uploaded=""; stamped_name=""
if [ -r "$CARRY_STAMP" ]; then
  carry_uploaded=$(sed -n 's/.*"uploaded_utc"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$CARRY_STAMP" | head -1)
  stamped_name=$(sed -n 's/.*"archive"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$CARRY_STAMP" | head -1)
  if [ -n "$stamped_name" ]; then stamped_name=$(basename "$stamped_name"); fi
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

# ---- the listing against the listing: which archives here have never left? ----
carried_source="stamp_only"
if [ -r "$CARRY_LOG" ] && [ -s "$CARRY_LOG" ]; then carried_source="log"; fi
if [ -z "$stamped_name" ] && [ "$carried_source" = "stamp_only" ]; then carried_source="none"; fi

# ---- the epoch: the log opens with a header and is NOT backfilled ----
# "# epoch <utc> <archive-name>", written once and never rewritten. A fixed header rather than "the
# oldest name in the log" matters: the oldest name moves as the log grows, and an archive would fall
# out of scope without anyone choosing to drop it.
epoch_epoch=""; epoch_iso=""; epoch_source="none"; below_epoch=0
if [ "$carried_source" = "log" ]; then
  first_line=$(sed -n '1p' "$CARRY_LOG")
  case "$first_line" in
    '#'*'epoch '*)
      e_ts=$(printf '%s\n' "$first_line" | awk '{print $3}')
      if epoch_epoch=$(date -u -d "$e_ts" +%s 2>/dev/null); then epoch_source="log_header"; fi
      ;;
  esac
  if [ -z "$epoch_epoch" ]; then
    f1=${first_line%% *}
    case "$f1" in
      *T*Z|*T*:*) if epoch_epoch=$(date -u -d "$f1" +%s 2>/dev/null); then epoch_source="log_first_line (no header)"; fi ;;
    esac
  fi
  if [ -z "$epoch_epoch" ]; then
    if epoch_epoch=$(date -u -r "$CARRY_LOG" +%s 2>/dev/null); then
      epoch_source="log_mtime (no timestamp on the first line)"
    fi
  fi
  if [ -n "$epoch_epoch" ]; then epoch_iso=$(date -u -d "@$epoch_epoch" +%Y-%m-%dT%H:%M:%SZ); fi
fi

# ---- the carrier's own record ----
# A line is "<utc> <archive-name>" when the carrier stamps its appends, and a bare archive name
# otherwise; '#' lines are the header and comments. Consecutive lines sharing one timestamp are one
# carry pass, which is what a catch-up looks like from the carrier's side: several archives, one run.
carrier_entries=0; carrier_has_ts=0; carrier_newest=""; carrier_last_utc=""
carried_names=(); carrier_last=()
if [ "$carried_source" = "log" ]; then
  grp=(); cur_ts="__none__"
  while IFS= read -r line; do
    [ -n "${line:-}" ] || continue
    case "$line" in '#'*) continue ;; esac
    carrier_entries=$((carrier_entries+1))
    lts=""; ln="$line"
    case "$line" in
      *" "*)
        f1=${line%% *}
        case "$f1" in
          *T*Z|*T*:*) lts="$f1"; ln=${line##* }; carrier_has_ts=1 ;;
        esac
        ;;
    esac
    carried_names+=("$ln")
    if [ "$lts" != "$cur_ts" ]; then grp=(); cur_ts="$lts"; fi
    grp+=("$ln")
    carrier_last=("${grp[@]}")
    carrier_last_utc="$lts"
    carrier_newest="$ln"
  done < "$CARRY_LOG"
fi
carrier_last_count=${#carrier_last[@]}

in_carried() {
  local want="$1" n
  for n in "${carried_names[@]:-}"; do
    if [ "$n" = "$want" ]; then return 0; fi
  done
  return 1
}

carrier_stamp_matches="n/a"
if [ "$carried_source" = "log" ] && [ -n "$carrier_newest" ]; then
  if [ "$carrier_newest" = "$stamped_name" ]; then
    carrier_stamp_matches="yes"
  else
    carrier_stamp_matches="no (the stamp names ${stamped_name:-nothing}, the log's last line is $carrier_newest)"
  fi
fi

backlog=()
backlog_count=0; backlog_oldest=""; backlog_oldest_age=null; risk=""; archives_compared=0
if [ "$carried_source" = "none" ]; then
  # No stamp, so there is no carried set to compare against. Said plainly rather than printed as a
  # clean zero: carry_missing is already the finding.
  backlog_scope="not_run: no carry stamp, so there is no carried set to compare the box against"
else
  if [ "$carried_source" != "log" ]; then
    backlog_scope="stamp_only: the carried set is one name, so every archive on the box is compared by name; an archive skipped while a NEWER one was carried cannot be seen until the carrier keeps a carry log"
  fi
  for n in "${archives[@]}"; do
    if [ "$carried_source" = "log" ]; then
      if ne=$(name_epoch "$n"); then
        if [ -n "$epoch_epoch" ] && [ "$ne" -le "$epoch_epoch" ]; then
          below_epoch=$((below_epoch+1)); continue
        fi
      fi
      archives_compared=$((archives_compared+1))
      if ! in_carried "$n"; then backlog+=("$n"); fi
    else
      archives_compared=$((archives_compared+1))
      # Stamp-only: names are UTC stamps, so "newer than the newest carried archive" is exactly "not
      # carried". This catches the case that happened - the carrier carried 021538 while 031947 and
      # 041514 were newer.
      if [[ "$n" > "$stamped_name" ]]; then backlog+=("$n"); fi
    fi
  done
  backlog_count=${#backlog[@]}
  if [ "$carried_source" = "log" ]; then
    backlog_scope="log: archives created after ${epoch_iso:-an unknown epoch} are compared against the carry log; ${below_epoch} older archive(s) are not compared at all"
  fi
  if [ "$backlog_count" -gt 0 ]; then
    backlog_oldest="${backlog[$((backlog_count-1))]}"
    if ep=$(name_epoch "$backlog_oldest"); then
      backlog_oldest_age=$(( (now - ep) / 60 ))
      if [ "$backlog_oldest_age" -lt 0 ]; then backlog_oldest_age=0; fi
      risk="$backlog_oldest exists only on the box, ${backlog_oldest_age} minutes old, ${backlog_count} archive(s) behind"
    else
      risk="$backlog_oldest exists only on the box, ${backlog_count} archive(s) behind"
    fi
  fi
fi

# ---- catch-up, recorded rather than hidden ----
prev_status=""; prev_backlog=0; prev_oldest=""; prev_oldest_age=""; prev_names=()
if [ -r "$STATE" ]; then
  prev_status=$(sed -n 's/.*"status"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$STATE" | head -1)
  prev_backlog=$(sed -n 's/.*"backlog_count"[[:space:]]*:[[:space:]]*\([0-9]*\).*/\1/p' "$STATE" | head -1)
  prev_oldest=$(sed -n 's/.*"backlog_oldest"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$STATE" | head -1)
  prev_oldest_age=$(sed -n 's/.*"backlog_oldest_age_minutes"[[:space:]]*:[[:space:]]*\([0-9]*\).*/\1/p' "$STATE" | head -1)
  prev_names_str=$(sed -n 's/.*"backlog_names"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$STATE" | head -1)
  if [ -n "${prev_names_str:-}" ]; then read -r -a prev_names <<<"$prev_names_str"; fi
fi
if ! is_num "$prev_backlog"; then prev_backlog=0; fi
catchup=""; catchup_count=0; catchup_agreement="n/a"
case "$prev_status" in
  carry_*)
    if [ "$prev_backlog" -gt 0 ] && [ "$backlog_count" -eq 0 ]; then
      catchup_count=$prev_backlog
      catchup="caught up: ${prev_backlog} archive(s) that existed only on the box are now carried"
      if [ -n "$prev_oldest" ]; then
        catchup="$catchup; the oldest, $prev_oldest, was ${prev_oldest_age:-unknown} minutes old when this check last flagged it"
      fi
      # Two records of one repair: what this check flagged, and what the carrier says it carried.
      if [ "$carrier_entries" -eq 0 ]; then
        catchup_agreement="unknown: the carrier keeps no carry log at $CARRY_LOG, so the only record of this repair is this check's"
      elif [ "$carrier_has_ts" -eq 0 ]; then
        catchup_agreement="unknown: the carry log has no timestamps, so one carry pass cannot be told from two separate runs"
      elif [ "${#prev_names[@]}" -eq 0 ]; then
        catchup_agreement="unknown: the previous run did not record which archives were behind"
      else
        prev_sorted=$(printf '%s\n' "${prev_names[@]}" | sort | tr '\n' ' ')
        carrier_sorted=$(printf '%s\n' "${carrier_last[@]}" | sort | tr '\n' ' ')
        if [ "$prev_sorted" = "$carrier_sorted" ]; then
          catchup_agreement="yes: the carrier's last pass (${carrier_last_utc:-no timestamp}) records exactly the ${prev_backlog} archive(s) this check had flagged"
        else
          catchup_agreement="no: this check flagged ${prev_backlog} (${prev_sorted% }), the carrier's last pass (${carrier_last_utc:-no timestamp}) records ${carrier_last_count} (${carrier_sorted% })"
        fi
      fi
    fi
    ;;
esac

# A carry problem is reported as the unit's own failure, so the existing OnFailure=mv-unit-alert@
# raises it the same way a stale archive does. Nothing new to wire.
if [ "$status" = "ok" ]; then
  if [ "$backlog_count" -gt 0 ] && is_num "$backlog_oldest_age" && [ "$backlog_oldest_age" -gt "$BACKLOG_MAX_MIN" ]; then
    status="carry_backlog"
    reason="$risk (backlog limit ${BACKLOG_MAX_MIN} minutes)"
  else
    case "$carry_status" in
      late)
        status="carry_late"
        if [ -n "$risk" ]; then
          reason="the last recorded carry is ${carry_age} minutes old, limit ${CARRY_MAX_MIN}; $risk"
        elif [ -n "$newest_name" ]; then
          reason="nothing has been carried off the box for ${carry_age} minutes, limit ${CARRY_MAX_MIN}; the newest archive here is $newest_name, ${age_min} minutes old"
        else
          reason="nothing has been carried off the box for ${carry_age} minutes, limit ${CARRY_MAX_MIN}"
        fi
        ;;
      missing)    status="carry_missing"; reason="no carry stamp at $CARRY_STAMP: no upload has ever been recorded from this machine" ;;
      unreadable) status="carry_unreadable"; reason="carry stamp at $CARRY_STAMP has no readable uploaded_utc" ;;
    esac
  fi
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

# State for the next run: what this one saw, so a repair can be named instead of passing as a quiet
# hour. Written before the health file so a crash between the two still leaves the backlog on record.
if mkdir -p "$(dirname "$STATE")" 2>/dev/null; then
  cat > "$STATE.tmp" 2>/dev/null <<JSON || true
{
 "at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
 "status": "$status",
 "backlog_count": $backlog_count,
 "backlog_oldest": "$backlog_oldest",
 "backlog_oldest_age_minutes": ${backlog_oldest_age},
 "backlog_names": "${backlog[*]:-}",
 "carried_set_source": "$carried_source",
 "carried_set_epoch": "${epoch_iso:-none}",
 "carry_age_minutes": $carry_age
}
JSON
  mv -f "$STATE.tmp" "$STATE" 2>/dev/null || true
fi

mkdir -p "$(dirname "$HEALTH")"
HEALTH_WRITTEN=1
cat > "$HEALTH" <<JSON
{
 "checked_at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
 "scope": "box only",
 "scope_note": "This check only sees this machine. A green here means the local archive is present, recent and verifies, that something wrote a recent carry stamp, and that no archive on this machine has been waiting more than the backlog limit to leave it. It does NOT mean the destination holds it. Nothing on this machine uploads: the stamp is written by whatever runs the carry, and a carry that failed without writing one looks the same as one that never started - the listing comparison closes that only from carried_set_epoch forward, and archives created at or before it are UNKNOWN rather than counted either way.",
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
 "catchup": "$catchup",
 "catchup_archives": $catchup_count,
 "catchup_agreement": "$catchup_agreement",
 "offbox": {
  "stamp": "$CARRY_STAMP",
  "uploaded_utc": "${carry_uploaded:-}",
  "age_minutes": $carry_age,
  "status": "$carry_status",
  "limit_minutes": $CARRY_MAX_MIN,
  "stamped_archive": "$stamped_name",
  "carry_log": "$CARRY_LOG",
  "carried_set_source": "$carried_source",
  "carried_set_epoch": "${epoch_iso:-none}",
  "carried_set_epoch_source": "$epoch_source",
  "archives_on_box": ${#archives[@]},
  "archives_compared": $archives_compared,
  "below_epoch_not_compared": $below_epoch,
  "backlog_count": $backlog_count,
  "backlog_oldest": "$backlog_oldest",
  "backlog_oldest_age_minutes": $backlog_oldest_age,
  "backlog_limit_minutes": $BACKLOG_MAX_MIN,
  "backlog_scope": "$backlog_scope",
  "carrier": {
   "log": "$CARRY_LOG",
   "entries": $carrier_entries,
   "has_timestamps": $( [ "$carrier_has_ts" -eq 1 ] && echo true || echo false ),
   "newest_logged": "$carrier_newest",
   "last_pass_utc": "$carrier_last_utc",
   "last_pass_count": $carrier_last_count,
   "last_pass_archives": "$(printf '%s ' "${carrier_last[@]:-}" | sed 's/ $//')",
   "stamp_matches_log": "$carrier_stamp_matches"
  }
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
  echo "backup health ok: newest ${newest_name:-none}, ${age_min} min old, sidecar $sidecar; last carry ${carry_age} min ago; ${backlog_count} archive(s) behind of ${archives_compared} compared (carried_set_source=${carried_source})${catchup:+; $catchup}; alerts ${alert_unread_count} unread, last read ${alert_last_read_show}"
  if [ "$catchup_agreement" != "n/a" ]; then echo "CATCH-UP RECORDS: $catchup_agreement"; fi
  exit 0
fi
echo "BACKUP HEALTH $status: $reason" >&2
if [ -n "$catchup" ]; then echo "NOTE (not the verdict): $catchup" >&2; fi
if [ "$catchup_agreement" != "n/a" ]; then echo "CATCH-UP RECORDS: $catchup_agreement" >&2; fi
exit 1

#!/usr/bin/env bash
# mv-offbox-stamp-check.sh - raise a voice when the newest archive has not left the machine.
#
# WHY THIS EXISTS
# On 2026-12-23 the box had five timers and none of them uploaded anything: the archive was written
# and encrypted hourly on the box, and the last mile - getting it off the machine - was done by an
# agent noticing. Two lanes happened to notice that night. On a quiet night nobody does, and that is
# the night it matters. This check closes the part of that gap that needs no new credential and no
# new destination: it notices.
#
# WHAT IT READS
# A stamp file written by whatever performs the upload, one JSON object:
#   {"archive":"data-20261223T081718Z.tar.gz.enc","uploaded_utc":"2026-12-23T09:10:04Z","sha256":"..."}
# The box cannot see Drive without a credential at rest, which is a decision that belongs to the
# owner, so the box does not try: it trusts a stamp that the uploader writes and it complains when
# the stamp is old. That is honest - it detects "nothing has been carried for N minutes", not "the
# last carry failed". The uploader must write the stamp; that is the one line this needs from it.
#
# EXIT CODES
#   0  the stamp is inside the threshold: an archive left the box recently.
#   1  the stamp is older than the threshold: nothing has been carried for too long.
#   2  no stamp, or an unreadable one: no upload has ever been recorded, which is a louder fact than
#      a late one, not a quieter one.
# Both 1 and 2 fail the unit, and the unit's OnFailure raises the same alert the other units raise.
#
# THRESHOLD
# 150 minutes by default. Measured archive-to-upload lag on 2026-12-23 across four carries: 50, 53,
# 52 and 53 minutes. So 150 is about three normal cycles: it tolerates one missed carry and the
# jitter around it, and it fires before a second miss. One hour would cry on every normal cycle;
# six hours is the same as nobody noticing.
set -u

STAMP="${STAMP_FILE:-/home/ubuntu/backups/.last-offbox-upload.json}"
THRESHOLD_MIN="${THRESHOLD_MINUTES:-150}"
NOW_OVERRIDE="${NOW:-}"

usage() {
  cat >&2 <<'USAGE'
usage: mv-offbox-stamp-check.sh [--stamp PATH] [--threshold-minutes N] [--now ISO8601Z] [--selftest]
USAGE
}

check() {
  local stamp="$1" threshold="$2" now="${3:-}"
  if [ ! -r "$stamp" ]; then
    echo "NO UPLOAD HAS EVER BEEN RECORDED: no stamp at $stamp."
    echo "  NOTHING ON THE BOX UPLOADS ARCHIVES. The archive is written and encrypted here hourly and then stays here until something outside the box carries it. This is not a late carry; it is a missing step."
    return 2
  fi
  local uploaded age_min
  uploaded=$(sed -n 's/.*"uploaded_utc"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$stamp" | head -1)
  if [ -z "$uploaded" ]; then
    echo "UNREADABLE STAMP: $stamp has no uploaded_utc field."
    return 2
  fi
  local now_epoch up_epoch
  now_epoch=$(date -u -d "${now:-now}" +%s 2>/dev/null) || { echo "BAD --now: ${now:-}"; return 2; }
  up_epoch=$(date -u -d "$uploaded" +%s 2>/dev/null) || { echo "UNREADABLE STAMP: uploaded_utc '$uploaded' is not a timestamp"; return 2; }
  age_min=$(( (now_epoch - up_epoch) / 60 ))
  if [ "$age_min" -lt 0 ]; then
    echo "UNREADABLE STAMP: uploaded_utc '$uploaded' is in the future."
    return 2
  fi
  echo "last recorded carry: $uploaded, ${age_min} minutes ago (threshold ${threshold})"
  if [ "$age_min" -gt "$threshold" ]; then
    echo "NOTHING HAS BEEN CARRIED OFF THE BOX FOR ${age_min} MINUTES, past the ${threshold}-minute threshold."
    echo "  NOTHING ON THE BOX UPLOADS ARCHIVES: no unit, timer, cron or script on this machine moves an archive off it. Whatever normally carries one has not run, and every hour it does not run adds one more archive that exists only here."
    return 1
  fi
  echo "OK: an archive left the box ${age_min} minutes ago. This is the stamp the uploader wrote, not a check of the destination."
  return 0
}

selftest() {
  local fails=0 tmp
  tmp=$(mktemp -d /tmp/mv-stamp-selftest-XXXXXX)
  t() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fails=$((fails+1)); fi; }
  printf '{"archive":"data-x.tar.gz.enc","uploaded_utc":"2026-12-23T09:00:00Z"}\n' > "$tmp/fresh"
  printf '{"archive":"data-x.tar.gz.enc","uploaded_utc":"2026-12-23T04:00:00Z"}\n' > "$tmp/stale"
  printf '{"archive":"data-x.tar.gz.enc"}\n' > "$tmp/nofield"
  printf '{"archive":"data-x.tar.gz.enc","uploaded_utc":"2026-12-23T10:00:00Z"}\n' > "$tmp/future"
  printf '{"archive":"data-x.tar.gz.enc","uploaded_utc":"2026-12-23T06:30:00Z"}\n' > "$tmp/exact"
  printf '{"archive":"data-x.tar.gz.enc","uploaded_utc":"2026-12-23T06:29:00Z"}\n' > "$tmp/onepast"

  t "a recent carry passes" 'check "$tmp/fresh" 150 2026-12-23T09:30:00Z >/dev/null; [ $? -eq 0 ]'
  t "a stale carry fails" 'check "$tmp/stale" 150 2026-12-23T09:30:00Z >/dev/null; [ $? -eq 1 ]'
  t "a missing stamp is exit 2, not a pass" 'check "$tmp/none" 150 2026-12-23T09:30:00Z >/dev/null; [ $? -eq 2 ]'
  t "a stamp with no uploaded_utc is exit 2" 'check "$tmp/nofield" 150 2026-12-23T09:30:00Z >/dev/null; [ $? -eq 2 ]'
  t "a future stamp is exit 2" 'check "$tmp/future" 150 2026-12-23T09:30:00Z >/dev/null; [ $? -eq 2 ]'
  t "exactly at the threshold passes" 'check "$tmp/exact" 150 2026-12-23T09:00:00Z >/dev/null; [ $? -eq 0 ]'
  t "one minute past the threshold fails" 'check "$tmp/onepast" 150 2026-12-23T09:00:00Z >/dev/null; [ $? -eq 1 ]'
  t "the failure says in words that nothing on the box uploads" 'check "$tmp/stale" 150 2026-12-23T09:30:00Z | grep -q "NOTHING ON THE BOX UPLOADS ARCHIVES"'
  t "the missing-stamp case says it too" 'check "$tmp/none" 150 2026-12-23T09:30:00Z | grep -q "NOTHING ON THE BOX UPLOADS ARCHIVES"'
  rm -rf "$tmp"
  if [ "$fails" -eq 0 ]; then echo "SELFTEST PASSED"; return 0; else echo "SELFTEST FAILED ($fails)"; return 1; fi
}

while [ $# -gt 0 ]; do
  case "$1" in
    --stamp) STAMP="$2"; shift 2 ;;
    --threshold-minutes) THRESHOLD_MIN="$2"; shift 2 ;;
    --now) NOW_OVERRIDE="$2"; shift 2 ;;
    --selftest) selftest; exit $? ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done

check "$STAMP" "$THRESHOLD_MIN" "$NOW_OVERRIDE"
exit $?

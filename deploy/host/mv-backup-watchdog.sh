#!/usr/bin/env bash
# Proves the scheduled backup actually happened, rather than that the timer is configured.
# Compares the newest encrypted archive's age against the expected interval, verifies its
# sidecar, and fails if any unencrypted archive is sitting in the backup directory.
# Writes a health file next to the archives so the off-box courier can alert on it.
#
# exit 0 = healthy, 1 = something is wrong (systemd marks the unit failed either way)
#
# What this proves and what it cannot: it proves an encrypted archive exists, is not small, is
# not old, matches its sidecar, and that nothing unencrypted is beside it. It cannot tell you the
# archive is COMPLETE - an archive missing half the media passes every check here and writes a
# health file that says ok. Completeness is answered by the restore drill and by the backup's own
# monotonic check, not by this script. Do not add "counts" here: the counts live inside the
# archive, and a health check that decrypts every archive every 30 minutes is a different tool.
set -Eeuo pipefail

SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"

DEST="${DEST:-/home/ubuntu/backups}"
# 6 was written when the backup timer ran every six hours. It runs HOURLY now, so 6 hours meant five
# missed backups before this unit said anything, and the unit is the only thing that would say
# anything. 2 hours with a 45-minute grace fails on the second consecutive missed run: late enough to
# survive one slow backup, early enough that a stopped timer is noticed the same morning.
EXPECTED_HOURS="${EXPECTED_HOURS:-2}"
GRACE_MIN="${GRACE_MIN:-45}"
MIN_BYTES="${MIN_BYTES:-1000000}"
HEALTH="${HEALTH:-$DEST/backup-health.json}"

if [ "${1:-}" = "--self-test" ]; then
  set +e
  root=$(mktemp -d /tmp/mv-watchdog-selftest-XXXXXX)
  trap 'rm -rf "$root"' EXIT
  pass=0; failn=0
  check() { if [ "$2" = 1 ]; then echo "  PASS $1"; pass=$((pass+1)); else echo "  FAIL $1"; failn=$((failn+1)); fi; }
  mkfresh() { rm -rf "$1"; mkdir -p "$1/backups/manavivaha-x"; head -c 1200000 /dev/zero > "$1/backups/manavivaha-x/data-20261220T000000Z.tar.gz.enc"; ( cd "$1/backups/manavivaha-x" && sha256sum data-20261220T000000Z.tar.gz.enc > data-20261220T000000Z.tar.gz.enc.sha256 ); }

  echo "case A: a healthy archive"
  mkfresh "$root/a"
  DEST="$root/a/backups" HEALTH="$root/a/health.json" "$SELF" >/dev/null 2>&1; rc=$?
  check "exit 0" $([ $rc -eq 0 ] && echo 1 || echo 0)
  grep -q '"status": "ok"' "$root/a/health.json" && r=1 || r=0
  check "health says ok" $r

  echo "case B: no archive at all"
  rm -rf "$root/b"; mkdir -p "$root/b/backups"
  DEST="$root/b/backups" HEALTH="$root/b/health.json" "$SELF" >/dev/null 2>&1; rc=$?
  check "exit 1" $([ $rc -ne 0 ] && echo 1 || echo 0)
  grep -q '"status": "missing"' "$root/b/health.json" && r=1 || r=0
  check "health says missing" $r

  echo "case C: an archive too small to be one"
  mkfresh "$root/c"; head -c 1000 /dev/zero > "$root/c/backups/manavivaha-x/data-20261220T000000Z.tar.gz.enc"; ( cd "$root/c/backups/manavivaha-x" && sha256sum data-20261220T000000Z.tar.gz.enc > data-20261220T000000Z.tar.gz.enc.sha256 )
  DEST="$root/c/backups" HEALTH="$root/c/health.json" "$SELF" >/dev/null 2>&1; rc=$?
  check "exit 1" $([ $rc -ne 0 ] && echo 1 || echo 0)
  grep -q '"status": "truncated"' "$root/c/health.json" && r=1 || r=0
  check "health says truncated" $r

  echo "case D: an archive older than the interval"
  mkfresh "$root/d"; touch -d '2 days ago' "$root/d/backups/manavivaha-x/data-20261220T000000Z.tar.gz.enc"
  DEST="$root/d/backups" HEALTH="$root/d/health.json" "$SELF" >/dev/null 2>&1; rc=$?
  check "exit 1" $([ $rc -ne 0 ] && echo 1 || echo 0)
  grep -q '"status": "stale"' "$root/d/health.json" && r=1 || r=0
  check "health says stale" $r

  echo "case E: a sidecar that does not match"
  mkfresh "$root/e"; printf 'tampered' >> "$root/e/backups/manavivaha-x/data-20261220T000000Z.tar.gz.enc"
  DEST="$root/e/backups" HEALTH="$root/e/health.json" "$SELF" >/dev/null 2>&1; rc=$?
  check "exit 1" $([ $rc -ne 0 ] && echo 1 || echo 0)
  grep -q '"status": "checksum"' "$root/e/health.json" && r=1 || r=0
  check "health says checksum" $r

  echo "case F: a plaintext archive beside a healthy encrypted one"
  mkfresh "$root/f"; printf 'PLAIN' > "$root/f/backups/manavivaha-x/data-20261219T000000Z.tar.gz"
  DEST="$root/f/backups" HEALTH="$root/f/health.json" "$SELF" >/dev/null 2>&1; rc=$?
  check "exit 1 even though the encrypted archive is healthy" $([ $rc -ne 0 ] && echo 1 || echo 0)
  grep -q '"status": "plaintext"' "$root/f/health.json" && r=1 || r=0
  check "health says plaintext" $r
  grep -q 'data-20261219T000000Z.tar.gz' "$root/f/health.json" && r=1 || r=0
  check "and names the file" $r

  echo "case G: a plaintext archive is not accepted as the newest backup"
  rm -rf "$root/g"; mkdir -p "$root/g/backups/manavivaha-old" "$root/g/backups/manavivaha-new"
  head -c 1200000 /dev/zero > "$root/g/backups/manavivaha-old/data-20261219T000000Z.tar.gz.enc"
  ( cd "$root/g/backups/manavivaha-old" && sha256sum data-20261219T000000Z.tar.gz.enc > data-20261219T000000Z.tar.gz.enc.sha256 )
  touch -d '2 days ago' "$root/g/backups/manavivaha-old/data-20261219T000000Z.tar.gz.enc"
  printf 'PLAIN' > "$root/g/backups/manavivaha-new/data-20261220T000000Z.tar.gz"
  DEST="$root/g/backups" HEALTH="$root/g/health.json" "$SELF" >/dev/null 2>&1; rc=$?
  check "exit 1: the stale encrypted archive is still judged, not hidden by a newer plaintext one" $([ $rc -ne 0 ] && echo 1 || echo 0)
  grep -q 'stale' "$root/g/health.json" && r=1 || r=0
  check "and the staleness is reported" $r

  echo "self-test: $pass passed, $failn failed"
  [ "$failn" -eq 0 ]
  exit $?
fi

now=$(date +%s)
newest=""
plaintext=""
if [ -d "$DEST" ]; then
  # Only encrypted archives count as backups. A plaintext one is a failure in its own right, and
  # it must never be allowed to stand in as "the newest archive" and be judged as if it were one.
  newest=$(find "$DEST" -maxdepth 2 -type f -name 'data-*.tar.gz.enc' -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -1 | cut -d' ' -f2-)
  plaintext=$(find "$DEST" -maxdepth 2 -type f -name 'data-*.tar.gz' -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -1 | cut -d' ' -f2-)
fi

status="ok"; reason=""
age_min=null; size=null; sidecar="none"
problems=()

if [ -n "$plaintext" ]; then
  problems+=("unencrypted archive present: $plaintext")
  status="plaintext"
fi

if [ -z "$newest" ]; then
  problems+=("no encrypted archive found under $DEST")
  [ "$status" = "ok" ] && status="missing"
else
  size=$(stat -c%s "$newest")
  age_min=$(( (now - $(stat -c%Y "$newest")) / 60 ))
  limit=$(( EXPECTED_HOURS * 60 + GRACE_MIN ))
  if [ "$size" -lt "$MIN_BYTES" ]; then
    problems+=("newest archive is truncated: only $size bytes")
    [ "$status" = "ok" ] && status="truncated"
  elif [ "$age_min" -gt "$limit" ]; then
    problems+=("newest archive is stale: ${age_min} minutes old, limit ${limit}")
    [ "$status" = "ok" ] && status="stale"
  fi
  # sha256sum -c reads the filename recorded inside the sidecar and hashes that file. That is safe
  # here because this sidecar was written by the backup beside this archive with this name, so the
  # named file is the file. It is the same shape as the restore bug of 20 December, not the same
  # defect: do not "fix" it by hand without keeping the name-to-file binding.
  if [ -f "$newest.sha256" ]; then
    if ( cd "$(dirname "$newest")" && sha256sum -c "$(basename "$newest").sha256" > /dev/null 2>&1 ); then
      sidecar="verified"
    else
      sidecar="FAILED"
      problems+=("sidecar does not verify for $(basename "$newest")")
      [ "$status" = "ok" ] && status="checksum"
    fi
  else
    sidecar="absent"
    problems+=("no sidecar for $(basename "$newest")")
    [ "$status" = "ok" ] && status="checksum"
  fi
fi

reason=$(printf '%s; ' ${problems[@]+"${problems[@]}"} 2>/dev/null | sed 's/; $//')

mkdir -p "$(dirname "$HEALTH")"
cat > "$HEALTH" <<JSON
{
 "checked_at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
 "status": "$status",
 "reason": "$reason",
 "newest_archive": "${newest:-}",
 "plaintext_archive": "${plaintext:-}",
 "newest_age_minutes": $age_min,
 "newest_bytes": ${size:-null},
 "expected_hours": $EXPECTED_HOURS,
 "grace_minutes": $GRACE_MIN,
 "sidecar": "$sidecar"
}
JSON

if [ "$status" = "ok" ]; then
  echo "backup health ok: newest $(basename "$newest"), ${age_min} min old, sidecar $sidecar"
  exit 0
fi
echo "BACKUP HEALTH $status: $reason" >&2
exit 1

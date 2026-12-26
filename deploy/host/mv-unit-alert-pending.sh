#!/usr/bin/env bash
# List recorded unit failures that nobody has acknowledged. Exit 1 when there are any, 0 when
# there are none, so any agent's existing routine can call it and get a verdict rather than a
# file to read. This is the consumer side of mv-unit-alert.sh: a record nobody reads is the same
# silence with more steps.
#
#   mv-unit-alert-pending.sh            # human-readable, exit 1 if anything is pending
#   mv-unit-alert-pending.sh --ack PATH # mark one report as seen
set -Eeuo pipefail
STATE="${ALERT_DIR:-/var/lib/manavivaha/alerts}"
INDEX="$STATE/index.log"

if [ "${1:-}" = "--ack" ]; then
  p="${2:?usage: mv-unit-alert-pending.sh --ack <report-path>}"
  [ -f "$p" ] || { echo "no such report: $p" >&2; exit 2; }
  touch "$p.acked"
  echo "acknowledged: $p"
  exit 0
fi

[ -f "$INDEX" ] || { echo "no alerts recorded"; exit 0; }
pending=0
while read -r stamp unit path; do
  [ -n "${path:-}" ] || continue
  [ -f "$path.acked" ] && continue
  printf '%s  %s  %s\n' "$stamp" "$unit" "$path"
  pending=$((pending+1))
done < "$INDEX"
if [ "$pending" -eq 0 ]; then
  echo "no unacknowledged unit failures"
  exit 0
fi
echo "PENDING: $pending unacknowledged unit failure(s)"
exit 1

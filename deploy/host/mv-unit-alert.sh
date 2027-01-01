#!/usr/bin/env bash
# Record a failed systemd unit somewhere that survives journal rotation. Invoked by
# mv-unit-alert@.service through OnFailure=, or by hand:
#
#   mv-unit-alert.sh mv-plaintext-sweep.service
#
# Why this exists: on 20 December mv-plaintext-sweep.service sat failed for eight hours and the
# reason was already gone from the journal, because journald rotated past it. A failure whose only
# record is the journal has a shelf life measured in hours. This writes a file that does not
# rotate and keeps an index.
#
# There is deliberately no delivery branch here. Nothing on this box can reach a person: it has no
# mail, no webhook and no uploader, and a hook that nobody ever set was a seam with nothing on the
# far side - it read as coverage that did not exist. Delivery happens outside the box, where the
# queue is read every hour and an unacknowledged report is escalated. The record this writes is
# what that reader depends on, so keep the file and the index shape stable.
set -Eeuo pipefail

UNIT="${1:?usage: mv-unit-alert.sh <unit-name>}"
STATE="${ALERT_DIR:-/var/lib/manavivaha/alerts}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$STATE"
chmod 700 "$STATE" 2>/dev/null || true

report="$STATE/$STAMP-$UNIT.txt"
# Collecting evidence must never be what fails: a probe that errors is recorded as an error line.
set +e
{
  echo "unit: $UNIT"
  echo "detected_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "host: $(hostname 2>/dev/null || echo unknown)"
  echo "systemctl show:"
  if command -v systemctl >/dev/null 2>&1; then
    systemctl show "$UNIT" -p ActiveState -p SubState -p Result -p ExecMainStatus -p ExecMainCode -p NRestarts 2>&1 | sed 's/^/  /'
  else
    echo "  systemctl not available here"
  fi
  echo "journal (last 200 lines; this is the part that may already be gone):"
  if command -v journalctl >/dev/null 2>&1; then
    journalctl -u "$UNIT" -n 200 --no-pager 2>&1 | sed 's/^/  /' || echo "  journal unreadable"
  else
    echo "  journalctl not available here"
  fi
} > "$report" 2>&1
set -e
chmod 600 "$report"

printf '%s %s %s\n' "$STAMP" "$UNIT" "$report" >> "$STATE/index.log"

echo "unit failure recorded: $report"
echo "alerts recorded in total: $(grep -c . "$STATE/index.log" 2>/dev/null || echo 0)"

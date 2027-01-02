#!/usr/bin/env bash
# Record a failed systemd unit somewhere that survives journal rotation, and push it if a channel
# is configured. Invoked by mv-unit-alert@.service through OnFailure=, or by hand:
#
#   mv-unit-alert.sh mv-plaintext-sweep.service
#
# Why this exists: on 20 December mv-plaintext-sweep.service sat failed for eight hours and the
# reason was already gone from the journal, because journald rotated past it. A failure whose only
# record is the journal has a shelf life measured in hours. This writes a file that does not
# rotate, keeps an index, and gives a hook point for a channel that reaches a person.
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

# ALERT_HOOK is the delivery point. It is a command that receives the report path as $1. Left
# unset, this script records and prints and nothing else: a record nobody reads is still better
# than a record that no longer exists, and the hook is where a channel gets attached once someone
# decides which channel and whose account it speaks from.
if [ -n "${ALERT_HOOK:-}" ]; then
  if [ -x "$ALERT_HOOK" ]; then
    "$ALERT_HOOK" "$report" || echo "WARNING: alert hook failed: $ALERT_HOOK" >&2
  else
    echo "WARNING: ALERT_HOOK is set but not executable: $ALERT_HOOK" >&2
  fi
fi

echo "unit failure recorded: $report"
echo "alerts recorded in total: $(grep -c . "$STATE/index.log" 2>/dev/null || echo 0)"

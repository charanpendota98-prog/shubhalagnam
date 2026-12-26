#!/usr/bin/env bash
# mv-load-gate.sh - run the login load curve on the NEW colour, inside the flip, before the old
# backend is stopped.
#
# WHY THIS IS A GATE AND NOT A LINE IN A CHECKLIST
# The curve is only meaningful on the colour that is not serving: forty concurrent password hashes
# aimed at the live colour is a deliberate degradation of the site a visitor is using, and "there
# are only 21 members" makes that look harmless rather than safe. The last moment where the new
# colour is up, verified and still off-traffic is inside the flip, between the route comparison and
# the old backend's stop. A measurement taken after that is a measurement against the serving
# colour, so a step that can be skipped is a step that will be.
#
# WHAT IT WILL NOT DO
# It does not decide whether a number is good. It runs the curve, prints it into the flip log, and
# refuses only when it could not measure at all. A p95 of 592 ms at forty logins is a fact about the
# box; whether that blocks a release is main's judgement, not this script's.
#
# EXIT CODES
#   0  the forty-login phase was measured and valid - the number that answers the question
#   4  the curve ran, but forty did not come back valid (reason printed); report, do not block
#   3  the curve could not be run at all (no tool, no port, no store, the probe failed)
set -u
PORT=""; PID=""; STORE=""; TOOL="/home/ubuntu/bin/mv-load-curve.py"; PAGE="/"; PHASES="1,5,10,20,40"
IDLE=20; ADMIN_KEY_FILE=""

while [ $# -gt 0 ]; do
  case "$1" in
    --port) PORT="${2:-}"; shift 2 ;;
    --pid) PID="${2:-}"; shift 2 ;;
    --store) STORE="${2:-}"; shift 2 ;;
    --tool) TOOL="${2:-}"; shift 2 ;;
    --page) PAGE="${2:-}"; shift 2 ;;
    --phases) PHASES="${2:-}"; shift 2 ;;
    --idle) IDLE="${2:-}"; shift 2 ;;
    --admin-key-file) ADMIN_KEY_FILE="${2:-}"; shift 2 ;;
    *) echo "mv-load-gate: unknown argument $1" >&2; exit 3 ;;
  esac
done

[ -n "$PORT" ] || { echo "load curve: NOT MEASURED - no --port (the new backend's port)" >&2; exit 3; }
[ -f "$TOOL" ] || { echo "load curve: NOT MEASURED - no tool at $TOOL. Install the release's deploy/host/mv-load-curve.py into /home/ubuntu/bin (BOX-ONLY-SCRIPTS.md), or run the flip with MV_LOAD_CURVE=0 and say in the record that the curve was skipped." >&2; exit 3; }
[ -n "$STORE" ] || { echo "load curve: NOT MEASURED - the new backend's TSAP_DB_FILE could not be read, so the member phones to drive the logins are unknown" >&2; exit 3; }

# The admin key takes the probe past the address-keyed limiter (20 requests per 300 s on
# POST /api/auth/login-password). Without it every phase above 20 is refused and the curve measures
# the limiter instead of the box, so read it from the process that will serve the traffic.
if [ -z "$ADMIN_KEY_FILE" ] && [ -n "$PID" ]; then
  ADMIN_KEY_FILE=$(mktemp)
  chmod 600 "$ADMIN_KEY_FILE"
  sudo sh -c "tr '\0' '\n' < /proc/$PID/environ" 2>/dev/null | sed -n 's/^ADMIN_KEY=//p' | head -1 > "$ADMIN_KEY_FILE"
  if [ ! -s "$ADMIN_KEY_FILE" ]; then
    echo "load curve: WARNING - the new backend's ADMIN_KEY could not be read from /proc/$PID/environ; phases above 20 will be refused by the limiter and marked INVALID" >&2
  fi
fi

OUT=$(mktemp)
python3 "$TOOL" --base "http://127.0.0.1:$PORT" --page "$PAGE" --store "$STORE" \
  --phases "$PHASES" --idle-seconds "$IDLE" \
  ${ADMIN_KEY_FILE:+--admin-key-file "$ADMIN_KEY_FILE"} > "$OUT" 2>&1
rc=$?
cat "$OUT"
rm -f "$OUT" "$ADMIN_KEY_FILE"

case "$rc" in
  0)  exit 0 ;;
  1)  echo "load curve: the curve ran but a phase it did run came back INVALID - read the table above; the forty-login line is the one that answers the question" >&2; exit 4 ;;
  *)  echo "load curve: NOT MEASURED - the probe exited $rc (see above)" >&2; exit 3 ;;
esac

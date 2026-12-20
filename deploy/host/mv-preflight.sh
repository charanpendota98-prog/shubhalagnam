#!/usr/bin/env bash
# Boot a staged Next frontend on a spare port and prove it serves before any flip.
# Usage: mv-preflight.sh <release-dir-with-server.js> [port]
set -u
DIR="${1:?usage: mv-preflight.sh <release-dir> [port]}"
PORT="${2:-3101}"
WANT="$(cat "$DIR/.next/BUILD_ID" 2>/dev/null || true)"
[ -z "$WANT" ] && { echo "FAIL: no BUILD_ID under $DIR/.next"; exit 2; }
[ -f "$DIR/server.js" ] || { echo "FAIL: no server.js in $DIR"; exit 2; }
LOG="/tmp/mv-preflight-$PORT.log"
PORT="$PORT" HOSTNAME=127.0.0.1 NODE_ENV=production node "$DIR/server.js" >"$LOG" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null; wait $PID 2>/dev/null' EXIT
for i in $(seq 1 30); do
  sleep 1
  kill -0 $PID 2>/dev/null || { echo "FAIL: process exited before serving"; tail -8 "$LOG"; exit 3; }
  curl -sf -m 3 -o /dev/null "http://127.0.0.1:$PORT/healthz" && break
done
H="$(curl -s -m 5 "http://127.0.0.1:$PORT/healthz" || true)"
[ -z "$H" ] && { echo "FAIL: /healthz never answered on $PORT"; tail -8 "$LOG"; exit 4; }
echo "healthz: $H"
echo "$H" | grep -q "\"buildId\":\"$WANT\"" || { echo "FAIL: buildId mismatch, wanted $WANT"; exit 5; }
CODE="$(curl -s -m 10 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/" || echo 000)"
[ "$CODE" = "200" ] || { echo "FAIL: home page returned $CODE"; exit 6; }
echo "OK: $DIR serves buildId $WANT and home 200 on port $PORT"

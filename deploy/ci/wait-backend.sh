#!/usr/bin/env bash
# Wait for a backend to ANSWER, and fail when it never does.
#
# The build's prerender fetches have to talk to a backend that is running, not merely to a
# BACKEND_URL that is set. This polls the endpoint the pages actually read, requires a
# non-empty payload, and exits non-zero when the process dies or the bound runs out, so a
# build can never proceed against nothing.
#
# Usage: wait-backend.sh <url> [attempts] [sleep-seconds]
#        wait-backend.sh --self-test
set -uo pipefail

URL=${1:?usage: wait-backend.sh <url> [attempts] [sleep-seconds] | --self-test}
ATTEMPTS=${2:-90}
SLEEP=${3:-2}
BODY=$(mktemp)

cleanup() { rm -f "$BODY"; }
trap cleanup EXIT

if [ "$URL" = "--self-test" ]; then
  # The failure path has to be exercised, not assumed: a port nothing listens on must
  # produce a non-zero exit within the bound.
  echo "SELF-TEST: polling a port nothing listens on, expecting failure"
  if bash "$0" "http://127.0.0.1:9/api/safety/tips" 2 1 >/dev/null 2>&1; then
    echo "SELF-TEST FAILED: the wait returned success against a port nothing listens on"
    exit 1
  fi
  echo "SELF-TEST: the wait fails when nothing answers, as it must"
  echo "SELF-TEST PASS"
  exit 0
fi

for i in $(seq 1 "$ATTEMPTS"); do
  if curl -sf -m 5 "$URL" -o "$BODY" 2>/dev/null; then
    if python3 -c 'import json,sys
try:
    d=json.load(open(sys.argv[1]))
except Exception as exc:
    print("backend answered with a body that is not JSON: %s" % exc, file=sys.stderr); sys.exit(1)
n=len(d.get("tips") or [])
print("backend answered on attempt %s with %d tips" % (sys.argv[2], n))
sys.exit(0 if n else 1)' "$BODY" "$i"; then
      echo "BACKEND_ANSWERS $URL"
      exit 0
    fi
    echo "backend answered but the payload was not usable - treating it as not ready"
    exit 1
  fi
  sleep "$SLEEP"
done

echo "backend never answered $URL within $((ATTEMPTS * SLEEP))s - refusing to build a prerender against nothing"
exit 1

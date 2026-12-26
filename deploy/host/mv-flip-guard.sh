#!/usr/bin/env bash
# Refuse to act while a flip is in progress.
#
# Usage: mv-flip-guard.sh <what you were about to do>
# Exit 0 = no flip in progress, carry on. Exit 4 = a flip is in progress, do nothing.
#
# Why this exists: on 2026-12-21 a lane saw 8032 close, /api/health return 000 and a log
# ending "Shutting down", read it as a crash and started the old backend again - during a
# flip that had deliberately stopped it. For ninety seconds two backends wrote to one
# store. A stopped old colour and a crashed old colour are the same four observations from
# outside; the difference is that during a flip Caddy has moved or is about to. The marker
# records that, so nobody has to infer it.
set -u
MARKER=/home/ubuntu/FLIP-IN-PROGRESS
WHAT=${1:-"start or stop a release process"}
if [ ! -f "$MARKER" ]; then exit 0; fi
pid=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get(\"pid\",0))" "$MARKER" 2>/dev/null || echo 0)
phase=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get(\"phase\",\"unknown\"))" "$MARKER" 2>/dev/null || echo unknown)
moved=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get(\"caddy_moved\",False))" "$MARKER" 2>/dev/null || echo unknown)
age=$(( $(date +%s) - $(stat -c %Y "$MARKER" 2>/dev/null || date +%s) ))
if [ "$age" -ge 1800 ]; then
  echo "flip marker is ${age}s old and is treated as stale; check pid $pid before proceeding" >&2
  exit 0
fi
if kill -0 "$pid" 2>/dev/null; then
  echo "REFUSING to $WHAT: a flip is in progress (pid $pid, phase $phase, caddy_moved $moved, ${age}s old)." >&2
  echo "A closed port and a 000 from /api/health are EXPECTED during a flip." >&2
  exit 4
fi
echo "flip marker names pid $pid, which is gone; treating the marker as stale" >&2
exit 0

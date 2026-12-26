#!/bin/bash
# Stand-in for mv-pm2.sh used ONLY by the serial rehearsal. It starts a few-MB python process on
# the port named by the eco instead of a real Next/uvicorn app, so ordering, waits, assertions
# and restore paths can be exercised without putting three colours' worth of RSS on the box.
set -u
DIR="${MV_STUB_DIR:-/var/lib/manavivaha/flip-stub}"
mkdir -p "$DIR" 2>/dev/null || true
cmd="${1:-}"; shift || true
field(){ python3 -c "import json,sys;d=json.load(open(sys.argv[1]));a=d['apps'][0];print($2)" "$1" 2>/dev/null; }
case "$cmd" in
  start)
    eco="$1"
    name=$(field "$eco" "a['name']")
    port=$(field "$eco" "a['env'].get('PORT','')")
    burl=$(field "$eco" "a['env'].get('BACKEND_URL','')")
    bid=$(field "$eco" "a['env'].get('STUB_BUILD','')")
    [ -n "$bid" ] || bid="stub00000000"
    [ -f "$DIR/$name.pid" ] && kill "$(cat "$DIR/$name.pid")" 2>/dev/null
    env BACKEND_URL="$burl" python3 /home/ubuntu/bin/mv-stub-server.py "$port" "$bid" "$burl" >"$DIR/$name.log" 2>&1 &
    echo $! > "$DIR/$name.pid"
    sleep 0.3
    ;;
  delete)
    name="$1"
    if [ -f "$DIR/$name.pid" ]; then kill "$(cat "$DIR/$name.pid")" 2>/dev/null; rm -f "$DIR/$name.pid"; fi
    ;;
  pid)
    name="$1"; [ -f "$DIR/$name.pid" ] && cat "$DIR/$name.pid" || echo ""
    ;;
  save|jlist) exit 0 ;;
  *) exit 0 ;;
esac

#!/bin/bash
# Does the health probe actually go red? A probe nobody has seen fail is not a probe.
#
# On 2026-12-23 the backend crash-looped and /healthz stayed 200 for the whole outage. This file
# proves four things about mv-health-probe.py against a stub server it starts and kills itself:
#
#   1  a closed port                                 -> RED
#   2  a server answering the API route with JSON     -> GREEN
#   3  the same server, killed                        -> RED    (the outage, reproduced)
#   4  a server answering 200 with an HTML page       -> RED    (the false green, reproduced)
#
# Case 4 is the one that matters most: 200 plus a body is what /healthz gave us while the API was
# dead, so "200" alone must never be enough.
set -u
cd "$(dirname "$0")" || exit 1
PROBE=./mv-health-probe.py
STUB=./test_health_probe_stub.py
PY=$(command -v python3 || true)
[ -n "$PY" ] || { echo "python3 missing"; exit 1; }
PASS=0; FAIL=0; FAILED=()

check() { # check <name> <expected-exit> <actual-exit>
  if [ "$3" = "$2" ]; then PASS=$((PASS+1)); printf '  PASS  %s\n' "$1"
  else FAIL=$((FAIL+1)); FAILED+=("$1"); printf '  FAIL  %s :: expected exit %s, got %s\n' "$1" "$2" "$3"; fi
}

free_port() { "$PY" -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()'; }

wait_up() { # wait_up <port> <tries>
  local i=0
  while [ "$i" -lt "${2:-40}" ]; do
    if "$PY" -c "import socket,sys;s=socket.socket();sys.exit(0 if s.connect_ex(('127.0.0.1',int(sys.argv[1])))==0 else 1)" "$1"; then return 0; fi
    i=$((i+1)); sleep 0.1
  done
  return 1
}

echo "=== 1. a closed port is RED ==="
PORT=$(free_port)
timeout 20 "$PROBE" --base "http://127.0.0.1:${PORT}" --timeout 3 >/tmp/mvprobe.1 2>&1
check "closed port -> RED" 1 $?
sed 's/^/        /' /tmp/mvprobe.1 | head -2

echo "=== 2. a server answering the API route with JSON is GREEN ==="
PORT=$(free_port)
"$PY" "$STUB" "$PORT" json >/dev/null 2>&1 &
PID=$!
wait_up "$PORT" 40 || echo "        (stub did not come up)"
timeout 20 "$PROBE" --base "http://127.0.0.1:${PORT}" --timeout 3 >/tmp/mvprobe.2 2>&1
check "JSON API -> GREEN" 0 $?
sed 's/^/        /' /tmp/mvprobe.2 | head -2

echo "=== 3. kill that server and the same probe goes RED ==="
kill "$PID" 2>/dev/null
for _ in $(seq 1 40); do kill -0 "$PID" 2>/dev/null || break; sleep 0.1; done
timeout 20 "$PROBE" --base "http://127.0.0.1:${PORT}" --timeout 3 >/tmp/mvprobe.3 2>&1
check "killed server -> RED" 1 $?
sed 's/^/        /' /tmp/mvprobe.3 | head -2

echo "=== 4. a 200 with an HTML page is RED, not green ==="
PORT=$(free_port)
"$PY" "$STUB" "$PORT" html >/dev/null 2>&1 &
PID=$!
wait_up "$PORT" 40 || echo "        (stub did not come up)"
timeout 20 "$PROBE" --base "http://127.0.0.1:${PORT}" --timeout 3 >/tmp/mvprobe.4 2>&1
check "200 HTML page -> RED" 1 $?
sed 's/^/        /' /tmp/mvprobe.4 | head -2
kill "$PID" 2>/dev/null

echo
if [ "$FAIL" -eq 0 ]; then echo "ALL CHECKS PASSED ($PASS)"; exit 0; fi
echo "CHECKS FAILED ($FAIL of $((PASS+FAIL))): ${FAILED[*]}"; exit 1

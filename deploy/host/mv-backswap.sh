#!/usr/bin/env bash
PM2_HOME="${PM2_HOME:-/home/manavivaha/.pm2}"; export PM2_HOME
# Same-port backend swap, parameterised so the rollback can be exercised without
# touching the live app.
#
# Every file this reads is proven readable by the identity running it BEFORE anything
# is destroyed, and the rollback is armed before the first destructive step and is
# invoked on failure rather than after it.
set -Eeuo pipefail
LOG=${SWAP_LOG:-/home/ubuntu/backswap-7156bd4.log}
RES=${SWAP_RES:-/home/ubuntu/backswap-7156bd4.json}
NEW_ECO=${SWAP_NEW_ECO:-/home/ubuntu/eco-back-7156bd4.json}
OLD_ECO=${SWAP_OLD_ECO:-/home/ubuntu/eco-back-acd53293.json}
APP=${SWAP_APP:-manavivaha-backend-e}
PORT=${SWAP_PORT:-8001}
HEALTH_URL="http://127.0.0.1:${PORT}/api/health"

say(){ echo "[$(date -u +%FT%TZ)] $*" >> "$LOG"; }
ms(){ date +%s%3N; }
health(){ curl -s -m 3 -o /dev/null -w '%{http_code}' "$HEALTH_URL" 2>/dev/null || echo 000; }

rollback(){
  say "ROLLBACK: starting $OLD_ECO as $APP"
  pm2 delete "$APP" >>"$LOG" 2>&1 || true
  pm2 start "$OLD_ECO" >>"$LOG" 2>&1 || true
  local c=""
  for i in $(seq 1 60); do c=$(health); [ "$c" = "200" ] && break; sleep 0.5; done
  python3 -c "import json,sys; json.dump({'outcome':'rolled_back','health_code':sys.argv[1]}, open(sys.argv[2],'w'))" "$(health)" "$RES"
  say "rollback finished, health=$(health)"
}

# PRE-FLIGHT: prove readability by this identity, as an actual read.
for f in "$NEW_ECO" "$OLD_ECO"; do
  if ! test -r "$f"; then
    say "PRE-FLIGHT FAILED: $(id -un) cannot read $f ($(stat -c '%U:%G %a' "$f" 2>/dev/null || echo absent))"
    rollback; exit 1
  fi
  say "pre-flight: $f readable by $(id -un)"
done
if ! python3 -c "import json,sys; json.load(open(sys.argv[1]))" "$NEW_ECO" >>"$LOG" 2>&1; then
  say "PRE-FLIGHT FAILED: new eco is not valid JSON"; rollback; exit 1
fi
NEWCWD=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['cwd'])" "$NEW_ECO")
if [ ! -d "$NEWCWD" ]; then say "PRE-FLIGHT FAILED: release dir $NEWCWD missing"; rollback; exit 1; fi
say "pre-flight: release dir $NEWCWD present"

t0=$(ms)
say "swap start: deleting $APP"
pm2 delete "$APP" >>"$LOG" 2>&1 || { say "delete failed"; rollback; exit 1; }
say "starting $NEW_ECO"
pm2 start "$NEW_ECO" >>"$LOG" 2>&1 || { say "START FAILED -> rolling back immediately"; rollback; exit 1; }
up=""
c=""
for i in $(seq 1 60); do c=$(health); [ "$c" = "200" ] && { up=$(ms); break; }; sleep 0.5; done
if [ -n "$up" ]; then
  gap=$((up-t0)); body=$(curl -s -m 3 "$HEALTH_URL" | head -c 300)
  say "healthy after ${gap} ms; health: ${body}"
  python3 -c "import json,sys; json.dump({'outcome':'completed','gap_ms':int(sys.argv[1]),'health':sys.argv[2]}, open(sys.argv[3],'w'))" "$gap" "$body" "$RES"
  say "swap completed"; exit 0
fi
say "new backend never answered (last code $c)"; rollback; exit 1

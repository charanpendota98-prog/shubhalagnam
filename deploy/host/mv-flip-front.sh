#!/usr/bin/env bash
PM2_HOME="${PM2_HOME:-/home/manavivaha/.pm2}"; export PM2_HOME
# Front-only blue/green flip, modelled on /home/ubuntu/bin/mv-flip.sh.
# The backend is not touched: this release changes no backend file, so restarting it would be
# pure risk. New front comes up on an idle port, is health-checked THERE, Caddy is repointed
# only after a pre-validated config, the public gate decides, and the old front is stopped
# only if the public gate passes. Any failure restores Caddy and removes the new app.
# usage: mv-flip-front.sh <sha8> <expected_build> <new_front_eco> <new_front_port> <old_front_app> <old_front_port>
set -u
SHA="$1"; EXPECT="$2"; NF_ECO="$3"; NF_PORT="$4"; OLD_F="$5"; OF_PORT="$6"
OUT="/home/ubuntu/flip-front-result-${SHA}.json"; LOG="/home/ubuntu/flip-front-${SHA}.log"
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
result(){ printf '{"outcome":"%s","detail":"%s","buildId_seen":"%s","finished_utc":"%s"}\n' "$1" "$2" "$3" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$OUT"; }
bid(){ curl -s -m 5 "http://127.0.0.1:${1}/healthz" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
pub_bid(){ curl -s -m 8 "https://manavivaha.in/healthz?cb=$RANDOM" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
NEW_APP=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO" 2>/dev/null)
BAK=""
rollback(){
  say "ROLLBACK: restoring Caddy and removing the new front"
  if [ -n "$BAK" ] && [ -f "$BAK" ]; then
    sudo cp "$BAK" /etc/caddy/Caddyfile && sudo caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1
    sudo systemctl reload caddy || sudo caddy reload --config /etc/caddy/Caddyfile
  fi
  [ -n "$NEW_APP" ] && pm2 delete "$NEW_APP" >/dev/null 2>&1
  pm2 save >/dev/null 2>&1
  say "ROLLBACK done; public buildId now $(pub_bid); old front on $OF_PORT reports $(bid "$OF_PORT")"
}

say "front-only flip start sha=$SHA expect=$EXPECT new=$NEW_APP on $NF_PORT old=$OLD_F on $OF_PORT"
[ -f "$NF_ECO" ] || { result "did_not_start" "missing eco $NF_ECO" ""; say "ABORT missing $NF_ECO"; exit 2; }
[ -n "$NEW_APP" ] || { result "did_not_start" "eco has no app name" ""; exit 2; }
if ss -ltn 2>/dev/null | grep -q ":${NF_PORT} "; then
  result "did_not_start" "port $NF_PORT already listening" ""; say "ABORT port $NF_PORT busy"; exit 2
fi
if ss -ltn 2>/dev/null | grep -q ":${OF_PORT} "; then say "old colour listening on $OF_PORT as expected"; else
  say "WARN nothing listening on old port $OF_PORT"; fi
OLD_CWD=$(pm2 jlist 2>/dev/null | python3 -c "import json,sys;d=json.load(sys.stdin);print(next((a['pm2_env'].get('pm_cwd','') for a in d if a['name']==sys.argv[1]),''))" "$OLD_F" 2>/dev/null)
OLD_WANT=$(cat "$OLD_CWD/.next/BUILD_ID" 2>/dev/null || echo "")
if [ -n "$OLD_WANT" ] && [ "$(bid "$OF_PORT")" = "$OLD_WANT" ]; then
  say "old colour on $OF_PORT reports $OLD_WANT, matching its own artefact"
else
  say "WARN old colour on $OF_PORT reports $(bid "$OF_PORT") but its artefact says '${OLD_WANT:-unknown}'"
fi

# Pre-flight the Caddy edit on a copy and validate it BEFORE the live file is touched.
NEW_CADDY="/tmp/Caddyfile.${SHA}.new"
sudo cp /etc/caddy/Caddyfile "$NEW_CADDY"
sudo sed -i "s|reverse_proxy localhost:${OF_PORT}|reverse_proxy localhost:${NF_PORT}|g" "$NEW_CADDY"
if ! sudo caddy validate --config "$NEW_CADDY" >/dev/null 2>&1; then
  result "did_not_start" "pre-flight caddy validate failed on the edited copy; live config untouched" ""; say "ABORT caddy pre-flight"; exit 2
fi
say "pre-flight ok: edited Caddyfile validates; $(grep -c "localhost:${NF_PORT}" "$NEW_CADDY") proxy lines would point at $NF_PORT"

say "starting new front $NEW_APP on $NF_PORT"
pm2 start "$NF_ECO" >/dev/null 2>&1
seen=""
for i in $(seq 1 30); do seen=$(bid "$NF_PORT"); [ "$seen" = "$EXPECT" ] && break; sleep 2; done
if [ "$seen" != "$EXPECT" ]; then
  say "new front never served $EXPECT (saw '$seen') -> nothing flipped"
  pm2 delete "$NEW_APP" >/dev/null 2>&1
  result "did_not_flip" "new front never served $EXPECT on $NF_PORT (saw '$seen'); old colour untouched, Caddy untouched" "$seen"
  exit 1
fi
say "new front healthy on $NF_PORT buildId=$seen"

BAK="/etc/caddy/Caddyfile.bak-$(date -u +%Y%m%dT%H%M%SZ)"
sudo cp /etc/caddy/Caddyfile "$BAK" || { result "did_not_flip" "could not back up Caddyfile" "$seen"; rollback; exit 1; }
say "caddy backup -> $BAK"
sudo cp "$NEW_CADDY" /etc/caddy/Caddyfile
if ! sudo caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1; then
  say "caddy validate FAILED on the live file -> restoring"
  sudo cp "$BAK" /etc/caddy/Caddyfile; rollback
  result "did_not_flip" "caddy validate failed on live file; config restored; old colour untouched" "$seen"; exit 1
fi
if ! sudo systemctl reload caddy; then say "reload failed"; rollback; result "rolled_back" "caddy reload failed" "$seen"; exit 1; fi
say "caddy reloaded onto $NF_PORT"

pub=""
for i in $(seq 1 12); do pub=$(pub_bid); [ "$pub" = "$EXPECT" ] && break; sleep 3; done
api_pub=$(curl -s -m 8 "https://manavivaha.in/api/health" 2>/dev/null | grep -o '"service":"manavivaha-api"' | head -1)
say "public /healthz=$pub api_marker='$api_pub'"
if [ "$pub" = "$EXPECT" ] && [ -n "$api_pub" ]; then
  say "public gate passed -> stopping old front $OLD_F"
  pm2 delete "$OLD_F" >/dev/null 2>&1
  pm2 save >/dev/null 2>&1
  result "completed" "public buildId $pub and public /api/health ok on $NF_PORT; old front $OLD_F stopped; caddy backup $BAK" "$pub"
  say "flip completed"; exit 0
fi
say "public gate FAILED (buildId='$pub' api='$api_pub') -> rolling Caddy back to $OF_PORT"
rollback
result "rolled_back" "public gate failed (buildId='$pub' api='$api_pub', expected $EXPECT); Caddy restored from $BAK; public now $(pub_bid)" "$pub"
exit 1

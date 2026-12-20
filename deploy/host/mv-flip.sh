#!/usr/bin/env bash
# Blue/green flip. New colour comes up on idle ports, is health-checked THERE, Caddy is
# reloaded onto it, and only then is the old colour stopped. A failure before the Caddy
# reload changes nothing; a failure after it flips Caddy back to the still-running old one.
#
# usage: mv-flip.sh <sha> <new_front_eco> <new_back_eco> <rb_front_eco> <rb_back_eco> \
#                   <expected_build> <previous_build> <old_front_app> <old_back_app> \
#                   <new_front_port> <new_back_port> <old_front_port> <old_back_port>
set -u
SHA="$1"; NF_ECO="$2"; NB_ECO="$3"; RF_ECO="$4"; RB_ECO="$5"; EXPECT="$6"; PREV="$7"
OLD_F="$8"; OLD_B="$9"; NF_PORT="${10}"; NB_PORT="${11}"; OF_PORT="${12}"; OB_PORT="${13}"
OUT="/home/ubuntu/flip-result-${SHA}.json"; LOG="/home/ubuntu/flip-${SHA}.log"
PM2="/home/ubuntu/bin/mv-pm2.sh"
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
result(){ printf '{"outcome":"%s","detail":"%s","buildId_seen":"%s","finished_utc":"%s"}\n' "$1" "$2" "$3" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$OUT"; }
bid(){ curl -s -m 5 "http://127.0.0.1:${1}/healthz" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
wait_bid(){ local port="$1" want="$2" i seen=""; for i in $(seq 1 30); do seen=$(bid "$port"); [ "$seen" = "$want" ] && { echo "$seen"; return 0; }; sleep 2; done; echo "$seen"; return 1; }
pub_bid(){ curl -s -m 8 https://manavivaha.in/healthz 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }

say "flip start sha=$SHA new=$NF_PORT/$NB_PORT old=$OF_PORT/$OB_PORT expect=$EXPECT prev=$PREV"

# Static preflight: nothing is started and Caddy is not touched until these facts hold.
if ! bash /home/ubuntu/bin/mv-preflight-flip.sh static "$NF_ECO" "$NB_ECO" "$NF_PORT" "$NB_PORT" "$OLD_F" "$OLD_B"; then
  result "did_not_flip" "static preflight refused; nothing started, old colour serving, Caddy untouched" ""
  say "ABORT static preflight"; exit 2
fi
for f in "$NF_ECO" "$NB_ECO" "$RF_ECO" "$RB_ECO"; do
  [ -f "$f" ] || { result "did_not_start" "missing $f" ""; say "ABORT missing $f"; exit 2; }
done
[ "$(bid "$OF_PORT")" = "$PREV" ] || say "WARN old colour on $OF_PORT does not report $PREV"

say "starting new backend on $NB_PORT and new frontend on $NF_PORT"
$PM2 start "$NB_ECO" >/dev/null 2>&1
$PM2 start "$NF_ECO" >/dev/null 2>&1
if seen=$(wait_bid "$NF_PORT" "$EXPECT"); then
  say "new front serves $seen on $NF_PORT"
  # Post-start preflight: the new backend's OWN port, the front's BACKEND_URL port, and the
  # new backend's pm2 record. The public path is never evidence about the new colour here.
  NF_APP=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO")
  NB_APP=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO")
  # The backend boots slower than the front: it loads the store, hardening and the queues, so
  # its port answers some seconds after the front serves. Wait for it, bounded, instead of
  # asking the preflight a question that cannot be answered yet. This only decides WHEN to ask;
  # the preflight still judges what the port says and fails closed.
  nb_waited=0
  for i in $(seq 1 30); do
    c=$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NB_PORT}/api/health" 2>/dev/null || echo 000)
    case "$c" in 2*) nb_waited=$((i*2)); break ;; esac
    sleep 2
  done
  say "new backend on $NB_PORT answered after ${nb_waited}s of waiting"
  if ! bash /home/ubuntu/bin/mv-preflight-flip.sh post-start "$NF_APP" "$NB_APP" "$NF_PORT" "$NB_PORT" "$EXPECT"; then
    say "post-start preflight refused -> nothing flipped, old colour untouched"
    $PM2 delete "$NF_APP" >/dev/null 2>&1
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    result "did_not_flip" "post-start preflight refused; old colour left running, Caddy untouched" "$seen"
    exit 1
  fi
  # A route that exercises a server-side backend fetch, twice. /healthz alone passed during
  # both windows on 2026-12-20 where a real route was failing.
  route_ok=0
  for i in 1 2; do
    c=$(curl -s -m 8 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NF_PORT}/castes/kapu-bride" 2>/dev/null)
    [ "$c" = "200" ] && route_ok=$((route_ok+1))
    sleep 1
  done
  if [ "$route_ok" -lt 2 ]; then
    say "a caste hub on the new colour answered 200 only $route_ok/2 times -> refusing to flip"
    $PM2 delete "$NF_APP" >/dev/null 2>&1
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    result "did_not_flip" "new colour served the build but a backend-reading route failed ($route_ok/2); old colour untouched, Caddy untouched" "$seen"
    exit 1
  fi
  say "new colour: build $seen, backend on $NB_PORT, caste hub 200 twice"
else
  say "new colour FAILED on $NF_PORT (saw '$seen' expected '$EXPECT') -> nothing flipped, old colour untouched"
  $PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO")" >/dev/null 2>&1
  $PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO")" >/dev/null 2>&1
  result "did_not_flip" "new colour never served $EXPECT on $NF_PORT (saw '$seen'); old colour left running, Caddy untouched" "$seen"
  exit 1
fi

BAK="/etc/caddy/Caddyfile.bak-$(date -u +%Y%m%dT%H%M%SZ)"
sudo cp /etc/caddy/Caddyfile "$BAK" || { result "did_not_flip" "could not back up Caddyfile" "$seen"; exit 1; }
say "caddy backup -> $BAK"
sudo sed -i "s|reverse_proxy localhost:${OB_PORT}|reverse_proxy localhost:${NB_PORT}|g; s|reverse_proxy localhost:${OF_PORT}|reverse_proxy localhost:${NF_PORT}|g" /etc/caddy/Caddyfile
if ! sudo caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1; then
  say "caddy validate FAILED -> restoring"
  sudo cp "$BAK" /etc/caddy/Caddyfile
  $PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO")" >/dev/null 2>&1
  $PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO")" >/dev/null 2>&1
  result "did_not_flip" "caddy validate failed; config restored; old colour untouched" "$seen"
  exit 1
fi
sudo systemctl reload caddy || sudo caddy reload --config /etc/caddy/Caddyfile
say "caddy reloaded onto $NF_PORT/$NB_PORT"

pub=""
for i in $(seq 1 12); do pub=$(pub_bid); [ "$pub" = "$EXPECT" ] && break; sleep 3; done
api_pub=""
if [ "$pub" = "$EXPECT" ]; then
  api_pub=$(curl -s -m 8 https://manavivaha.in/api/health 2>/dev/null | grep -o '"service":"manavivaha-api"' | head -1)
  say "public /healthz=$pub  public /api/health service marker='$api_pub'"
fi
printf '%s\n' "$BAK" > "/home/ubuntu/flip-caddy-backup-${SHA}.path"
if [ "${MV_HOLD_OLD:-0}" = "1" ] && [ "$pub" = "$EXPECT" ] && [ -n "$api_pub" ]; then
  say "HOLD: public gate passed, old colour deliberately left RUNNING on $OF_PORT/$OB_PORT"
  result "held_awaiting_gates" "public buildId $pub and public /api/health ok on $NF_PORT/$NB_PORT; old colour still running (MV_HOLD_OLD=1); caddy backup $BAK; finish with mv-flip-finish.sh, abort with mv-flip-abort.sh" "$pub"
  exit 0
fi
if [ "$pub" = "$EXPECT" ] && [ -n "$api_pub" ]; then
  say "public buildId and an API path both answer through Caddy -> stopping old colour"
  $PM2 delete "$OLD_F" >/dev/null 2>&1
  $PM2 delete "$OLD_B" >/dev/null 2>&1
  $PM2 save >/dev/null 2>&1
  result "completed" "public buildId $pub and public /api/health ok on $NF_PORT/$NB_PORT; old colour stopped; caddy backup $BAK" "$pub"
  say "flip completed"; exit 0
fi
say "public buildId='$pub' api_marker='$api_pub' failed the post-flip gate -> rolling Caddy back to $OF_PORT/$OB_PORT (old colour still running)"
sudo cp "$BAK" /etc/caddy/Caddyfile
sudo systemctl reload caddy || sudo caddy reload --config /etc/caddy/Caddyfile
back=$(pub_bid)
$PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO")" >/dev/null 2>&1
$PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO")" >/dev/null 2>&1
$PM2 save >/dev/null 2>&1
result "rolled_back" "public gate failed (buildId='$pub' api='$api_pub', expected $EXPECT); Caddy restored from $BAK; public now $back" "$pub"
exit 1

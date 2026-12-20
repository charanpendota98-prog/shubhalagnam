#!/usr/bin/env bash
# Roll the public frontend back to an earlier release, on purpose and with the same facts the
# flip checks.
#
# The version of this script that lived on the box rolled back to one hardcoded release
# (manavivaha-4d4364f, port 3000) and deleted the app by a name that no longer exists, so it
# would have failed halfway with the front down. A rollback script that only works for the
# release it was written beside is a script that is wrong the first time it is needed.
#
# usage: rollback-frontend.sh <release_sha8> <target_port> [current_front_app] [current_front_port]
#   release_sha8      the release directory to serve: /home/ubuntu/manavivaha-front-<sha8>
#   target_port       an idle loopback port for the rollback colour
#   current_*         what is serving now, so the script can refuse if it cannot see it
set -u
SHA="${1:-}"; PORT="${2:-}"; CUR_APP="${3:-}"; CUR_PORT="${4:-}"
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
fail(){ echo "ROLLBACK REFUSED: $*" >&2; exit 1; }
[ -n "$SHA" ] && [ -n "$PORT" ] || fail "usage: rollback-frontend.sh <release_sha8> <target_port> [current_front_app] [current_front_port]"
DIR="/home/ubuntu/manavivaha-front-${SHA}"
[ -d "$DIR" ] || fail "no release directory $DIR"
[ -f "$DIR/server.js" ] || fail "$DIR has no server.js"
WANT=$(cat "$DIR/.next/BUILD_ID" 2>/dev/null || true)
[ -n "$WANT" ] || fail "$DIR has no .next/BUILD_ID, so the rollback could not be verified"
ss -ltn 2>/dev/null | grep -q ":${PORT} " && fail "port $PORT is already in use"
if [ -n "$CUR_PORT" ]; then
  ss -ltn 2>/dev/null | grep -q ":${CUR_PORT} " || say "WARN nothing listening on the current port $CUR_PORT"
fi
# The backend the rolled-back front should talk to. Taken from the live backend's own record so
# the rollback cannot repeat the 2026-12-20 defect where the front pointed at a dead port.
BACK_PORT=$(sudo -u manavivaha pm2 jlist 2>/dev/null | python3 -c "
import json,sys
d=json.load(sys.stdin)
for a in d:
    e=a['pm2_env']
    port=(e.get('env') or {}).get('PORT') or ''
    if a['name'].startswith('manavivaha-backend') and port:
        print(port); break
" 2>/dev/null)
[ -n "$BACK_PORT" ] || fail "could not read a live backend port; refusing to start a front that cannot reach an API"
say "rolling front back to $SHA (build $WANT) on $PORT, backend $BACK_PORT"
sudo -u manavivaha env RELEASE_ID="$SHA" PORT="$PORT" HOSTNAME=127.0.0.1 \
  BACKEND_URL="http://127.0.0.1:${BACK_PORT}" NODE_ENV=production \
  pm2 start "$DIR/server.js" --name "manavivaha-frontend-${SHA}" --cwd "$DIR" --update-env >/dev/null 2>&1
for i in $(seq 1 20); do
  got=$(curl -s -m 5 "http://127.0.0.1:${PORT}/healthz" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4)
  [ "$got" = "$WANT" ] && break
  sleep 2
done
[ "$got" = "$WANT" ] || fail "the rollback colour on $PORT serves '$got', expected $WANT - it has been left running for inspection, Caddy untouched"
route=$(curl -s -m 8 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/castes/kapu-bride")
[ "$route" = "200" ] || fail "the rollback colour serves $WANT but a backend-reading route returned $route; Caddy untouched"
say "rollback colour healthy on $PORT (build $got, caste hub 200)"
BAK="/etc/caddy/Caddyfile.bak-$(date -u +%Y%m%dT%H%M%SZ)"
sudo cp /etc/caddy/Caddyfile "$BAK" || fail "could not back up the Caddyfile"
[ -n "$CUR_PORT" ] && sudo sed -i "s|reverse_proxy localhost:${CUR_PORT}|reverse_proxy localhost:${PORT}|g" /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 || { sudo cp "$BAK" /etc/caddy/Caddyfile; fail "caddy validate failed; config restored, nothing flipped"; }
sudo systemctl reload caddy || sudo caddy reload --config /etc/caddy/Caddyfile
sleep 3
pub=$(curl -s -m 8 "https://manavivaha.in/healthz?cb=$RANDOM" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4)
[ "$pub" = "$WANT" ] || { sudo cp "$BAK" /etc/caddy/Caddyfile; sudo systemctl reload caddy; fail "public path still serves '$pub'; Caddy restored from $BAK"; }
say "rollback complete: public buildId $pub; Caddy backup $BAK"

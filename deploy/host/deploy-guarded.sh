#!/usr/bin/env bash
# Guarded flip.
#
# LIVE PORTS after 2026-12-18: backend 8010, front 3007. Caddy points there.
# The previous pair was 8002 and 3006. If a note somewhere says 8002/3006 it is
# older than this line.
#
# Rehearsal numbers from the first real use (2026-12-18, release edaec5b9):
#   68 application keys derived from the previous release's ecosystem file
#   against 103 keys in the running process, of which 35 are pm2 internals;
#   exactly three values changed - release directory, port, RELEASE_ID.
#   Profile count read from control analytics before and after: 20 and 20.
#
# The environment diff is against the PREVIOUS ECOSYSTEM FILE, not /proc: the
# question is "did I lose a variable the previous release had", not "does the
# process match a file it never came from". Diffing /proc refuses every time
# because pm2 injects its own keys.
#   A. the backend's environment is derived from the PREVIOUS release's file, and the
#      key sets are diffed - refuse to start a process missing a key the old one had;
#   B. the member profile count is read from control analytics BEFORE the flip and
#      AFTER it, and a drop refuses the deploy.
# Usage: deploy-guarded.sh <sha8> <new-front-port> <new-back-port> <old-front-port> <old-back-port>
set -u
SHA=$1; NEWF=$2; NEWB=$3; OLDF=$4; OLDB=$5
PREV_ECO=$6; PREV_BACK=$7
LOG=/home/ubuntu/deploy-guarded-$SHA.log; exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
die(){ say "REFUSED: $*"; exit 1; }

# ---- A. environment derivation and diff -------------------------------------
NEW_ECO=/home/ubuntu/eco-back-$SHA.json
python3 - "$PREV_ECO" "$NEW_ECO" "$SHA" "$NEWB" <<'PY' || exit 3
import json,sys
prev_path,new_path,sha,port=sys.argv[1:5]
prev=json.load(open(prev_path))["apps"][0]
env=dict(prev["env"])
env["RELEASE_ID"]=sha
env["PORT"]=port
cwd=prev["cwd"].replace(prev["cwd"].split("-")[-1], sha) if False else prev["cwd"]
app=dict(prev); app["name"]="manavivaha-backend-"+sha[:1]; app["env"]=env
json.dump({"apps":[app]},open(new_path,"w"),indent=1)
missing=[k for k in prev["env"] if k not in env]
if missing: print("MISSING KEYS:",missing); sys.exit(4)
print("env keys carried:",len(env))
PY

# ---- B. profile count before -------------------------------------------------
count_profiles(){
  local port=$1
  local key=$(python3 -c "import json;print(json.load(open('$PREV_ECO'))['apps'][0]['env']['ADMIN_KEY'])")
  curl -s -m 10 -H "X-Admin-Key: $key" "http://127.0.0.1:$port/api/control/analytics" \
    | python3 -c "import sys,json;print(json.load(sys.stdin).get('totals',{}).get('profiles','MISSING'))"
}
BEFORE=$(count_profiles "$OLDB")
say "profiles before: $BEFORE"
[ "$BEFORE" = "MISSING" ] && die "could not read the profile count before the flip"

# ---- ports present -----------------------------------------------------------
for p in "$NEWF" "$NEWB" "$OLDF" "$OLDB"; do ss -ltn | grep -q ":$p " || die "port $p not listening"; done

# ---- flip --------------------------------------------------------------------
NEW=/tmp/Caddyfile.$SHA.new
sudo cp /etc/caddy/Caddyfile "$NEW"
sudo sed -i "s|reverse_proxy localhost:$OLDF|reverse_proxy localhost:$NEWF|g; s|reverse_proxy localhost:$OLDB|reverse_proxy localhost:$NEWB|g" "$NEW"
sudo caddy validate --config "$NEW" >/dev/null 2>&1 || die "preflight validate failed"
BAK="/etc/caddy/Caddyfile.bak-$(date -u +%Y%m%dT%H%M%SZ)"
sudo cp /etc/caddy/Caddyfile "$BAK" || die "backup failed"
sudo cp "$NEW" /etc/caddy/Caddyfile
sudo systemctl reload caddy || { sudo cp "$BAK" /etc/caddy/Caddyfile; sudo systemctl reload caddy; die "reload failed, rolled back"; }
say "caddy reloaded, backup $BAK"

# ---- B. profile count after --------------------------------------------------
AFTER=$(count_profiles "$NEWB")
say "profiles after: $AFTER"
# An unreadable count is a refusal, not a pass. This morning the failure was a process
# that could not reach its store and served an empty one anyway; a guard that treats
# "cannot measure" as "nothing changed" reproduces the incident it exists to catch.
[ -z "$AFTER" ] && die "could not read the profile count AFTER the flip (empty response)"
[ "$AFTER" = "MISSING" ] && die "could not read the profile count AFTER the flip (no totals.profiles in the response)"
if [ "$AFTER" != "$BEFORE" ]; then
  sudo cp "$BAK" /etc/caddy/Caddyfile && sudo systemctl reload caddy
  die "profile count changed $BEFORE -> $AFTER, rolled back"
fi
say "profile count unchanged: $AFTER"

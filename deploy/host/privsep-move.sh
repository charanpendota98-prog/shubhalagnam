#!/bin/bash
# Move every pm2 app from the ubuntu user to the manavivaha service user.
# Rolls back to the ubuntu daemon on any failed check. Writes everything to a log.
set -u
LOG=/home/ubuntu/privsep-move.log
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%H:%M:%SZ)] $*"; }
rollback(){
  say "MOVE FAILED: $*"
  sudo -u manavivaha pm2 kill >/dev/null 2>&1
  sudo chown -R ubuntu:ubuntu /home/ubuntu/manavivaha-data
  pm2 start /home/ubuntu/eco-all-ubuntu.json >/dev/null 2>&1
  sleep 30
  say "ROLLED BACK: outside=$(curl -s -m 10 -o /dev/null -w %{http_code} https://manavivaha.in/healthz) front3024=$(curl -s -m 5 -o /dev/null -w %{http_code} http://127.0.0.1:3024/healthz)"
  exit 1
}
say "START privsep move"
say "STEP 1: stop the ubuntu daemon"
pm2 kill
say "STEP 2: the store belongs to the app user"
sudo chown -R manavivaha:manavivaha /home/ubuntu/manavivaha-data
sudo ls -ld /home/ubuntu/manavivaha-data
say "STEP 3: start every app as manavivaha"
sudo -u manavivaha pm2 start /home/manavivaha/eco-all.json
say "STEP 4: wait for the front on 3024"
code=000
for i in $(seq 1 30); do sleep 3; code=$(curl -s -m 5 -o /dev/null -w %{http_code} http://127.0.0.1:3024/healthz); [ "$code" = "200" ] && break; done
[ "$code" = "200" ] || rollback "front 3024 answered $code"
say "front answers 200"
say "STEP 5: wait for the backend on 8026"
bcode=000
for i in $(seq 1 40); do sleep 3; bcode=$(curl -s -m 5 -o /dev/null -w %{http_code} http://127.0.0.1:8026/api/safety/tips); [ "$bcode" = "200" ] && break; done
[ "$bcode" = "200" ] || rollback "backend 8026 answered $bcode"
say "backend answers 200"
say "MOVE OK: front 3024, backend 8026, apps running as manavivaha"
curl -s -m 8 http://127.0.0.1:3024/healthz; echo
sudo -u manavivaha pm2 jlist | python3 -c "import sys,json;d=json.load(sys.stdin);print(\"online:\",sum(1 for p in d if (p[\"pm2_env\"] or {}).get(\"status\")==\"online\"),\"of\",len(d))"
say "DONE"

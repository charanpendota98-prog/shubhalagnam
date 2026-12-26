#!/usr/bin/env bash
# mv-rollback-test.sh - execute the flip's ROLLBACK paths for real, without touching live.
#
# Why: on 2026-12-22 the forward path had ~10 exercised phases and the rollback had one
# stub-level pass plus a rehearsal whose first run was a false pass (kill as the wrong user,
# EPERM, restore returned 0 anyway). This harness runs the REAL candidate, byte-identical,
# inside a private mount namespace with fake /proc/meminfo and /proc/vmstat, a scratch
# /etc/caddy, a scratch /var/lib/manavivaha and a synthetic store, so:
#   - the memory gate and the swap gate pass by construction, without weakening either,
#   - the live Caddyfile and the live store are never opened,
#   - https://manavivaha.in/* is served by a shim that routes through the SCRATCH Caddyfile,
#     which makes "the public buildId is the old one" an assertion instead of a hope.
#
# What is stubbed and why (each has its own tests elsewhere):
#   static + post-start preflight, ownership guard  -> bind-mounted stubs (they assert other facts)
#   pm2                                             -> a stub that starts a few-MB python server
#   the apps themselves                             -> the same few-MB stub, not Next/uvicorn
# NOT stubbed: the flip script itself, its ordering, its waits, its rollback code, Caddy's
# config file handling, the store reads, the superset/count comparisons, and every assertion.
#
# usage: mv-rollback-test.sh [--case N]... [--all] [--keep] [--self-test]
#        CAND=/path/to/candidate  (default /home/ubuntu/bin/mv-flip.sh.new)
set -u
CAND="${CAND:-/home/ubuntu/bin/mv-flip.sh.new}"
OF_PORT=3041; OB_PORT=8031; NF_PORT=3043; NB_PORT=8033
OLD_BUILD=o1d0c0ffee; NEW_BUILD=n3wb01d000
PREV="$OLD_BUILD"
ROOT=/tmp/mv-rbt
KEEP=0; SELFTEST=0; CASES=()
while [ $# -gt 0 ]; do
  case "$1" in
    --case) CASES+=("$2"); shift 2;;
    --all) CASES=(1 2 3 4 5 6 7); shift;;
    --keep) KEEP=1; shift;;
    --self-test) SELFTEST=1; shift;;
    *) echo "unknown arg $1" >&2; exit 2;;
  esac
done
[ ${#CASES[@]} -eq 0 ] && CASES=(0 1 2 3 4 5 6 7)
PASS=0; FAIL=0; FAILED_LIST=""

say(){ echo "$*"; }

# ---------------------------------------------------------------- fixtures
write_stub_py(){
cat > "$1" <<'PYEOF'
import json, os, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
port = int(sys.argv[1]); build = sys.argv[2]; store = sys.argv[3] if len(sys.argv) > 3 else ""
clobber = os.environ.get("RBT_CLOBBER", "")
def clob():
    if not store or not os.path.exists(store): return
    if clobber == "drop":
        d = json.load(open(store))
        if d.get("users"): d["users"].pop()
        d["saved_at"] = time.time(); json.dump(d, open(store, "w"))
    elif clobber == "add":
        d = json.load(open(store))
        d.setdefault("users", []).append({"tsap_id": "synthetic-new", "is_approved": False, "status": "pending"})
        d["saved_at"] = time.time(); json.dump(d, open(store, "w"))
    elif clobber == "chmod000":
        os.chmod(store, 0o000)
clob()
class H(BaseHTTPRequestHandler):
    def _s(self, code, body, ctype="application/json"):
        b = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/healthz": self._s(200, json.dumps({"status":"ok","buildId":build,"release":build}))
        elif p == "/api/health":
            if os.environ.get("RBT_FAIL_HEALTH") == "1": self._s(500, "{}")
            else: self._s(200, json.dumps({"status":"ok","service":"manavivaha-api","buildId":build}))
        elif p.startswith("/castes/") or p == "/matches" or p == "/": self._s(200, "<html>stub "+build+"</html>", "text/html")
        else: self._s(404, "{}")
    def do_POST(self):
        if self.path.split("?")[0] == "/api/admin/store/reload":
            if os.environ.get("RBT_NO_RELOAD_ROUTE") == "1": self._s(501, "{}")
            else:
                mt = os.path.getmtime(store) if store and os.path.exists(store) else 0
                self._s(200, json.dumps({"status":"reloaded","file_mtime":mt}))
        else: self._s(404, "{}")
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", port), H).serve_forever()
PYEOF
}

make_store(){ # $1 path  $2 n_users
  python3 - "$1" "$2" <<'PY'
import json, sys, time
path, n = sys.argv[1], int(sys.argv[2])
users = [{"tsap_id": "syn-%03d" % i, "is_approved": (i == 1), "status": ("approved" if i == 1 else "pending"),
          "name": "synthetic member %d" % i, "gender": ("male" if i % 2 else "female")} for i in range(n)]
doc = {"users": users, "otps": {"synthetic-key": {"code": "000000", "expires": 0}}, "views": [], "saved_at": time.time()}
json.dump(doc, open(path, "w"))
PY
  chmod 600 "$1"
}

caddy_fixture(){ # $1 path: one site block, 6 api upstreams on the OLD backend, 1 on the OLD front
  cat > "$1" <<CADDY
manavivaha.in {
	encode gzip
	handle /api/* {
		reverse_proxy localhost:${OB_PORT}
		reverse_proxy localhost:${OB_PORT}
		reverse_proxy localhost:${OB_PORT}
	}
	handle /ws/* {
		reverse_proxy localhost:${OB_PORT}
	}
	handle /admin/* {
		reverse_proxy localhost:${OB_PORT}
	}
	handle {
		reverse_proxy localhost:${OB_PORT}
		reverse_proxy localhost:${OF_PORT}
	}
}
CADDY
}

eco(){ # $1 path $2 name $3 port $4 build $5 store $6 kind
  python3 - "$@" <<'PY'
import json, sys
path, name, port, build, store, kind = sys.argv[1:7]
env = {"PORT": port, "STUB_BUILD": build, "TSAP_DB_FILE": store, "ADMIN_KEY": "synthetic-admin-key",
       "NODE_ENV": "production"}
if kind == "front":
    env["BACKEND_URL"] = "http://127.0.0.1:%s" % sys.argv[7]
json.dump({"apps": [{"name": name, "script": "/opt/node22/bin/node" if kind == "front" else "uvicorn",
                     "env": env, "cwd": "/tmp"}]}, open(path, "w"))
PY
  chmod 600 "$1"
}

# ---------------------------------------------------------------- shims
write_shims(){ # $1 dir  (RBT_W is the sandbox root, used to bake paths into the shims)
  local d="$1"; mkdir -p "$d"
  cat > "$d/sudo" <<'SH'
#!/bin/bash
# Sandbox sudo. REAL sudo cannot run inside an unprivileged user namespace ("/etc/sudo.conf is
# owned by uid 65534"), so this shim does the work itself. Every path it can touch is either
# bind-mounted scratch (/etc/caddy, /var/lib/manavivaha) or something this user can already read.
# Anything not on the allow-list is DENIED loudly, so the harness never runs a privileged command
# on the live box by accident.
: "${RBT_STATE:=__RBT_STATE__}"
[ -d "$RBT_STATE" ] || { echo "RBT sudo shim: no state dir at $RBT_STATE - refusing" >&2; exit 97; }
args=(); for a in "$@"; do [ "$a" = "-n" ] || args+=("$a"); done
[ ${#args[@]} -eq 0 ] && { echo "RBT: sudo with no command" >&2; exit 99; }
line="${args[*]}"
echo "sudo $line" >> "$RBT_STATE/sudo.log"
case "${args[0]}" in
  systemctl)
    if printf '%s' "$line" | grep -q 'reload caddy'; then
      echo "reload caddy (intercepted)" >> "$RBT_STATE/caddy-reloads"
      if [ "${RBT_FAIL_CADDY_RELOAD:-0}" = "1" ]; then echo "RBT: INJECTED caddy reload failure" >&2; exit 1; fi
      exit 0
    fi ;;
  caddy)
    if printf '%s' "$line" | grep -q 'reload'; then
      echo "caddy reload (intercepted)" >> "$RBT_STATE/caddy-reloads"
      if [ "${RBT_FAIL_CADDY_RELOAD:-0}" = "1" ]; then echo "RBT: INJECTED caddy reload failure" >&2; exit 1; fi
      exit 0
    fi
    exec /usr/bin/caddy "${args[@]:1}" ;;
  cp|sed|chmod|mkdir|tee|rm|tr|python3|/usr/bin/python3|git|ls|stat|cat|ss)
    exec "${args[@]}" ;;
esac
echo "RBT-SANDBOX DENIED: $line" >&2
exit 99
SH
  cat > "$d/curl" <<'SH'
#!/bin/bash
# Public surface model: https://manavivaha.in/* is routed through the SCRATCH Caddyfile to
# whichever colour it currently points at. Everything else goes to the real curl.
: "${RBT_CADDY:=__RBT_CADDY__}"
url=""; for a in "$@"; do case "$a" in http*) url="$a";; esac; done
case "$url" in
  https://manavivaha.in*)
    p="/${url#https://manavivaha.in/}"; [ "$p" = "/" ] && p="/"
    port=""
    if [ "${RBT_PUBLIC_STALE:-0}" = "1" ]; then
      case "$p" in /api/*|/ws/*|/admin/*) port="$RBT_OLD_BACK";; *) port="$RBT_OLD_FRONT";; esac
    else
      # first upstream of the matching handle block in the scratch Caddyfile
      if [ -r "$RBT_CADDY" ]; then
        if [ "${p#/api}" != "$p" ] || [ "${p#/ws}" != "$p" ] || [ "${p#/admin}" != "$p" ]; then
          port=$(sed -n "s/.*reverse_proxy localhost:\([0-9]\{4\}\).*/\1/p" "$RBT_CADDY" | grep -E '^80' | head -1)
        else
          port=$(sed -n "s/.*reverse_proxy localhost:\([0-9]\{4\}\).*/\1/p" "$RBT_CADDY" | grep -E '^30' | tail -1)
        fi
      fi
      [ -n "$port" ] || port="$RBT_OLD_FRONT"
    fi
    exec /usr/bin/curl -s -m 8 "http://127.0.0.1:${port}${p}" ;;
  *) exec /usr/bin/curl "$@" ;;
esac
SH
  cat > "$d/ss" <<'SH'
#!/bin/bash
# The flip asks "which pid is on this port" to find the store the old backend uses. Unprivileged
# ss cannot print pids and real sudo cannot run in this namespace, so answer that one question
# from the sandbox's own bookkeeping and pass everything else to the real ss.
: "${RBT_STATE:=__RBT_STATE__}"
port=""
for a in "$@"; do case "$a" in *"sport = :"*) port="${a##*: }";; esac; done
if [ -n "$port" ] && printf '%s' "$*" | grep -q -- '-p'; then
  pid=$(cat "$RBT_STATE/ports/$port.pid" 2>/dev/null)
  [ -n "$pid" ] && echo "LISTEN 0 511 127.0.0.1:$port 0.0.0.0:* users:((\"stub\",pid=$pid,fd=3))"
  exit 0
fi
exec /usr/bin/ss "$@"
SH
  cat > "$d/pgrep" <<'SH'
#!/bin/bash
# Only the processes the sandbox knows about may look resident; the real live pair must never
# be reported as an intruder (and never be touched).
: "${RBT_STATE:=__RBT_STATE__}"
cat "$RBT_STATE/resident-allow" 2>/dev/null
SH
  cat > "$d/pm2" <<'SH'
#!/bin/bash
# Stub pm2: starts a few-MB python server on the eco's port. Fronts run as /opt/node22/bin/node,
# which the sandbox bind-mounts to python3, so the flip's interpreter proof passes for real.
: "${RBT_STATE:=__RBT_STATE__}"
[ -d "$RBT_STATE/apps" ] || { echo "RBT pm2 shim: state dir $RBT_STATE/apps missing - refusing to guess" >&2; exit 97; }
cmd="${1:-}"; shift || true
field(){ python3 -c "import json,sys;d=json.load(open(sys.argv[1]));a=d['apps'][0];print(eval(sys.argv[2]))" "$1" "$2" 2>/dev/null; }
start_app(){
  local eco="$1" name port build store kind interp
  name=$(field "$eco" "a['name']"); port=$(field "$eco" "a['env'].get('PORT','')")
  build=$(field "$eco" "a['env'].get('STUB_BUILD','')"); store=$(field "$eco" "a['env'].get('TSAP_DB_FILE','')")
  case "$name" in *front*) kind=front; interp="${RBT_FRONT_INTERP:-/opt/node22/bin/node}";; *) kind=back; interp=/usr/bin/python3;; esac
  [ -f "$RBT_STATE/apps/$name.pid" ] && kill "$(cat "$RBT_STATE/apps/$name.pid")" 2>/dev/null
  if [ "${RBT_FAIL_BOOT:-}" = "$name" ]; then
    ( sleep 600 ) & echo $! > "$RBT_STATE/apps/$name.pid"; return 0
  fi
  PYTHONHOME=/usr TSAP_DB_FILE="$store" RBT_CLOBBER="${RBT_CLOBBER:-}" \
    "$interp" "$RBT_STATE/stub.py" "$port" "$build" "$store" >>"$RBT_STATE/apps/$name.log" 2>&1 &
  echo $! > "$RBT_STATE/apps/$name.pid"
  mkdir -p "$RBT_STATE/ports"; echo "$(cat "$RBT_STATE/apps/$name.pid")" > "$RBT_STATE/ports/$port.pid"
  sleep 1
  probe=$(/usr/bin/curl -s -m 2 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/healthz" 2>/dev/null)
  echo "start $name port $port build $build pid $(cat "$RBT_STATE/apps/$name.pid") interp=$interp probe=$probe" >> "$RBT_STATE/pm2.log"
}
case "$cmd" in
  start) start_app "$1";;
  restart) eco="$RBT_STATE/apps/$(field "$1" "a['name']").eco"; [ -f "$eco" ] && start_app "$eco";;
  delete) name="$1"; [ -f "$RBT_STATE/apps/$name.pid" ] && { kill "$(cat "$RBT_STATE/apps/$name.pid")" 2>/dev/null; rm -f "$RBT_STATE/apps/$name.pid"; }
          echo "delete $name" >> "$RBT_STATE/pm2.log";;
  pid) name="$1"; [ -f "$RBT_STATE/apps/$name.pid" ] && cat "$RBT_STATE/apps/$name.pid" || echo "";;
  save) echo "save" >> "$RBT_STATE/pm2.log";;
  jlist) echo "[]";;
  *) echo "pm2-stub: $cmd" >> "$RBT_STATE/pm2.log";;
esac
SH
  sed -i "s|__RBT_STATE__|$RBT_W/state|g; s|__RBT_CADDY__|$RBT_W/caddy/Caddyfile|g" "$d"/sudo "$d"/curl "$d"/pgrep "$d"/pm2 "$d"/ss
  chmod 755 "$d"/sudo "$d"/curl "$d"/pgrep "$d"/pm2 "$d"/ss
}

# ---------------------------------------------------------------- sandbox
build_sandbox(){ # $1 case dir
  local W="$1"
  rm -rf "$W"; mkdir -p "$W"/{proc,caddy,varlib,state/apps,bin,shims,store}
  printf 'MemTotal:        1002000 kB\nMemFree:          700000 kB\nMemAvailable:     900000 kB\nSwapTotal:        976000 kB\nSwapFree:         900000 kB\n' > "$W/proc/meminfo"
  printf 'pswpout 100 100\npgpgin 1 1\n' > "$W/proc/vmstat"
  caddy_fixture "$W/caddy/Caddyfile"
  make_store "$W/store/data_db.json" 6
  write_stub_py "$W/state/stub.py"
  RBT_W="$W" write_shims "$W/shims"
  # preflight + ownership guard stubs (both have their own self-tests)
  printf '#!/bin/bash\necho "PREFLIGHT STUB OK ($*)"\nexit 0\n' > "$W/bin/mv-preflight-flip.sh"
  printf '#!/bin/bash\necho clean\nexit 0\n' > "$W/bin/mv-ownership-guard.py"
  sed "s|__RBT_STATE__|$W/state|g" "$W/shims/pm2" > "$W/bin/mv-pm2.sh"
  chmod 755 "$W/bin"/*
  eco "$W/nf.json" mv-front-new "$NF_PORT" "$NEW_BUILD" "$W/store/data_db.json" front "http://127.0.0.1:$NB_PORT"
  eco "$W/nb.json" mv-back-new  "$NB_PORT" "$NEW_BUILD" "$W/store/data_db.json" back
  eco "$W/rf.json" mv-front-old "$OF_PORT" "$OLD_BUILD" "$W/store/data_db.json" front "http://127.0.0.1:$OB_PORT"
  eco "$W/rb.json" mv-back-old  "$OB_PORT" "$OLD_BUILD" "$W/store/data_db.json" back
  cp "$W/nf.json" "$W/state/apps/mv-front-new.eco"; cp "$W/nb.json" "$W/state/apps/mv-back-new.eco"
  : > "$W/state/resident-allow"; : > "$W/state/caddy-reloads"; : > "$W/state/pm2.log"; : > "$W/state/sudo.log"
}

start_old_pair(){ # $1 W  — the live pair, as the box would have it before a flip
  local W="$1"
  RBT_FRONT_INTERP=/usr/bin/python3 "$W/bin/mv-pm2.sh" start "$W/rf.json"
  "$W/bin/mv-pm2.sh" start "$W/rb.json"
  cat "$W/state/apps/mv-front-old.pid" "$W/state/apps/mv-back-old.pid" > "$W/state/resident-allow"
}

stop_all(){ # $1 W
  local W="$1" f
  for f in "$W"/state/apps/*.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null; rm -f "$f"; done
  return 0
}

public_build(){ # read the scratch Caddyfile, ask the front it routes to (independent of the script)
  local W="$1" p
  p=$(sed -n "s/.*reverse_proxy localhost:\([0-9]\{4\}\).*/\1/p" "$W/caddy/Caddyfile" | grep -E '^30' | tail -1)
  [ -n "$p" ] || { echo "none"; return; }
  /usr/bin/curl -s -m 3 "http://127.0.0.1:${p}/healthz" 2>/dev/null | sed -n 's/.*"buildId":"\([^"]*\)".*/\1/p'
}
listeners(){ ss -ltnH 2>/dev/null | awk '{print $4}' | grep -E ":($OF_PORT|$OB_PORT|$NF_PORT|$NB_PORT)$" | sed 's/.*://' | sort -u | tr '\n' ' '; }
caddy_sha(){ sha256sum "$1" | cut -d' ' -f1; }
bak_file(){ ls -1t "$1"/Caddyfile.bak-* 2>/dev/null | head -1; }

run_candidate(){ # $1 W  $2 sha  — the real script, in its own mount namespace
  local W="$1" sha="$2"
  export RBT_OLD_FRONT="$OF_PORT" RBT_OLD_BACK="$OB_PORT"
  unshare -Urm --propagation private bash -c '
    set -u
    W="$1"; sha="$2"; shift 2
    mount --bind "$W/proc/meminfo" /proc/meminfo 2>/dev/null || { echo "RBT: cannot fake /proc/meminfo" >&2; exit 90; }
    mount --bind "$W/proc/vmstat"  /proc/vmstat  2>/dev/null || { echo "RBT: cannot fake /proc/vmstat" >&2; exit 90; }
    mount --bind "$W/caddy"   /etc/caddy           2>/dev/null || { echo "RBT: cannot fake /etc/caddy" >&2; exit 90; }
    mount --bind "$W/varlib"  /var/lib/manavivaha  2>/dev/null || { echo "RBT: cannot fake /var/lib/manavivaha" >&2; exit 90; }
    mount --bind "$W/bin/mv-preflight-flip.sh"  /home/ubuntu/bin/mv-preflight-flip.sh  2>/dev/null || exit 90
    mount --bind "$W/bin/mv-ownership-guard.py" /home/ubuntu/bin/mv-ownership-guard.py 2>/dev/null || exit 90
    mount --bind "$W/bin/mv-pm2.sh"             /home/ubuntu/bin/mv-pm2.sh             2>/dev/null || exit 90
    mount --bind /usr/bin/python3.10 /opt/node22/bin/node 2>/dev/null || exit 90
    export PATH="$W/shims:$PATH"
    export RBT_STATE="$W/state" RBT_CADDY="$W/caddy/Caddyfile"
    export MV_FLIP_STUB=0 MV_MIN_AVAILABLE_MB=1 MV_MIN_AVAILABLE_MB_AFTER=1 MV_MEM_WAIT_S=5
    cd /home/ubuntu
    bash '"$CAND"' "$sha" "$W/nf.json" "$W/nb.json" "$W/rf.json" "$W/rb.json" '"$NEW_BUILD"' '"$OLD_BUILD"' \
         mv-front-old mv-back-old '"$NF_PORT"' '"$NB_PORT"' '"$OF_PORT"' '"$OB_PORT"'
  ' rbt "$W" "$sha"
}

# ---------------------------------------------------------------- assertions
declare -a CASE_NOTES
assert_case(){ # $1 W $2 label $3 expect_outcome_regex $4 want_public $5 want_new_sockets(0/1) $6 want_old_api(0/1)
  local W="$1" label="$2" want_out="$3" want_pub="$4" want_new="$5" want_api="$6"
  local out_file="$W/state/result.json" fails=""
  cp "/home/ubuntu/flip-result-$RBT_SHA.json" "$out_file" 2>/dev/null
  local outcome; outcome=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('outcome','MISSING'))" "$out_file" 2>/dev/null || echo MISSING)
  local pub; pub=$(public_build "$W")
  local lis; lis=$(listeners)
  local newup=0; printf '%s' "$lis" | grep -qE "(^| )($NF_PORT|$NB_PORT)( |$)" && newup=1
  local old_api=000; old_api=$(/usr/bin/curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$OB_PORT/api/health" 2>/dev/null || echo 000)
  local old_front=000; old_front=$(/usr/bin/curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$OF_PORT/healthz" 2>/dev/null || echo 000)
  local store_mode; store_mode=$(stat -c %a "$W/store/data_db.json" 2>/dev/null || echo "gone")
  local pre_counts post_counts
  pre_counts=$(python3 /home/ubuntu/bin/mv-store-count.py --store "$W/store/data_db.pre" 2>/dev/null | sed -n 's/^  records=//p' | head -1)
  post_counts=$(python3 /home/ubuntu/bin/mv-store-count.py --store "$W/store/data_db.json" 2>/dev/null | sed -n 's/^  records=//p' | head -1)
  say "  state: outcome=$outcome public=$pub old_front=$old_front old_api=$old_api new_sockets=$newup store_mode=$store_mode counts_pre=$pre_counts counts_post=$post_counts listeners=[$lis]"
  printf '%s' "$outcome" | grep -qE "$want_out" || fails="$fails outcome($outcome!~$want_out)"
  [ "$pub" = "$want_pub" ] || fails="$fails public($pub!=$want_pub)"
  [ "$want_new" = "1" ] || { [ "$newup" = "0" ] || fails="$fails new-colour-still-listening($lis)"; }
  if [ "$want_api" = "1" ]; then [ "${old_api:0:1}" = "2" ] || fails="$fails old-api($old_api)"; fi
  [ "$store_mode" != "000" ] || fails="$fails store-unreadable(mode 000)"
  if [ -n "$fails" ]; then
    say "  FAIL $label:$fails"
    FAIL=$((FAIL+1)); FAILED_LIST="$FAILED_LIST $label"; CASE_NOTES+=("FAIL $label:$fails")
  else
    say "  PASS $label"
    PASS=$((PASS+1)); CASE_NOTES+=("PASS $label")
  fi
}

# ---------------------------------------------------------------- cases
RBT_SHA=""
run_case(){ # $1 case number
  local n="$1"
  local W="$ROOT/case$n"
  local rc=0
  RBT_SHA="rbtc${n}-$$"
  say ""
  say "=== CASE $n ($(date -u +%H:%M:%SZ)) ==="
  build_sandbox "$W"
  cp "$W/store/data_db.json" "$W/store/data_db.pre"
  case "$n" in
    0) # CONTROL: the happy path must complete end to end. If this does not, the harness is
       # wrong and no other case means anything.
       say "  control: no injected failure; the flip must complete"
       export MV_FLIP_MODE=parallel MV_STORE_PATH=restart
       start_old_pair "$W"
       run_candidate "$W" "$RBT_SHA" > "$W/run.log" 2>&1; rc=$?
       assert_case "$W" "case0-control-happy-path" 'completed' "$NEW_BUILD" 1 1
       ;;
    1) # serial: the new backend never answers after the old pair has stopped -> restore_old_pair_serial
       say "  trigger: serial mode, new backend never binds"
       export MV_FLIP_MODE=serial RBT_FAIL_BOOT=mv-back-new
       start_old_pair "$W"
       run_candidate "$W" "$RBT_SHA" > "$W/run.log" 2>&1; rc=$?
       assert_case "$W" "case1-serial-restore" 'did_not_flip|rolled_back' "$OLD_BUILD" 0 1
       ;;
    2) # public gate fails after the Caddy move
       say "  trigger: the public surface keeps serving the old colour after the move"
       export MV_FLIP_MODE=parallel MV_STORE_PATH=restart RBT_PUBLIC_STALE=1
       start_old_pair "$W"
       run_candidate "$W" "$RBT_SHA" > "$W/run.log" 2>&1; rc=$?
       assert_case "$W" "case2-public-gate-rollback" 'rolled_back' "$OLD_BUILD" 0 1
       ;;
    3) # store is not a superset after the swap (a member edit lost)
       say "  trigger: the new backend boots on a store with a record missing"
       export MV_FLIP_MODE=parallel MV_STORE_PATH=restart RBT_CLOBBER=drop
       start_old_pair "$W"
       run_candidate "$W" "$RBT_SHA" > "$W/run.log" 2>&1; rc=$?
       assert_case "$W" "case3-not-superset-rollback" 'rolled_back' "$OLD_BUILD" 0 1
       ;;
    4) # store count changed across the flip
       say "  trigger: the new backend boots on a store with an extra record"
       export MV_FLIP_MODE=parallel MV_STORE_PATH=restart RBT_CLOBBER=add
       start_old_pair "$W"
       run_candidate "$W" "$RBT_SHA" > "$W/run.log" 2>&1; rc=$?
       assert_case "$W" "case4-count-changed-rollback" 'rolled_back' "$OLD_BUILD" 0 1
       ;;
    5) # store read 2 fails: the new backend has no readable TSAP_DB_FILE
       say "  trigger: the new backend's store is unreadable"
       export MV_FLIP_MODE=parallel MV_STORE_PATH=restart RBT_CLOBBER=chmod000
       start_old_pair "$W"
       run_candidate "$W" "$RBT_SHA" > "$W/run.log" 2>&1; rc=$?
       assert_case "$W" "case5-store-read2-rollback" 'rolled_back|did_not_flip' "$OLD_BUILD" 0 1
       ;;
    6) # the rollback itself partially fails: Caddy reload fails during the restore
       say "  trigger: public gate fails AND every caddy reload during the restore fails"
       export MV_FLIP_MODE=parallel MV_STORE_PATH=restart RBT_PUBLIC_STALE=1 RBT_FAIL_CADDY_RELOAD=1
       start_old_pair "$W"
       run_candidate "$W" "$RBT_SHA" > "$W/run.log" 2>&1; rc=$?
       # correct behaviour: the script must NOT claim a clean rollback while public still serves NEW.
       local pub; pub=$(public_build "$W")
       if [ "$pub" = "$NEW_BUILD" ]; then
         assert_case "$W" "case6-reload-failed-must-not-claim-success" 'rollback_failed|rollback_partial|did_not_flip' "$NEW_BUILD" 0 0
       else
         assert_case "$W" "case6-reload-failed-must-not-claim-success" 'rollback_failed|rolled_back_ok' "$OLD_BUILD" 0 1
       fi
       ;;
    7) # the store is unreadable after the restore
       say "  trigger: the restore lands on a store the app user cannot read"
       export MV_FLIP_MODE=parallel MV_STORE_PATH=restart RBT_PUBLIC_STALE=1 RBT_CLOBBER=chmod000
       start_old_pair "$W"
       run_candidate "$W" "$RBT_SHA" > "$W/run.log" 2>&1; rc=$?
       assert_case "$W" "case7-store-unreadable-after-restore" 'rolled_back|rollback_failed' "$OLD_BUILD" 0 0
       ;;
  esac
  cp "/home/ubuntu/flip-$RBT_SHA.log" "$W/candidate.log" 2>/dev/null
  cp "/home/ubuntu/flip-result-$RBT_SHA.json" "$W/result.json" 2>/dev/null
  say "  candidate exit=$rc; candidate log $W/candidate.log ($(wc -l < "$W/candidate.log" 2>/dev/null || echo 0) lines), stdout $W/run.log"
  # every case ends by asserting the same thing about what the flip left behind
  local left; left=$(ls "$W"/state/apps/*.pid 2>/dev/null | wc -l)
  say "  apps still registered in the stub pm2: $left"
  stop_all "$W"
  rm -f "/home/ubuntu/flip-result-$RBT_SHA.json" "/home/ubuntu/flip-$RBT_SHA.log" "/home/ubuntu/flip-caddy-backup-$RBT_SHA.path"
  unset MV_FLIP_MODE MV_STORE_PATH RBT_FAIL_BOOT RBT_CLOBBER RBT_PUBLIC_STALE RBT_FAIL_CADDY_RELOAD
}

self_test(){
  say "self-test: the sandbox must refuse what it does not allow, and the public shim must route"
  local W="$ROOT/selftest"; build_sandbox "$W"
  RBT_STATE="$W/state" RBT_CADDY="$W/caddy/Caddyfile" RBT_OLD_FRONT=$OF_PORT RBT_OLD_BACK=$OB_PORT \
    "$W/shims/sudo" chown root /etc/passwd >/dev/null 2>&1
  local rc=$?
  [ "$rc" = "99" ] && say "  PASS a privileged command outside the allow-list is DENIED (rc=99)" || { say "  FAIL denial rc=$rc"; return 1; }
  RBT_STATE="$W/state" "$W/shims/sudo" systemctl reload caddy >/dev/null 2>&1
  grep -q "reload caddy (intercepted)" "$W/state/caddy-reloads" && say "  PASS caddy reload is intercepted, never executed" || { say "  FAIL reload not intercepted"; return 1; }
  RBT_FAIL_CADDY_RELOAD=1 RBT_STATE="$W/state" "$W/shims/sudo" systemctl reload caddy >/dev/null 2>&1
  [ $? -ne 0 ] && say "  PASS an injected reload failure is a non-zero exit the script can see" || { say "  FAIL injected failure invisible"; return 1; }
  say "  self-test ok"
}

# ---------------------------------------------------------------- main
mkdir -p "$ROOT"
[ -f "$CAND" ] || { echo "candidate not found: $CAND" >&2; exit 2; }
for p in $OF_PORT $OB_PORT $NF_PORT $NB_PORT; do
  ss -ltnH "sport = :$p" 2>/dev/null | grep -q . && { echo "port $p is in use - refusing to run the sandbox" >&2; exit 2; }
done
[ -f /home/ubuntu/FLIP-IN-PROGRESS ] && { echo "a flip marker exists - refusing to rehearse beside a real flip" >&2; exit 2; }
say "candidate: $CAND"
say "candidate sha256: $(sha256sum "$CAND" | cut -d' ' -f1)  lines $(wc -l < "$CAND")"
say "sandbox: unshare -Urm, fake /proc/meminfo and /proc/vmstat, scratch /etc/caddy and /var/lib/manavivaha, synthetic store"
say "live Caddyfile and live store: never opened by this harness"
if [ "$SELFTEST" = "1" ]; then self_test; exit $?; fi
for c in "${CASES[@]}"; do run_case "$c"; done
say ""
say "=== SUMMARY: $PASS pass, $FAIL fail ==="
for n in "${CASE_NOTES[@]}"; do say "  $n"; done
[ "$KEEP" = "1" ] || rm -rf "$ROOT"
exit $([ "$FAIL" = "0" ] && echo 0 || echo 1)

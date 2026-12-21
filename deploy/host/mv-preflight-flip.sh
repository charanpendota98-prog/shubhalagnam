#!/usr/bin/env bash
# Preflight for a blue/green flip. Two phases, because the facts arrive at different times.
#
#   static     before anything starts: the ecos are readable by the pm2 user, the new ports
#              are free, the new app names are unused, the CURRENT colour's pm2 record agrees
#              with the release it actually serves, and no release other than the current one
#              is listening on anything but loopback.
#   post-start after the new colour is up and BEFORE Caddy moves: the new backend answers on
#              its own port, the new front serves the expected build id, and the new front's
#              BACKEND_URL port is the new backend's port.
#
# Every check fails closed: a fact that cannot be read is a refusal, not a pass. The public
# path is never used as evidence about the new colour, because until the Caddy reload lands it
# is answered by the old one - that is the hole this exists to close.
#
# usage: mv-preflight-flip.sh static     <new_front_eco> <new_back_eco> <new_front_port> <new_back_port> <cur_front_app> <cur_back_app>
#        mv-preflight-flip.sh post-start <new_front_app> <new_back_app> <new_front_port> <new_back_port> <expected_build>
set -u
PHASE="${1:-}"; shift || true
fail(){ echo "PREFLIGHT FAIL [$PHASE] $*" >&2; exit 1; }
note(){ echo "PREFLIGHT OK   [$PHASE] $*"; }
pm2u(){ sudo -u manavivaha pm2 "$@" 2>/dev/null; }
app_field(){ # app_field <name> <python expr over a>
  pm2u jlist | python3 -c "
import json,sys
d=json.load(sys.stdin)
a=next((x for x in d if x['name']==sys.argv[1]), None)
if not a: print(''); raise SystemExit(0)
e=a['pm2_env']
print($2)
" "$1" 2>/dev/null
}
listening(){ ss -ltn 2>/dev/null | awk '{print $4}' | grep -q ":$1\$"; }
served_build(){ curl -s -m 5 "http://127.0.0.1:$1/healthz" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
listen_addr(){ ss -ltnp 2>/dev/null | awk -v p=":$1\$" '$4 ~ p {print $4}'; }
pid_on_port(){ ss -ltnp 2>/dev/null | awk -v p=":$1\$" '$4 ~ p' | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2; }

case "$PHASE" in
static)
  NF_ECO="${1:-}"; NB_ECO="${2:-}"; NF_PORT="${3:-}"; NB_PORT="${4:-}"; CUR_F="${5:-}"; CUR_B="${6:-}"
  [ -n "$NF_ECO" ] && [ -n "$NB_ECO" ] || fail "usage: static <new_front_eco> <new_back_eco> <new_front_port> <new_back_port> <cur_front_app> <cur_back_app>"
  for f in "$NF_ECO" "$NB_ECO"; do
    [ -f "$f" ] || fail "eco missing: $f"
    sudo -u manavivaha test -r "$f" || fail "eco not readable by the pm2 user: $f (this is exactly what refused the first flip today)"
  done
  for p in "$NF_PORT" "$NB_PORT"; do
    listening "$p" && fail "port $p is already listening; a new colour needs a free port"
  done
  NEW_F_NAME=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO" 2>/dev/null)
  NEW_B_NAME=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO" 2>/dev/null)
  [ -n "$NEW_F_NAME" ] && [ -n "$NEW_B_NAME" ] || fail "an eco has no app name"
  for n in "$NEW_F_NAME" "$NEW_B_NAME"; do
    [ -n "$(app_field "$n" 'a["name"]')" ] && fail "app $n is already in pm2; a flip must not adopt an existing entry"
  done
  # The front's node is pinned per process, in the eco, not in the shell. An eco that omits
  # `interpreter` or names bare `node` starts the front on whatever PATH resolves to - node 20
  # on this box - while the build, the artefact and healthz all look correct. That failure has
  # no red light anywhere else, so it fails closed here.
  NF_INTERP=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0].get('interpreter',''))" "$NF_ECO" 2>/dev/null)
  [ -n "$NF_INTERP" ] || fail "new front eco names no interpreter; the front would start on PATH node, which is not the runtime main declares"
  case "$NF_INTERP" in
    /*) ;;
    *) fail "new front eco interpreter '$NF_INTERP' is not an absolute path" ;;
  esac
  [ -x "$NF_INTERP" ] || fail "new front eco interpreter '$NF_INTERP' does not exist or is not executable"
  NF_NODE_V=$("$NF_INTERP" -v 2>/dev/null | sed 's/^v//')
  [ -n "$NF_NODE_V" ] || fail "could not read a version from $NF_INTERP"
  python3 -c 'import sys
def t(v): return tuple(int(x) for x in v.split(".")[:3])
raise SystemExit(0 if t(sys.argv[1]) >= (22,12,0) else 1)' "$NF_NODE_V" \
    || fail "front interpreter $NF_INTERP reports node $NF_NODE_V, older than the 22.12.0 main requires"
  note "new front interpreter $NF_INTERP is node $NF_NODE_V"

  # The current colour's record must agree with the release it serves. Four facts.
  for app in "$CUR_F" "$CUR_B"; do
    [ -n "$app" ] || continue
    cwd=$(app_field "$app" 'e.get("pm_cwd","")')
    [ -n "$cwd" ] || fail "current app $app has no cwd in pm2"
    [ -d "$cwd" ] || fail "current app $app cwd does not exist: $cwd"
    case "$cwd" in
      *manavivaha-front-*) want=$(cat "$cwd/.next/BUILD_ID" 2>/dev/null || true); port=$(app_field "$app" '(e.get("env") or {}).get("PORT","")') ;;
      *manavivaha-back-*)  want=$(basename "$cwd" | sed 's/.*-//'); port=$(app_field "$app" '(e.get("env") or {}).get("PORT","")')
                           if [ -z "$port" ]; then
                             pid=$(app_field "$app" 'a.get("pid") or ""')
                             if [ -n "$pid" ]; then port=$(ss -ltnp 2>/dev/null | grep "pid=${pid}," | grep -oE ':(80[0-9][0-9]|8[0-9]{3})' | head -1 | tr -d ':'); fi
                           fi ;;
      *) fail "current app $app cwd is not a release directory: $cwd" ;;
    esac
    case "$app" in
      *frontend*)
        [ -n "$port" ] || fail "current front $app has no PORT"
        got=$(served_build "$port")
        [ -n "$want" ] || fail "current front $app has no BUILD_ID in $cwd"
        [ "$got" = "$want" ] || fail "current front $app is registered against $cwd (build $want) but the process on $port serves '$got' - the name and the release disagree"
        case "$app" in *"$want"*|*"$(echo "$want" | tr 'A-Z' 'a-z')"*) : ;; esac
        note "current front $app: cwd $(basename "$cwd"), serves $got on $port"
        ;;
      *backend*)
        [ -n "$port" ] || fail "current backend $app has no PORT"
        listening "$port" || fail "current backend $app says port $port but nothing is listening there"
        pid=$(pid_on_port "$port")
        [ -n "$pid" ] || fail "could not read the pid on $port"
        args=$(sudo -n tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null || true)
        case "$args" in *"$cwd"*) note "current backend $app: cwd $(basename "$cwd"), cmdline names it, on $port" ;;
          *) fail "current backend $app is registered against $cwd but the process on $port runs: ${args:0:120}" ;;
        esac
        ;;
    esac
  done
  # No release other than the current colour may listen on anything but loopback. Only the
  # ports of pm2-managed releases are considered, so the box's own services (sshd on 22 and
  # the like) are not swept up in a rule about stale releases.
  pm2u jlist | python3 -c "
import json,sys
d=json.load(sys.stdin)
for a in d:
    e=a['pm2_env']
    port=(e.get('env') or {}).get('PORT') or ''
    if port:
        print(a['name'], port)
" | while read -r name port; do
    case "$name" in "$CUR_F"|"$CUR_B") continue ;; esac
    addr=$(ss -ltn 2>/dev/null | awk -v p=":$port\$" '$4 ~ p {print $4}' | head -1)
    [ -n "$addr" ] || continue
    case "$addr" in 127.0.0.1:*|\[::1\]:*) continue ;; esac
    fail "release app $name listens on $addr (port $port); a release that is not the current colour must be loopback-only"
  done
  note "no non-current release is bound to anything but loopback"
  ;;
post-start)
  NF_APP="${1:-}"; NB_APP="${2:-}"; NF_PORT="${3:-}"; NB_PORT="${4:-}"; EXPECT="${5:-}"
  [ -n "$NF_APP" ] && [ -n "$NB_APP" ] && [ -n "$EXPECT" ] || fail "usage: post-start <new_front_app> <new_back_app> <new_front_port> <new_back_port> <expected_build>"
  # 1. the new backend's OWN port must answer. The public path is not evidence about it.
  code=$(curl -s -m 5 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NB_PORT}/api/health" 2>/dev/null || echo 000); code=${code: -3}
  case "$code" in 2*) note "new backend answers $code on its own port $NB_PORT" ;;
    *) fail "new backend on $NB_PORT answered '$code' - refusing to move Caddy; the public API path is answered by the old colour until the reload and is not evidence about the new one" ;;
  esac
  # 2. the new front serves the expected build id.
  got=$(served_build "$NF_PORT")
  [ "$got" = "$EXPECT" ] || fail "new front on $NF_PORT serves '$got', expected '$EXPECT'"
  note "new front serves $got on $NF_PORT"
  # 3. the new front's BACKEND_URL port is the new backend's port, read from the process.
  fpid=$(pid_on_port "$NF_PORT")
  [ -n "$fpid" ] || fail "could not read the new front's pid on $NF_PORT"
  burl=$(sudo -n tr '\0' '\n' < "/proc/$fpid/environ" 2>/dev/null | sed -n 's/^BACKEND_URL=//p' | head -1)
  [ -n "$burl" ] || fail "new front has no BACKEND_URL in its environment; server-side fetches would fall back to localhost:8000"
  bport=$(printf '%s' "$burl" | sed -E 's|.*:([0-9]+)/?$|\1|')
  [ "$bport" = "$NB_PORT" ] || fail "new front points at BACKEND_URL=$burl (port $bport) but the new backend listens on $NB_PORT - this is the caste-hub defect of 2026-12-20"
  note "new front BACKEND_URL port $bport matches the new backend port"
  # 4. the new backend's record agrees with the release it runs.
  cwd=$(app_field "$NB_APP" 'e.get("pm_cwd","")')
  case "$cwd" in *manavivaha-back-*) note "new backend $NB_APP cwd $(basename "$cwd")" ;;
    *) fail "new backend $NB_APP cwd is '$cwd', not a release directory" ;;
  esac
  ;;
*) fail "usage: mv-preflight-flip.sh {static|post-start} ..." ;;
esac

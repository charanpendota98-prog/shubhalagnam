#!/usr/bin/env bash
# release-port-guard.sh - the backend port comes from the eco, never from a default in this script.
#
# WHY THIS EXISTS
# build-release.sh carried `BACK_PORT=${BACK_PORT:-8027}`. The backends on this box run on 8036 and
# 8038, so an unset variable produced a launcher for 8027. On 24 Dec at 14:05 the deploy lane ran
# the script without BACK_PORT: 8027 was written into run-api.sh and run-api.env, run-api.sh
# sources that env with `set -a` and passes --port explicitly, so it overrode the 8036 the eco had
# written correctly, the backend booted, logged "Application startup complete" and "Uvicorn running
# on http://127.0.0.1:8027", and the flip waited 60 seconds for a 200 on 8036 and refused. No
# outage - the refusal path worked - but the release did not ship and it cost a cycle. Every health
# signal said it had worked.
#
# A default that yields a healthy backend nothing can reach is worse than no default at all, so
# there is none here.
#
# WHAT IS THE SOURCE OF TRUTH, AND WHAT IS NOT
# The eco for the NEW colour: /home/ubuntu/eco-back-<sha8>.json, whose apps[0].env.PORT is the port
# the flip will wait on. This script can read it cheaply and it names the release it is building,
# so the number comes from the same place the flip gets it.
# IT IS NOT the previous release's run-api.env. That file holds the port of the colour that is
# SERVING, and a blue/green flip puts the new colour on the OTHER port - so carrying the serving
# port forward would build a launcher for the port the old backend is still holding. That is the
# same refusal as 8027, mirrored, and it was the first shape of this guard.
#
# WHAT IT DOES
#   resolve_back_port [explicit_back_port] [eco_path]
# sets resolved_port and port_note, returns 0, or returns 1 with port_reason set.
#   * the eco's PORT wins when it can be read, and an explicit BACK_PORT that disagrees with it is
#     refused, naming both numbers: the eco said X, the environment said Y.
#   * with no eco readable, an explicit BACK_PORT is used and the log says it was not corroborated.
#   * with no eco and no BACK_PORT the build refuses. That is the 24 Dec case: unset is the state
#     that produced 8027, so unset has to be loud.
#
# NO DEFAULT VALUE, ON PURPOSE. A fallback here would be the same mistake with a different number.

port_reason=""
port_note=""
resolved_port=""

port_set_reason(){ port_reason="$1"; }

# The backend port from an eco file, or empty. apps[0].env.PORT, which is how mv-eco.py writes it
# and how FLIP-INVOCATION.md section 1 reads it back.
port_from_eco(){
  local f="$1" p=""
  [ -f "$f" ] || return 0
  if command -v python3 >/dev/null 2>&1; then
    p=$(python3 - "$f" <<'PY' 2>/dev/null
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    a = (d.get("apps") or [{}])[0]
    p = (a.get("env") or {}).get("PORT")
    if p is not None:
        print(str(p).strip())
except Exception:
    pass
PY
)
  fi
  if [ -z "$p" ]; then
    p=$(sed -n 's/.*"PORT"[[:space:]]*:[[:space:]]*"\?\([0-9]\{1,\}\)"\?.*/\1/p' "$f" | head -1)
  fi
  printf '%s' "$p"
}

resolve_back_port(){
  local explicit="${1:-}" eco_path="${2:-}" eco_port=""
  resolved_port=""
  port_reason=""
  port_note=""

  if [ -n "$eco_path" ]; then
    if [ -f "$eco_path" ]; then
      eco_port=$(port_from_eco "$eco_path")
      if [ -z "$eco_port" ]; then
        port_note="the eco at $eco_path carries no apps[0].env.PORT"
      fi
    else
      port_note="there is no eco at $eco_path"
    fi
  else
    port_note="no eco path was given"
  fi

  if [ -n "$eco_port" ]; then
    case "$eco_port" in
      *[!0-9]*)
        port_set_reason "$eco_path says PORT=$eco_port, which is not a number."
        return 1
        ;;
    esac
    if [ "$eco_port" -lt 1024 ] || [ "$eco_port" -gt 65535 ]; then
      port_set_reason "$eco_path says PORT=$eco_port, which is not a port a backend can listen on."
      return 1
    fi
  fi

  if [ -z "$explicit" ]; then
    if [ -z "$eco_port" ]; then
      port_set_reason "BACK_PORT is unset and the new colour's port could not be read from the eco ($port_note). The port belongs to the eco, so this build will not default it: an unset BACK_PORT is exactly what wrote 8027 on 24 Dec and cost a cycle. Read apps[0].env.PORT out of /home/ubuntu/eco-back-<sha8>.json and pass BACK_PORT=<port>, or pass MV_ECO_BACK=<path to that eco> and let this read it."
      return 1
    fi
    resolved_port="$eco_port"
    port_note="taken from $eco_path"
    return 0
  fi

  case "$explicit" in
    *[!0-9]*)
      port_set_reason "BACK_PORT=$explicit is not a number."
      return 1
      ;;
  esac
  if [ "$explicit" -lt 1024 ] || [ "$explicit" -gt 65535 ]; then
    port_set_reason "BACK_PORT=$explicit is not a port a backend can listen on."
    return 1
  fi

  if [ -n "$eco_port" ] && [ "$eco_port" != "$explicit" ]; then
    port_set_reason "the eco says $eco_port and the environment said $explicit. The flip waits on the port in $eco_path, so a launcher on $explicit would produce a backend that boots, logs 'Application startup complete' and is never found - that is the 8027-against-8036 refusal of 24 Dec 14:05. Pass BACK_PORT=$eco_port, or pass nothing and let this read the eco."
    return 1
  fi

  resolved_port="$explicit"
  if [ -n "$eco_port" ]; then
    port_note="matches $eco_path"
  else
    port_note="passed explicitly and NOT corroborated by an eco ($port_note)"
  fi
  return 0
}

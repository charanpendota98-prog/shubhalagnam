#!/usr/bin/env bash
# release-port-guard.sh - the backend port comes from the running release, never from a default.
#
# WHY THIS EXISTS
# build-release.sh carried `BACK_PORT=${BACK_PORT:-8027}`. The backends on this box run on 8036
# and 8038, so an unset variable produced a launcher for 8027. On 24 Dec at 14:05 the deploy lane
# ran the script without BACK_PORT: it wrote 8027 into run-api.sh and run-api.env, run-api.sh
# sources that env with `set -a` and passes --port explicitly, so it overrode the 8036 that the
# eco had written correctly, the backend booted, logged "Application startup complete" and
# "Uvicorn running on http://127.0.0.1:8027", and the flip waited 60 seconds for a 200 on 8036
# and refused. No outage - the refusal path worked - but the release did not ship and it cost a
# cycle. Every health signal said it had worked.
#
# A default that yields a healthy backend nothing can reach is worse than no default at all, so
# there is no default here. The port is a property of the eco, and the copy of it this script can
# read cheaply and exactly is the previous release's run-api.env: the environment the running
# backend was actually started with. That file is already required two lines earlier, so this
# costs nothing.
#
# WHAT IT DOES
#   resolve_back_port <prev_run_api_env> [explicit_back_port] [explicit_eco_port]
# sets resolved_port and returns 0, or returns 1 with port_reason set. It writes nothing to
# stdout on purpose: a caller that captured stdout would run this in a subshell and lose
# port_reason with it, which would turn every refusal into an empty sentence.
#   * the previous release's env must carry `export PORT=<digits>`; absent, the build refuses.
#   * with nothing explicit, the port is carried forward.
#   * an explicit BACK_PORT equal to it is accepted.
#   * an explicit BACK_PORT that differs is refused UNLESS the caller also states the port the
#     eco gives the new colour (MV_ECO_PORT) and the two agree. A port that is genuinely moving
#     is then declared twice from two sources rather than typed once into a silence.
#
# NO DEFAULT VALUE, ON PURPOSE. A fallback here would be the same mistake with a different number.

port_reason=""
resolved_port=""

port_set_reason(){ port_reason="$1"; }

resolve_back_port(){
  local env_file="$1" explicit="${2:-}" eco="${3:-}" derived=""
  resolved_port=""
  port_reason=""

  if [ ! -f "$env_file" ]; then
    port_set_reason "there is no run-api.env at $env_file, so there is no port to carry forward."
    return 1
  fi
  if [ ! -r "$env_file" ]; then
    port_set_reason "$env_file is not readable by $(id -un)."
    return 1
  fi
  derived=$(sed -n 's/^export PORT=\([0-9]\{1,\}\)[[:space:]]*$/\1/p' "$env_file" | head -1)
  if [ -z "$derived" ]; then
    port_set_reason "$env_file carries no 'export PORT=<digits>' line, so the port the running backend uses cannot be read and this script will not guess one. The port belongs to the eco: read it there and pass BACK_PORT=<port> MV_ECO_PORT=<the same port>."
    return 1
  fi
  if [ "$derived" -lt 1024 ] || [ "$derived" -gt 65535 ]; then
    port_set_reason "$env_file says PORT=$derived, which is not a port a backend can listen on."
    return 1
  fi

  if [ -z "$explicit" ]; then
    resolved_port="$derived"
    return 0
  fi
  case "$explicit" in
    ''|*[!0-9]*)
      port_set_reason "BACK_PORT=$explicit is not a number."
      return 1
      ;;
  esac
  if [ "$explicit" = "$derived" ]; then
    resolved_port="$derived"
    return 0
  fi
  if [ -z "$eco" ]; then
    port_set_reason "BACK_PORT=$explicit disagrees with the port the running release uses ($derived, read from $env_file). The flip waits on the port the eco gives the new colour, so a launcher on $explicit would produce a backend that boots, logs 'Application startup complete' and is never found - that is the 8027-against-8036 refusal of 24 Dec 14:05. Pass nothing to carry $derived forward, or, if the port really is moving, pass BACK_PORT=$explicit MV_ECO_PORT=<the port the eco now gives the new colour>."
    return 1
  fi
  if [ "$eco" != "$explicit" ]; then
    port_set_reason "BACK_PORT=$explicit and MV_ECO_PORT=$eco disagree with each other and with the running release ($derived). A port move has to be stated the same way by the eco and by this build; two different numbers is the ambiguity this guard exists to refuse."
    return 1
  fi
  resolved_port="$explicit"
  return 0
}

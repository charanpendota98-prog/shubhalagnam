#!/usr/bin/env bash
# release-identity-guard.sh - the app pm2 starts and the app the release writes are the same app.
#
# WHY THIS EXISTS
# Two places name the new backend, and two different steps write them:
#   * build-release.sh writes `export name=manavivaha-backend-<sha8>` into the release's run-api.env;
#   * mv-flip.sh:539 reads the name pm2 will start straight out of the eco (`apps[0].name`), and
#     every stop, delete and rollback it does uses that name.
# If they disagree, pm2 runs an app the flip is not managing. It is healthy, it serves, and no check
# the flip makes can see it: the health probe goes to a port, the buildId comes from the release,
# the store compare reads the process it finds on that port. Everything says the flip worked and
# one colour is running outside the flip's bookkeeping - worse than any refusal, because a refusal
# costs a cycle and this costs a silent second colour.
#
# Same class as the BACK_PORT default, closed the same way: read the value from the file the other
# side also reads, compare, and refuse on disagreement rather than overriding.
#
# WHAT IT DOES
#   resolve_app_name <run_api_env> [eco_path] [expected_name]
# sets resolved_name and name_note, returns 0, or returns 1 with name_reason set.
#   * the env must carry a name; without one there is nothing to corroborate.
#   * when the eco is readable its apps[0].name must equal it, or the build refuses naming both.
#   * when the eco is not readable the env's name is used and the log says it was not corroborated
#     - the port guard's fourth case: a deliberate value is accepted, an uncorroborated one is
#     never presented as checked.
#   * when an expected name is given (manavivaha-backend-<sha8>), a disagreement refuses.

name_reason=""
name_note=""
resolved_name=""

name_set_reason(){ name_reason="$1"; }

name_from_eco(){
  local f="$1" n=""
  [ -f "$f" ] || return 0
  if command -v python3 >/dev/null 2>&1; then
    n=$(python3 - "$f" <<'PY' 2>/dev/null
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    print(((d.get("apps") or [{}])[0]).get("name") or "")
except Exception:
    pass
PY
)
  fi
  if [ -z "$n" ]; then
    n=$(sed -n 's/.*"name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$f" | head -1)
  fi
  printf '%s' "$n"
}

resolve_app_name(){
  local env_file="${1:-}" eco_path="${2:-}" expected="${3:-}" env_name="" eco_name=""
  resolved_name=""
  name_reason=""
  name_note=""

  if [ -z "$env_file" ] || [ ! -f "$env_file" ]; then
    name_set_reason "there is no run-api.env at ${env_file:-<none>} to read the app name from."
    return 1
  fi
  env_name=$(sed -n 's/^export name=\(.*\)$/\1/p' "$env_file" | head -1)
  if [ -z "$env_name" ]; then
    name_set_reason "$env_file carries no 'export name=<app>' line, so the app this release expects pm2 to run cannot be read."
    return 1
  fi

  if [ -n "$expected" ] && [ "$expected" != "$env_name" ]; then
    name_set_reason "$env_file names the app $env_name but this release is $expected. The launcher was written for a different release than the one being built."
    return 1
  fi

  if [ -n "$eco_path" ] && [ -f "$eco_path" ]; then
    eco_name=$(name_from_eco "$eco_path")
    if [ -z "$eco_name" ]; then
      name_note="the eco at $eco_path carries no apps[0].name"
    elif [ "$eco_name" != "$env_name" ]; then
      name_set_reason "the eco names the app $eco_name and this release writes $env_name. pm2 starts the eco's name and the flip stops and rolls back by it, so the release would run under a name the flip is not managing: healthy, serving, and invisible to every check the flip makes. Write the eco for this release (mv-eco.py) or pass MV_ECO_BACK=<the eco for this sha>."
      return 1
    else
      name_note="matches $eco_path"
    fi
  else
    name_note="no eco at ${eco_path:-<none>} to corroborate it"
  fi

  resolved_name="$env_name"
  return 0
}

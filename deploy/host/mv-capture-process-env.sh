#!/bin/bash
# Capture the RUNNING backend's environment into the state root, where the backup exports it.
#
# Why this exists: step 8 of REBUILD-ORDERED.md restores the values that live only in the
# running process. Until they are written down, the process is their only home, and if the box
# dies the step's honest output is a list of what was lost. backup39.state_files() exports
# *.json and *.jsonl at the TOP LEVEL of MANA_VIVAHA_STATE_DIR, so a file written here rides
# the next backup and comes back with the archive.
#
# It prints key NAMES and never a value: the file is 0600 and the archive is encrypted, the
# terminal is neither.
#
# PM2_HOME IS RESOLVED OR THE SCRIPT REFUSES - IT NEVER CALLS A BARE `pm2`. This box runs pm2
# under the app user's home (/home/manavivaha/.pm2). A `pm2` invoked without PM2_HOME uses
# $HOME/.pm2 instead and SPAWNS A SECOND GOD DAEMON: on 2026-12-25 that hazard was live in this
# script, because its first draft called `pm2 jlist` and `pm2 pid` bare, and the obvious way to
# run it - as root, from a plain shell - is exactly the way that spawns one. Two daemons over
# one set of apps is a second incident during a recovery, so the script now refuses instead.
#
# Run on the box, as root or as the app user:
#   ./mv-capture-process-env.sh                      # resolves PM2_HOME, then finds the backend app
#   ./mv-capture-process-env.sh mv-back-f1a84cf7     # explicit app name
#   PM2_HOME=/home/manavivaha/.pm2 ./mv-capture-process-env.sh
#   ./mv-capture-process-env.sh --selftest           # proves the refusal and the key split
set -euo pipefail

# Keys PM2 injects into every app's environment, plus the shell's own noise. They are not
# configuration: step 8 restores what the launcher decided, not what pm2 stamped on the process.
# They are still RECORDED, under their own key, so nothing is silently dropped.
PROCESS_NOISE_KEYS="pm_id vizion vizion_running pmx pm_uptime pm_exec_path pm_cwd pm_out_log_path \
pm_err_log_path pm_pid_path unique_id name namespace status restart_time unstable_restarts \
created_at autorestart autostart exec_mode exec_interpreter instances instance_var merge_logs \
treekill windowsHide km_link NODE_APP_INSTANCE NODE_CHANNEL_FD NODE_CHANNEL_SERIALIZATION_MODE \
PM2_JSON_PROCESSING PM2_USAGE SUDO_COMMAND SUDO_USER SUDO_UID SUDO_GID OLDPWD SHLVL _"

resolve_pm2_home() {
  # 1. An explicit PM2_HOME always wins.
  if [ -n "${PM2_HOME:-}" ]; then printf '%s' "$PM2_HOME"; return 0; fi
  # 2. The one other value this host really uses, and only when it is a directory.
  if [ -d /home/manavivaha/.pm2 ]; then printf '%s' /home/manavivaha/.pm2; return 0; fi
  # 3. Anything else would mean guessing, and guessing spawns a daemon.
  return 1
}

if [ "${1:-}" = "--selftest" ]; then
  fail=0
  got=$(PM2_HOME=/tmp/some-pm2-home resolve_pm2_home) || true
  [ "$got" = /tmp/some-pm2-home ] && echo "ok   an explicit PM2_HOME is used as given" \
    || { echo "FAIL explicit PM2_HOME ignored (got '$got')"; fail=1; }
  # With no explicit value the script may only use the app user's home, or refuse.
  if [ -d /home/manavivaha/.pm2 ]; then
    got=$(env -u PM2_HOME bash -c "$(declare -f resolve_pm2_home); resolve_pm2_home")
    [ "$got" = /home/manavivaha/.pm2 ] && echo "ok   the app user's pm2 home is resolved when it exists" \
      || { echo "FAIL did not resolve /home/manavivaha/.pm2 (got '$got')"; fail=1; }
  else
    if env -u PM2_HOME bash -c "$(declare -f resolve_pm2_home); resolve_pm2_home" >/dev/null; then
      echo "FAIL resolved a pm2 home that does not exist"; fail=1
    else echo "ok   refuses when there is no pm2 home to use"; fi
  fi
  # The split itself: a pm2 key must land in the noise bucket, a config key must not.
  split=$(PROCESS_NOISE_KEYS="$PROCESS_NOISE_KEYS" python3 - <<'PY'
import os
noise = set(os.environ["PROCESS_NOISE_KEYS"].split())
sample = {"pm_id": "3", "vizion": "false", "TSAP_AUTH_SECRET": "x", "PORT": "8038"}
print(",".join(sorted(k for k in sample if k in noise)), "|",
      ",".join(sorted(k for k in sample if k not in noise)))
PY
)
  # Root against another user's pm2 home must refuse rather than drive it.
  if [ "$(id -u)" = "0" ]; then
    PM2_HOME=/home/manavivaha/.pm2 bash -c 'true' 2>/dev/null || true
    if PM2_HOME=/home/manavivaha/.pm2 bash "$0" 2>&1 | grep -q "which root does not own"; then
      echo "ok   refuses to drive another user's daemon as root"
    else
      echo "FAIL did not refuse running as root against the app user's pm2 home"; fail=1
    fi
  fi
  case "$split" in
    "pm_id,vizion | PORT,TSAP_AUTH_SECRET") echo "ok   pm2 keys are separated from configuration keys" ;;
    *) echo "FAIL key split wrong: $split"; fail=1 ;;
  esac
  [ "$fail" = 0 ] && { echo "SELFTEST PASSED"; exit 0; } || { echo "SELFTEST FAILED"; exit 1; }
fi

APP="${1:-}"

PM2_HOME=$(resolve_pm2_home) || {
  echo "STOP: PM2_HOME is unset and /home/manavivaha/.pm2 does not exist." >&2
  echo "      Refusing to call pm2: without PM2_HOME it uses \$HOME/.pm2 and SPAWNS A SECOND GOD DAEMON." >&2
  echo "      Set PM2_HOME to the running daemon's home, e.g. PM2_HOME=/home/manavivaha/.pm2 $0" >&2
  exit 64
}
export PM2_HOME
[ -d "$PM2_HOME" ] || { echo "STOP: PM2_HOME=$PM2_HOME is not a directory" >&2; exit 64; }

# ROOT MAY NOT DRIVE ANOTHER USER'S DAEMON. pm2 with PM2_HOME set to a home root does not own
# can fail to reach the socket and start a daemon of its own in that directory, which is the
# same second-daemon hazard by another road. Root reads /proc fine; it is the pm2 call that is
# the problem, so refuse and name the one command that works.
if [ "$(id -u)" = "0" ] && [ "$PM2_HOME" != "${HOME:-/root}/.pm2" ]; then
  echo "STOP: running as root against PM2_HOME=$PM2_HOME, which root does not own." >&2
  echo "      Refusing: pm2 may not reach that daemon's socket as root and would start a second one." >&2
  echo "      Run it as the app user instead:  sudo -u manavivaha env PM2_HOME=$PM2_HOME $0 ${1:-}" >&2
  exit 64
fi

if [ -z "$APP" ]; then
  APP=$(pm2 jlist 2>/dev/null | python3 -c 'import json,sys
rows = json.load(sys.stdin)
names = [r.get("name","") for r in rows if r.get("name")]
hit = [n for n in names if "backend" in n] or [n for n in names if "back" in n]
print(hit[0] if hit else "")' 2>/dev/null || true)
fi
[ -n "$APP" ] || { echo "usage: $0 <pm2 app name>   (pm2 jlist printed no backend app; PM2_HOME=$PM2_HOME)"; exit 64; }

PID=$(pm2 pid "$APP" 2>/dev/null || true)
case "$PID" in
  ''|0) echo "STOP: pm2 reports no pid for $APP - nothing is running to capture"; exit 65 ;;
esac
[ -r "/proc/$PID/environ" ] || { echo "STOP: /proc/$PID/environ is not readable by $(id -un)"; exit 65; }

STATE="${MANA_VIVAHA_STATE_DIR:-}"
if [ -z "$STATE" ]; then
  # fall back to the value the launcher wrote, so this works from a plain shell
  STATE=$(sed -n 's/^MANA_VIVAHA_STATE_DIR=//p' /home/ubuntu/manavivaha-data/env/run-api.env 2>/dev/null | tail -1 || true)
fi
[ -n "$STATE" ] && [ -d "$STATE" ] || { echo "STOP: no usable MANA_VIVAHA_STATE_DIR (got '$STATE')"; exit 66; }

OUT="$STATE/process-env-$(date -u +%Y%m%dT%H%M%SZ).json"
umask 077
PROCESS_NOISE_KEYS="$PROCESS_NOISE_KEYS" python3 - "$PID" "$APP" "$OUT" <<'PY'
import datetime, json, os, sys
pid, app, out = sys.argv[1], sys.argv[2], sys.argv[3]
noise = set(os.environ.get("PROCESS_NOISE_KEYS", "").split())
env = {}
with open("/proc/%s/environ" % pid, "rb") as fh:
    for chunk in fh.read().split(b"\0"):
        if b"=" in chunk:
            k, v = chunk.split(b"=", 1)
            env[k.decode("utf-8", "replace")] = v.decode("utf-8", "replace")
try:
    cmdline = [c.decode("utf-8", "replace") for c in open("/proc/%s/cmdline" % pid, "rb").read().split(b"\0") if c]
except OSError:
    cmdline = []
# Split rather than filter: a pm2-injected key is not configuration, but dropping it silently
# would make the file claim the process did not have it. Both halves are recorded.
config_keys = {k: v for k, v in env.items() if k not in noise}
process_keys = {k: v for k, v in env.items() if k in noise}
doc = {"captured_at": datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
       "pid": int(pid), "app": app, "pm2_home": os.environ.get("PM2_HOME", ""),
       "cmdline": cmdline, "env": config_keys, "process_env_noise": process_keys}
tmp = out + ".tmp"
with open(tmp, "w") as fh:
    json.dump(doc, fh, indent=1, sort_keys=True)
os.replace(tmp, out)
os.chmod(out, 0o600)
print("captured %d configuration keys and %d pm2/process keys from pid %s into %s (0600)"
      % (len(config_keys), len(process_keys), pid, out))
print("configuration key names:", ",".join(sorted(config_keys)))
PY

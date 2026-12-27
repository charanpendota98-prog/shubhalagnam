#!/bin/bash
# Capture the RUNNING backend's environment into the state root, where the backup exports it.
#
# Why this exists: step 8 of REBUILD-ORDERED.md restores the values that live only in the
# running process. Until they are written down, the process is their only home, and if the box
# dies the step's honest output is a list of what was lost. backup39.state_files() exports
# *.json and *.jsonl at the TOP LEVEL of MANA_VIVAHA_STATE_DIR, so a file written here rides
# the next backup and comes back with the archive.
#
# The TERMINAL shows key NAMES and never a value. The FILE is a credential artefact: it holds
# every value in the running backend's environment, including ADMIN_KEY, RESEND_API_KEY,
# TSAP_AUTH_SECRET and MANA_VIVAHA_REFERRAL_SALT, and it lands in the state dir so it rides the
# next encrypted backup. Treat it as a secret, not as a report: 0600, never unpacked into /tmp,
# and shred any copy outside the state dir. The earlier comment here described only the safe half
# of a two-output script, which is worse than no comment - it is the sentence the next person
# reads instead of the code.
#
# Run on the box, as root or as the app user:
#   ./mv-capture-process-env.sh                 # finds the backend app by name
#   ./mv-capture-process-env.sh mv-back-f1a84cf7
set -euo pipefail

APP="${1:-}"
if [ -z "$APP" ]; then
  APP=$(pm2 jlist 2>/dev/null | python3 -c 'import json,sys
rows = json.load(sys.stdin)
names = [r.get("name","") for r in rows if r.get("name")]
hit = [n for n in names if "backend" in n] or [n for n in names if "back" in n]
print(hit[0] if hit else "")' 2>/dev/null || true)
fi
[ -n "$APP" ] || { echo "usage: $0 <pm2 app name>   (pm2 jlist printed no backend app)"; exit 64; }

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
python3 - "$PID" "$APP" "$OUT" <<'PY'
import datetime, json, os, sys
pid, app, out = sys.argv[1], sys.argv[2], sys.argv[3]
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
doc = {"captured_at": datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
       "pid": int(pid), "app": app, "cmdline": cmdline, "env": env}
tmp = out + ".tmp"
with open(tmp, "w") as fh:
    json.dump(doc, fh, indent=1, sort_keys=True)
os.replace(tmp, out)
os.chmod(out, 0o600)
print("captured %d keys from pid %s into %s (0600)" % (len(env), pid, out))
print("key names:", ",".join(sorted(env)))
PY

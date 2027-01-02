#!/usr/bin/env bash
PM2_HOME="${PM2_HOME:-/home/manavivaha/.pm2}"; export PM2_HOME
# ── WHICH FLIP IS FOR WHICH SITUATION, READ THIS FIRST ────────────────────────────────────────
#
# There are two flips in this directory and they are NOT interchangeable.
#
#   mv-flip.sh            BLUE/GREEN. Starts the new colour on IDLE ports beside the running old
#                         one, health-checks it there, reloads Caddy onto the new ports, and only
#                         then stops the old colour. Needs room for two colours at once: measured
#                         on this box, about 401MB of MemAvailable before it starts.
#
#   mv-flip-sameport.sh   PLANNED WINDOW (this file). Stops the old colour, starts the new one on
#                         the SAME ports, and NEVER touches Caddy. Needs room for one colour at a
#                         time: 330MB before the start and 150MB after, measured. Costs a public
#                         gap - 24s on the 2026-12-31 cutover - which blue/green does not.
#
# USE THIS ONE WHEN THE BOX CANNOT HOLD TWO COLOURS. On the 956MB Oracle VM that is every release:
# the two live processes together sit near 240MB resident and the box runs around 340MB available,
# so a blue/green start is a swap storm at best and an OOM at worst. That is not a preference, it is
# the reason this script exists.
#
# DO NOT REACH FOR mv-flip-abort.sh FROM THIS VARIANT. Its rollback assumes the old colour is still
# running on its own ports and Caddy has moved; here nothing moved, and the reverse operation is
# simply: stop the new pair, start the old pair on the same ports. This script does that inline.
#
# ── THE CONTRACT (what this variant does that mv-flip.sh does not) ────────────────────────────
#
#   1. SAME-PORT CUTOVER, CADDY UNTOUCHED. Old front and backend stopped, new pair started on the
#      same two loopback ports. The Caddyfile is hashed before and after and the hashes are
#      reported; a change is a failure, because nothing here has any business editing it.
#   2. A WHOLE-WINDOW PUBLIC POLLER. One request a second against the public /healthz for the
#      entire window, and the downtime is the gap between the last 200 before it and the first 200
#      after it. Not the gap between a process exit and a first answer: that number is smaller than
#      what a visitor experienced and it is the one blue/green reports.
#   3. A PRE-STOP MEMORY FORECAST. MemAvailable, SwapFree, pswpout and the old pair's RSS, plus
#      what MemAvailable should be once the pair is stopped. Printed BEFORE anything stops, so the
#      number that decides the start is on the record before it is spent.
#   4. A POST-STOP STORE SNAPSHOT. Taken at the moment the old colour is dead and before the new
#      one starts - the only moment that snapshot can be taken in this variant, and the side that
#      blue/green does not have. Kept root-only in /var/lib/manavivaha, never in /tmp.
#   5. TWO READINESS READS, EACH AGAINST ITS OWN PAGE'S BUDGET. /api/safety/tips at 800ms and
#      /internal/community-snapshot at 4000ms, both asserted on a NON-EMPTY body rather than a 200,
#      before the front is started. A listening backend is not a backend that answers the reads the
#      prerender makes.
#   6. A DURABLE PER-SECOND DOWNTIME LOG. /home/ubuntu/downtime-<sha8>.log, kept after the run, so
#      the gap can be re-derived later without trusting this script's own arithmetic.
#
# And, borrowed from mv-flip.sh because a script that can only report success is not a check:
# the flip marker that refuses a concurrent flip, a dry run with order assertions, the safety
# inputs that have no permissive default, memory/swap gates, a store proof carrying both doc_hash
# and sha256, and an outcome record for every ending.
#
# ── usage ─────────────────────────────────────────────────────────────────────────────────────
#   mv-flip-sameport.sh <sha> <new_front_eco> <new_back_eco> <rb_front_eco> <rb_back_eco> \
#                       <front_port> <back_port> <expected_build> <previous_build>
#
#   new_*_eco     the ecos whose apps will run the release (their cwd and env are read, not trusted)
#   rb_*_eco      the ecos to start again if this has to be rolled back (the old colour)
#   ports         the SAME two ports both colours use; refused if equal or if a listener is on them
#                 after the stop, because a port still bound means the old colour did not die
#
#   mv-backup.service is a precondition, not a detail. It waits for the hourly backup to be idle
#   for MV_BACKUP_QUIET_MIN minutes (default 10, up to MV_BACKUP_WAIT_S=900 of waiting) and then
#   refuses NAMING THE BACKUP AND ITS NEXT TIMER, because the backup's copy-out swaps the live
#   pair out (2027-01-02 00:19Z: front 66,908 kB, backend 97,924 kB of swap, same pids, minimum
#   223 MB inside the window) and a flip started there reads that footprint as the release's.
#
# ── exit codes ────────────────────────────────────────────────────────────────────────────────
#   0  flipped and verified             5  refused after the static checks, nothing stopped
#   1  rolled back after a real failure 6  the new colour never came up, rolled back
#   2  refused: configuration or a safety input was missing or malformed (nothing started)
#   3  refused: another flip holds the marker
#   4  dry run failed its own order assertions
#
set -u

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="${MV_SAMEPORT_SCRATCH:-/tmp/mv-sameport-$$}"
mkdir -p "$R" || { echo "cannot create scratch $R" >&2; exit 2; }

# The log is the durable record and the terminal is what a person watching the window reads, so a
# line goes to both. Redirecting stdout into the file instead would make the run silent at exactly
# the moment somebody needs to see it - and would make the dry run and the selftest unreadable.
LOG="${MV_SAMEPORT_LOG:-/home/ubuntu/sameport-flip-${SHA8:-unknown}.log}"
say(){ local m="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; printf '%s\n' "$m" | tee -a "$LOG" >/dev/null; printf '%s\n' "$m"; }
# One privilege idiom. "$1" is ONE string, already quoted by the caller: "$*" would re-split it and
# the shell would re-parse the pieces, so an argument containing a space would change meaning. Any
# redirection an elevated operation needs happens INSIDE the elevated shell, because `sudo cmd >
# file` does its `>` as the caller and fails on a root-owned directory.
priv(){ sudo -n sh -c "$1"; }

# ── SAFETY INPUTS HAVE NO PERMISSIVE DEFAULT ──────────────────────────────────────────────────
# A default looser than the rule is a silent hazard: a flip that proceeds on a margin nobody chose
# still reports success. These three are the rule's own numbers for this box and they are required.
MV_MIN_AVAILABLE_MB="${MV_MIN_AVAILABLE_MB:-}"
MV_MIN_AVAILABLE_MB_AFTER="${MV_MIN_AVAILABLE_MB_AFTER:-}"
MV_MAX_SWAPOUT_PAGES="${MV_MAX_SWAPOUT_PAGES:-}"
MV_READY_TIMEOUT_S="${MV_READY_TIMEOUT_S:-90}"
MV_PUBLIC_TIMEOUT_S="${MV_PUBLIC_TIMEOUT_S:-120}"
MV_DOWNTIME_DIR="${MV_DOWNTIME_DIR:-/home/ubuntu}"
MV_STORE_SNAPSHOT_DIR="${MV_STORE_SNAPSHOT_DIR:-/var/lib/manavivaha}"
MV_REPORTS_DIR="${MV_REPORTS_DIR:-/var/lib/manavivaha/reports}"
MV_PUBLIC_URL="${MV_PUBLIC_URL:-https://manavivaha.in}"

require_safety_inputs(){
  local v val bad=0
  for v in MV_MIN_AVAILABLE_MB MV_MIN_AVAILABLE_MB_AFTER MV_MAX_SWAPOUT_PAGES; do
    eval "val=\${$v:-}"
    if ! printf '%s' "${val:-}" | grep -Eq '^[0-9]+$'; then
      echo "REFUSING: $v is unset or not a whole number (got '${val:-}')." >&2
      bad=1
    fi
  done
  if [ "$bad" = 1 ]; then
    echo "  All three are safety inputs with no permissive default, because a default looser than" >&2
    echo "  the rule is a silent hazard: typing nothing must never be less safe than typing the" >&2
    echo "  right thing. The numbers this box runs:" >&2
    echo "    MV_MIN_AVAILABLE_MB=330        the planned-window before-start bar" >&2
    echo "    MV_MIN_AVAILABLE_MB_AFTER=250  floor 150 + margin 100" >&2
    echo "    MV_MAX_SWAPOUT_PAGES=16384     2.4x the 6,673 pages measured on a real attempt" >&2
    return 2
  fi
  return 0
}

# ── THE BACKUP WINDOW: A FLIP DOES NOT START INSIDE IT, AND A REFUSAL NAMES IT ────────────────
# mv-backup.sh copies state, sqlite, media and the runtime config and encrypts them, and its
# footprint pushes the LIVE pair into swap. Measured on 2027-01-02: the 00:19:20Z run left the
# front at 66,908 kB and the backend at 97,924 kB of swap with the SAME pids and restart_time 0,
# SwapFree fell by about 149 MB, and the box's own minimum inside that window was 223 MB. A flip
# that starts there reads the backup's footprint as if it were the release's, and then a refusal
# names a build that is fine - which is exactly what cost a day on 2027-01-01. So: wait for the
# window to clear, and when it cannot wait, refuse NAMING THE BACKUP AND ITS NEXT RUN.
MV_BACKUP_UNIT="${MV_BACKUP_UNIT:-mv-backup.service}"
MV_BACKUP_TIMER="${MV_BACKUP_TIMER:-mv-backup.timer}"
MV_BACKUP_QUIET_MIN="${MV_BACKUP_QUIET_MIN:-10}"
MV_BACKUP_WAIT_S="${MV_BACKUP_WAIT_S:-900}"

# The decision, as a pure function of what systemd reports and how long this run has waited.
#   refuse-running      the unit is running now: its footprint is live
#   wait <seconds>      it finished inside the quiet window and the wait budget has room
#   refuse-window <age> it finished inside the quiet window and the budget is spent
#   clear <age>         it is idle and outside the window (age in seconds, or "unknown")
backup_window_decision(){ # <active_state> <last_finish_epoch> <now_epoch> <quiet_min> <waited_s> <wait_max_s>
  local st="${1:-unknown}" fin="${2:-0}" now="${3:-0}" quiet="${4:-10}" waited="${5:-0}" wmax="${6:-900}"
  case "$st" in
    active|activating|reloading|deactivating) printf 'refuse-running\n'; return 0 ;;
  esac
  case "$fin" in ''|*[!0-9]*) fin=0 ;; esac
  if [ "$fin" -gt 0 ]; then
    local age=$(( now - fin ))
    if [ "$age" -lt $(( quiet * 60 )) ]; then
      if [ "$waited" -lt "$wmax" ]; then printf 'wait %s\n' "$(( quiet * 60 - age ))"; return 0; fi
      printf 'refuse-window %s\n' "$age"; return 0
    fi
    printf 'clear %s\n' "$age"; return 0
  fi
  printf 'clear unknown\n'
}

backup_last_finish_epoch(){ # epoch the unit last exited, or 0 when it has never run
  local s
  s=$(systemctl show "$MV_BACKUP_UNIT" -p InactiveExitTimestamp --value 2>/dev/null)
  case "${s:-}" in ''|n/a) echo 0; return 0 ;; esac
  date -u -d "$s" +%s 2>/dev/null || echo 0
}
backup_next_run(){ # the timer's next elapse, as systemd prints it, or "unknown"
  local s
  s=$(systemctl show "$MV_BACKUP_TIMER" -p NextElapseUSecRealtime --value 2>/dev/null)
  case "${s:-}" in ''|n/a) echo unknown ;; *) echo "$s" ;; esac
}

# The actor. Prints why it waited or refused, and returns 5 (nothing stopped) when it refuses.
await_backup_window(){
  local waited=0 st fin now dec rem age
  while :; do
    st=$(systemctl is-active "$MV_BACKUP_UNIT" 2>/dev/null || true)
    fin=$(backup_last_finish_epoch); now=$(date +%s)
    dec=$(backup_window_decision "$st" "$fin" "$now" "$MV_BACKUP_QUIET_MIN" "$waited" "$MV_BACKUP_WAIT_S")
    case "$dec" in
      clear\ *)
        age="${dec#clear }"
        if [ "$age" = "unknown" ]; then
          say "backup window: clear (${MV_BACKUP_UNIT} has never run on this box; nothing to wait for)"
        else
          say "backup window: clear (${MV_BACKUP_UNIT} idle, last exit $(( age / 60 )) min ago, quiet window ${MV_BACKUP_QUIET_MIN} min)"
        fi
        return 0 ;;
      wait\ *)
        rem="${dec#wait }"
        say "backup window: WAITING ${rem}s - ${MV_BACKUP_UNIT} exited $(( (now - fin) / 60 )) min ago and the quiet window is ${MV_BACKUP_QUIET_MIN} min. Its copy-out swaps the live pair out (measured 2027-01-02 00:19Z: front 66,908 kB, backend 97,924 kB, same pids), so a flip started now would read the backup's footprint instead of the release's. Waited ${waited}s of ${MV_BACKUP_WAIT_S}s; next timer $(backup_next_run)"
        sleep 15; waited=$(( waited + 15 )); continue ;;
      refuse-running)
        say "REFUSED: ${MV_BACKUP_UNIT} is running now (state ${st}). This is the BACKUP, not the release: its copy-out pushes the live pair into swap and the box's minimum falls to about 223 MB inside the window (measured 2027-01-02 00:19Z), so any memory number read now is the backup's footprint. Wait for it to finish, then start the flip. Next timer: $(backup_next_run). Nothing stopped, site untouched"
        return 5 ;;
      refuse-window\ *)
        age="${dec#refuse-window }"
        say "REFUSED: ${MV_BACKUP_UNIT} exited $(( age / 60 )) min ago, inside the ${MV_BACKUP_QUIET_MIN}-minute quiet window, and this run has already waited ${waited}s of its ${MV_BACKUP_WAIT_S}s budget. This is the BACKUP, not the release: its footprint swaps the live pair out (measured 2027-01-02 00:19Z: front 66,908 kB, backend 97,924 kB of swap, same pids) and the box's minimum fell to about 223 MB inside that window. Re-run once the window has cleared, or raise MV_BACKUP_WAIT_S deliberately. Next timer: $(backup_next_run). Nothing stopped, site untouched"
        return 5 ;;
    esac
  done
}

# ── THE PAGE GATE, ON THE RELEASE PATH ──────────────────────────────────────────────────────
# The gate existed, was installed, was selftested, and nothing on the path that ships releases
# called it: on 2027-01-02 a release went live and its only page cover was a person remembering to
# run S12 by hand. A gate on a checklist is not on the path. So the flip runs it itself, and a red
# gate drives the same inline rollback as any other failure.
#
# WHY AFTER THE SWAP AND NOT BEFORE: this variant stops the old colour before starting the new one,
# because the box cannot hold two colours - that is why the variant exists. A pre-swap gate would
# either gate the OLD build, which proves nothing about the new one, or need a second colour the box
# cannot hold. And the gate's own founding defect - a page that bakes its empty state because the
# backend was not ready when it rendered - can only be seen once the new front is answering.
#
# WHAT IT COSTS: about 45-60s added to "flip is done" while the release is live and unchecked, and
# on a red gate a SECOND outage (the rollback) on top of the swap's. That is the price of the check.
MV_PAGE_GATE="${MV_PAGE_GATE:-/home/ubuntu/bin/mv-postflip-pages.py}"
MV_PAGE_BASELINE="${MV_PAGE_BASELINE:-/home/ubuntu/bin/mv-postflip-pages-baseline.json}"
MV_PAGE_GATE_TIMEOUT_S="${MV_PAGE_GATE_TIMEOUT_S:-300}"

# The decision, as a pure function of the gate's exit code and how many routes it enumerated.
#   0 with routes   pass
#   0 with none     FAIL: a pass over an empty set is not a pass (the gate exits 2 for this, but a
#                   stub or a future edit could return 0 and mean nothing)
#   1               a route failed
#   2               no routes enumerated
#   3               usage or IO
#   124             the wall-clock bound was hit
page_gate_decision(){ # <exit-code> <route-count>
  local rc="${1:-}" routes="${2:-0}"
  case "$rc" in
    0) if [ "${routes:-0}" -gt 0 ] 2>/dev/null; then printf 'pass\n'; else printf 'fail the gate enumerated no routes\n'; fi ;;
    1) printf 'fail a route failed the gate\n' ;;
    2) printf 'fail the gate enumerated no routes\n' ;;
    3) printf 'fail the gate refused on usage or IO\n' ;;
    124) printf 'fail the gate exceeded its %ss bound\n' "$MV_PAGE_GATE_TIMEOUT_S" ;;
    *) printf 'fail the gate exited %s\n' "${rc:-nothing}" ;;
  esac
}

baseline_field(){ # <path> <field>
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2],""))' "$1" "$2" 2>/dev/null
}

# Which release is the baseline's record ABOUT? A sha cannot be ordered without git on this box, so
# this does not pretend to know which is "newer": it says what it can see, and the flip proceeds on
# anything that is not this release's own record - a record one release behind is legitimate and
# expected, because a baseline is recorded AFTER a flip and ratified after that. What it refuses on
# is a baseline it cannot read at all: fail closed, because a gate with no record fails every route
# and a silent pass is worse than a loud refusal.
baseline_freshness(){ # <baseline-build> <expected> <previous>
  local b="${1:-}" e="${2:-}" p="${3:-}"
  if [ -z "$b" ]; then printf 'unreadable\n'; return 0; fi
  if [ "$b" = "$e" ]; then printf 'same-release\n'; return 0; fi
  if [ "$b" = "$p" ]; then printf 'previous-release\n'; return 0; fi
  printf 'other-release\n'
}

PG_RESULT=""; PG_RC=""; PG_ROUTES=""; PG_OUT=""; PG_NEXT_DIR=""
run_page_gate(){
  PG_RESULT=""; PG_RC=""; PG_ROUTES=""; PG_OUT=""; PG_NEXT_DIR=""
  # Derived from the eco, never a glob: a glob can pick the PREVIOUS release's tree and the gate
  # would then enumerate routes that are not the ones being shipped.
  PG_NEXT_DIR="$(app_cwd "$NF_ECO")/.next"
  local bbuild bmeas fresh
  bbuild="$(baseline_field "$MV_PAGE_BASELINE" build)"
  bmeas="$(baseline_field "$MV_PAGE_BASELINE" measured_at)"
  fresh="$(baseline_freshness "$bbuild" "$EXPECT" "$PREV")"
  if [ ! -d "$PG_NEXT_DIR" ]; then
    PG_RESULT="fail the new tree has no .next at $PG_NEXT_DIR"
  elif [ ! -f "$MV_PAGE_BASELINE" ]; then
    PG_RESULT="fail no baseline at $MV_PAGE_BASELINE"
  elif [ "$fresh" = "unreadable" ]; then
    PG_RESULT="fail the baseline at $MV_PAGE_BASELINE carries no build field, so no route has a usable record"
  else
    # NEVER RETRIED. The gate asserts the FIRST response of every route, and a second pass would
    # request a stale ISR page, heal it, and turn a red into a green.
    PG_OUT=$(timeout -s KILL "${MV_PAGE_GATE_TIMEOUT_S}s" python3 "$MV_PAGE_GATE" \
               --base "http://127.0.0.1:$F_PORT" --next-dir "$PG_NEXT_DIR" --baseline "$MV_PAGE_BASELINE" 2>&1)
    PG_RC=$?
    PG_ROUTES=$(printf '%s\n' "$PG_OUT" | sed -n 's/^routes enumerated: \([0-9][0-9]*\).*/\1/p' | head -1)
    PG_RESULT=$(page_gate_decision "$PG_RC" "${PG_ROUTES:-0}")
  fi
  # ONE LINE, EVERY RUN, GREEN OR RED: the exit code, the route count, which release the baseline's
  # record is about, and the tree that was actually enumerated. Without the last two a red gate is
  # unattributable and a green one proves less than it looks.
  say "page gate: exit=${PG_RC:-none} routes=${PG_ROUTES:-none} baseline_build=${bbuild:-none} baseline_measured_at=${bmeas:-none} record=${fresh} next-dir=${PG_NEXT_DIR} -> ${PG_RESULT}"
  return 0
}

page_gate_or_rollback(){
  run_page_gate
  case "$PG_RESULT" in
    pass) say "page gate: PASS on ${PG_ROUTES} route(s) against the ${EXPECT:0:8} record"; return 0 ;;
  esac
  printf '%s\n' "$PG_OUT" | tail -25 | while IFS= read -r l; do say "  gate| $l"; done
  rollback "the page gate failed: ${PG_RESULT#fail } (baseline build $(baseline_field "$MV_PAGE_BASELINE" build), measured_at $(baseline_field "$MV_PAGE_BASELINE" measured_at), next-dir ${PG_NEXT_DIR}, exit ${PG_RC:-none})"
}

# ── THE PURE PIECES, DEFINED BEFORE ANY ARGUMENT IS READ SO THE SELFTEST NEEDS NO FLIP ────────

# MemAvailable once the old pair is stopped: current + the pair's own resident set. This is the
# forecast, not the gate - the gate is what the measured number is compared against afterwards.
forecast_after_stop(){ # <memavailable_mb> <front_rss_mb> <back_rss_mb>
  local m="${1:-0}" f="${2:-0}" b="${3:-0}"
  printf '%s\n' "$(( m + f + b ))"
}

# The downtime, from a poller log of "<epoch> <http_code>" lines. Last 200 before the first non-200,
# first 200 after it. UNMEASURED rather than zero when either side is missing: a window with no
# 200 on one side did not prove zero downtime, it proved the poller saw nothing usable.
compute_downtime(){ # <poll-log>
  local log="${1:-}" last=0 first=0 bad=0 n=0 t c
  [ -s "$log" ] || { printf 'last200=0 first200=0 DOWNTIME_S=UNMEASURED samples=0 reason=no-poller-log\n'; return 0; }
  while read -r t c; do
    [ -n "${t:-}" ] || continue
    n=$((n+1))
    if [ "$bad" = "0" ]; then
      [ "$c" = "200" ] && last="$t"
      [ "$c" != "200" ] && bad=1
    elif [ "$first" = "0" ]; then
      [ "$c" = "200" ] && first="$t"
    fi
  done < "$log"
  if [ "$last" != "0" ] && [ "$first" != "0" ] && [ "$first" -ge "$last" ]; then
    printf 'last200=%s first200=%s DOWNTIME_S=%s samples=%s\n' "$last" "$first" "$((first-last))" "$n"
  elif [ "$bad" = "0" ] && [ "$n" -gt 0 ]; then
    # The poller covered the window and never saw a non-200: the gap is a measured ZERO. Reporting
    # UNMEASURED here would hide a good run behind a shrug, which is the same defect in reverse.
    printf 'last200=%s first200=%s DOWNTIME_S=0 samples=%s reason=no-gap-observed\n' "$last" "$last" "$n"
  else
    printf 'last200=%s first200=%s DOWNTIME_S=UNMEASURED samples=%s reason=no-200-on-one-side\n' "$last" "$first" "$n"
  fi
}

# A marker held by a live, recent, other pid refuses the flip. Age alone is not enough: a marker
# left by a killed flip is taken over and said so, which is why the pid is tested.
marker_decision(){ # <marker-file> <my-pid> <now-epoch> <max-age-s>
  local f="${1:-}" me="${2:-0}" now="${3:-0}" max="${4:-1800}" opid oage
  [ -f "$f" ] || { printf 'none\n'; return 0; }
  opid=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('pid',0))" "$f" 2>/dev/null || echo 0)
  oage=$(( now - $(stat -c %Y "$f" 2>/dev/null || echo "$now") ))
  if [ "$oage" -lt "$max" ] && [ "$opid" != "$me" ] && kill -0 "$opid" 2>/dev/null; then
    printf 'refuse %s %s\n' "$opid" "$oage"; return 0
  fi
  printf 'takeover %s %s\n' "$opid" "$oage"
}

# The reads the prerender makes, each against the budget its own page allows. A row is
# path|budget_ms|nonempty|pages-that-depend-on-it. Adding a row is how a new prerender read gets
# covered; the parameterised routes that read per request cannot be probed without inventing a
# slug, and this list does not pretend otherwise.
readiness_reads(){
  cat <<'ROWS'
/api/safety/tips|800|nonempty|/safety, /en/safety (the page's own fetch timeout)
/internal/community-snapshot|4000|nonempty|the caste pages and their indexability metadata
ROWS
}

eco_field(){ # <eco-json> <dotted-path e.g. apps.0.cwd>
  local f="${1:-}" p="${2:-}"
  python3 - "$f" "$p" <<'PY' 2>/dev/null
import json,sys
d=json.load(open(sys.argv[1]))
cur=d
for part in sys.argv[2].split('.'):
    cur = cur[int(part)] if part.isdigit() else cur[part]
print(cur)
PY
}
# Defined here, beside eco_field, because the SELFTEST runs before the run section and a page gate
# that derives its tree from an eco must be testable without a flip.
app_cwd(){ eco_field "$1" apps.0.cwd; }

eco_port(){ # <eco-json> -> the port its env carries, or empty
  local f="${1:-}"
  python3 - "$f" <<'PY' 2>/dev/null
import json,sys
d=json.load(open(sys.argv[1]))
a=d.get("apps",[{}])[0]
env=a.get("env",{}) or {}
p=env.get("PORT")
if p in (None,""):
    # some ecos carry the port inside a shell-ish value; look for PORT=<n> anywhere in the values
    import re
    for v in list(env.values())+[a.get("args","") or "", a.get("script","") or ""]:
        m=re.search(r"(?:^|\s)PORT=(\d+)", str(v))
        if m: p=m.group(1); break
print(p or "")
PY
}

# The order assertions are the dry run's whole value: a page gate or a readiness probe that has
# drifted after the stop leaves every operation still passing while the flip takes the site down
# for longer than it should. Each pattern must appear, and appear in this order.
assert_order(){ # <dry-run-log>
  local log="${1:-}" pat last=0 n=0 fail=0 line
  [ -s "$log" ] || { echo "ORDER FAIL: no dry-run log"; return 1; }
  for pat in "backup window" "migration apply" "migration gate" "forecast before the stop" "start the public poller" "stop the old front" "post-stop store snapshot" \
             "readiness reads before the front" "start the new front" "page gate" "public identity" "stop the poller and compute downtime"; do
    line=$(grep -n "$pat" "$log" | head -1 | cut -d: -f1)
    n=$((n+1))
    if [ -z "$line" ]; then echo "ORDER FAIL: '$pat' is not in the dry run"; fail=1; continue; fi
    if [ "$line" -le "$last" ]; then echo "ORDER FAIL: '$pat' appears before the step it must follow"; fail=1; fi
    last="$line"
  done
  [ "$fail" = "0" ] && echo "DRY RUN ORDER OK: $(printf '%s' "$n") steps, in the contract's order"
  return "$fail"
}

# ── THE DUMP KEEPS ONLY WHAT IS RUNNING ─────────────────────────────────────────────────────
# pm2 resurrect does NOT look at an entry's status: it reads the dump, takes the names already in
# the running list, and starts every dump name that is not in it (pm2 7.0.4, lib/API/Startup.js,
# the `tostart` filter). On a fresh boot the running list is empty, so every entry starts. A dump
# carrying stopped colours therefore resurrects them all, onto the same two ports, and
# autorestart=true turns each port loser into a restart loop. Measured on this box 2027-01-02: the
# dump held five colour pairs, so a reboot would have started ten processes; resurrecting that
# dump in a throwaway PM2_HOME started both members of every pair and the front logged EADDRINUSE
# on 127.0.0.1:3048 within seconds. So the dump is pruned to the online entries after pm2 writes it.
# The pure part is separate from the writer so the selftest can exercise it without root or a flip.
dump_online_only(){ # <dump-path> -> the online entries as a JSON array on stdout
  jq '[ .[] | select(.status == "online") ]' "${1:-}" 2>/dev/null
}

prune_dump_path(){ # <dump-path> -> 0 when the dump now carries only online entries
  local d="${1:-}" n
  [ -f "$d" ] || { say "dump prune: no dump at $d, left alone"; return 1; }
  n=$(dump_online_only "$d" | jq 'length' 2>/dev/null)
  case "${n:-}" in
    ''|0) say "dump prune: $d has no online entry, left alone"; return 1 ;;
  esac
  dump_online_only "$d" | priv "cat > '$d.new'" || { say "dump prune: could not stage $d.new"; return 1; }
  priv "chmod --reference='$d' '$d.new' && chown --reference='$d' '$d.new' && mv -f '$d.new' '$d'" \
    || { say "dump prune: could not replace $d"; return 1; }
  say "dump prune: $d now carries $(priv "jq 'length' '$d'" 2>/dev/null) online entry(ies), so a resurrect starts that many"
  return 0
}

# ── THE MIGRATION APPLY AND GATE, WHICH THIS VARIANT DID NOT HAVE ────────────────────────────
# The two-colour flip runs these two (mv-flip.sh, the apply then the gate). This variant did not,
# and this variant is the one that actually performs the cutover on this box - so a release
# carrying a new migration would deploy without it, with every other check green and the database
# quietly disagreeing with the code. That is the defect these two functions close.
#
# ORDER: APPLY, THEN GATE. The gate refuses when a migration the release carries is not RECORDED,
# and applying is what records it. Check-then-apply deadlocks on the first release that carries a
# real migration, so the gate runs as a post-condition that proves the recording landed on the
# real store rather than a promise in a manifest.
#
# WHERE IT RUNS, and this is the part that had to be adapted rather than copied: the two-colour
# flip applies while both colours are still up. This variant stops the old colour before the new
# one starts, so the only place a refusal costs nothing is after the backup window clears and
# before the poller starts and before anything is stopped. A gate that ran later could only
# refuse into a 502.
#
# THE INTERPRETER IS NOT NEGOTIABLE. The apply uses the release's own venv python, read from the
# release's run-api.sh by mv-migrate-apply.py itself. System python3 cannot import enterprise_sql
# at all: it does "from PIL import Image" at module level.
#
# THREE LIMITS, stated where the next person will read them:
#   1. SQL migrations only. A member-store JSON migration like 003 keeps its own explicit runner;
#      the manifest exempts the ones that are safe to leave unapplied.
#   2. Additive, not destructive. An unrecorded migration the manifest does not classify
#      additive_safe is REFUSED by name, because applying DDL while the old colour serves is safe
#      for additive and unsafe for destructive.
#   3. On the first flip that carries a real migration this writes to the member store as part of
#      the flip. That is why the failure path stops rather than continuing.
MV_MIGRATE_APPLY_PY="${MV_MIGRATE_APPLY_PY:-/home/ubuntu/bin/mv-migrate-apply.py}"
MV_MIGRATION_GATE_PY="${MV_MIGRATION_GATE_PY:-/home/ubuntu/bin/mv-migration-gate.py}"
MV_MIG_MANIFEST="${MV_MIG_MANIFEST:-/home/ubuntu/bin/migrations.manifest.json}"
MV_MIG_STATE_DIR="${MV_MIG_STATE_DIR:-/home/ubuntu/manavivaha-data/state}"
MV_MIG_STORE="${MV_MIG_STORE:-/home/ubuntu/manavivaha-data/state/data_db.json}"
MV_MIG_RECORDS="${MV_MIG_RECORDS:-/var/lib/manavivaha/reports}"

migration_step(){ # <apply|gate> <release-root> -> 0 ok | 1 could not run | 2 refused or failed
  local which="${1:-}" root="${2:-}" py
  case "$which" in
    apply) py="$MV_MIGRATE_APPLY_PY" ;;
    gate)  py="$MV_MIGRATION_GATE_PY" ;;
    *) say "migration step: '$which' is neither apply nor gate"; return 1 ;;
  esac
  # A CHECK THAT CANNOT SEE ITS SUBJECT MUST NOT PASS. An unnamed tree or a missing runner is a
  # refusal, not a silent skip: both of them mean the question was never asked.
  [ -n "$root" ] || { say "migration $which: the release tree could not be named, so the question was never asked"; return 2; }
  [ -f "$py" ] || { say "migration $which: no runner at $py, so the question was never asked"; return 2; }
  # The runner is named by the environment, so its identity is proved before it runs: executable,
  # and its sha256 printed, so the log names the bytes that decided the flip rather than a path
  # somebody set. gate:parity checks these two conditions by name, and a path that is not
  # executable would have failed anyway - later, and with a message about python3.
  case "$which" in
    apply)
      [ -x "$MV_MIGRATE_APPLY_PY" ] || { say "migration apply: $MV_MIGRATE_APPLY_PY is not executable, so the question was never asked"; return 2; }
      say "migration apply: runner $MV_MIGRATE_APPLY_PY sha256 $(sha256sum "$MV_MIGRATE_APPLY_PY" | cut -d' ' -f1)"
      ;;
    gate)
      [ -x "$MV_MIGRATION_GATE_PY" ] || { say "migration gate: $MV_MIGRATION_GATE_PY is not executable, so the question was never asked"; return 2; }
      say "migration gate: runner $MV_MIGRATION_GATE_PY sha256 $(sha256sum "$MV_MIGRATION_GATE_PY" | cut -d' ' -f1)"
      ;;
  esac
  if [ "$which" = "apply" ]; then
    python3 "$py" --release-root "$root" --manifest "$MV_MIG_MANIFEST" \
      --state-dir "$MV_MIG_STATE_DIR" --store "$MV_MIG_STORE" \
      --record-dir "$MV_MIG_RECORDS" --release-sha "${SHA:-unknown}"
  else
    python3 "$py" --migrations-dir "$root/backend/migrations" --manifest "$MV_MIG_MANIFEST" \
      --state-dir "$MV_MIG_STATE_DIR" --store "$MV_MIG_STORE" \
      --record-dir "$MV_MIG_RECORDS" --release-sha "${SHA:-unknown}"
  fi
}

# ── SELFTEST ──────────────────────────────────────────────────────────────────────────────────
# Every pure piece above is exercised here against a fixture, including the red cases. A gate
# nobody has seen fail is a gate nobody tested, and this one is wired into CI.
if [ "${MV_SAMEPORT_SELFTEST:-0}" = "1" ]; then
  fail=0
  expect(){ local want="$1" got="$2" label="$3"; if [ "$want" = "$got" ]; then echo "PASS $label"; else echo "FAIL $label (want '$want' got '$got')"; fail=$((fail+1)); fi; }

  # safety inputs
  ( MV_MIN_AVAILABLE_MB=""; MV_MIN_AVAILABLE_MB_AFTER=""; MV_MAX_SWAPOUT_PAGES=""; require_safety_inputs ) >/dev/null 2>&1; expect 2 $? "no safety inputs at all is refused"
  ( MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=""; MV_MAX_SWAPOUT_PAGES=16384; require_safety_inputs ) >/dev/null 2>&1; expect 2 $? "a missing after-floor is refused"
  ( MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=lots; MV_MAX_SWAPOUT_PAGES=16384; require_safety_inputs ) >/dev/null 2>&1; expect 2 $? "a non-numeric floor is refused"
  ( MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=250; MV_MAX_SWAPOUT_PAGES=""; require_safety_inputs ) >/dev/null 2>&1; expect 2 $? "a missing swap bound is refused"
  ( MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=250; MV_MAX_SWAPOUT_PAGES=16384; require_safety_inputs ) >/dev/null 2>&1; expect 0 $? "the rule's own three numbers pass"

  # forecast arithmetic
  expect 653 "$(forecast_after_stop 416 117 120)" "forecast adds the pair to MemAvailable (the 2026-12-31 numbers)"
  expect 0 "$(forecast_after_stop 0 0 0)" "forecast of nothing is nothing"

  # downtime arithmetic, including the two shapes that must NOT read as zero
  d1="$R/dt1.log"; printf '100 200\n101 200\n102 502\n103 000\n104 200\n105 200\n' > "$d1"
  expect "last200=101 first200=104 DOWNTIME_S=3 samples=6" "$(compute_downtime "$d1")" "downtime is last-200 to first-200"
  d2="$R/dt2.log"; printf '100 200\n101 200\n102 200\n' > "$d2"
  expect "last200=102 first200=102 DOWNTIME_S=0 samples=3 reason=no-gap-observed" "$(compute_downtime "$d2")" "a full log with no non-200 is a measured zero, not UNMEASURED"
  d3="$R/dt3.log"; printf '100 000\n101 000\n102 200\n' > "$d3"
  expect "last200=0 first200=102 DOWNTIME_S=UNMEASURED samples=3 reason=no-200-on-one-side" "$(compute_downtime "$d3")" "no 200 before the gap is UNMEASURED, and the first 200 after it is still reported"
  expect "last200=0 first200=0 DOWNTIME_S=UNMEASURED samples=0 reason=no-poller-log" "$(compute_downtime "$R/does-not-exist.log")" "a missing poller log is not a zero"

  # eco parsing, against a fixture rather than the box
  e1="$R/eco-front.json"
  printf '{"apps":[{"name":"app-front","cwd":"/home/ubuntu/front-abc","env":{"PORT":"3048","BACKEND_URL":"http://127.0.0.1:8038"}}]}\n' > "$e1"
  expect "/home/ubuntu/front-abc" "$(eco_field "$e1" apps.0.cwd)" "eco cwd read by path"
  expect "3048" "$(eco_port "$e1")" "eco port read from env"
  expect "app-front" "$(eco_field "$e1" apps.0.name)" "eco app name read by path"

  # marker decisions: live other pid refuses, dead pid is taken over, absent is none
  m="$R/marker.json"; printf '{"pid":%d}\n' $$ > "$m"
  expect "takeover $$ 0" "$(marker_decision "$m" $$ "$(date +%s)" 1800)" "my own marker is not a conflict"
  expect "refuse" "$(marker_decision "$m" 0 "$(date +%s)" 1800 | cut -d' ' -f1)" "a live other pid refuses"
  expect "none" "$(marker_decision "$R/no-marker.json" 0 "$(date +%s)" 1800)" "no marker is none"
  printf '{"pid":999999}\n' > "$m"
  expect "takeover 999999 0" "$(marker_decision "$m" 0 "$(date +%s)" 1800)" "a dead pid's marker is taken over"

  # THE BACKUP WINDOW, INCLUDING THE RED DIRECTION. A guard nobody has seen refuse is the thing
  # this board spent a night deleting, so every branch here is asserted, in both directions.
  expect "refuse-running" "$(backup_window_decision active 1798837169 1798837300 10 0 900)" "a backup running now refuses"
  expect "refuse-running" "$(backup_window_decision activating 0 1798837300 10 0 900)" "a backup still activating refuses"
  expect "wait 480" "$(backup_window_decision inactive 1798837180 1798837300 10 0 900)" "two minutes after a backup the flip waits for the rest of the quiet window"
  expect "refuse-window 120" "$(backup_window_decision inactive 1798837180 1798837300 10 900 900)" "inside the window with the budget spent, it refuses and the age is reported"
  expect "clear 1800" "$(backup_window_decision inactive 1798835500 1798837300 10 0 900)" "thirty minutes after a backup the flip proceeds"
  expect "clear unknown" "$(backup_window_decision inactive 0 1798837300 10 0 900)" "a unit that never ran is not a window"
  expect "clear 660" "$(backup_window_decision failed 1798836640 1798837300 10 0 900)" "a failed run eleven minutes old is outside the window"
  expect "wait 30" "$(backup_window_decision inactive 1798837270 1798837300 1 0 900)" "a one-minute quiet window waits the remaining 30s, not ten minutes"
  expect "clear 60" "$(backup_window_decision inactive 1798837240 1798837300 1 0 900)" "at exactly the quiet-window edge the flip proceeds"

  # THE ACTOR, NOT ONLY THE ARITHMETIC: a stub systemctl, so the guard is seen refusing and seen
  # passing on the same code path a flip would take. Red first.
  stub="$R/stub"; mkdir -p "$stub"
  cat > "$stub/systemctl" <<'STUBEOF'
#!/bin/bash
case "$*" in
  *is-active*)            echo "${STUB_STATE:-inactive}" ;;
  *InactiveExitTimestamp*) echo "${STUB_FIN:-n/a}" ;;
  *NextElapseUSecRealtime*) echo "Sat 2027-01-02 01:19:39 UTC" ;;
  *)                      echo "" ;;
esac
STUBEOF
  chmod +x "$stub/systemctl"
  run_guard(){ # <state> <finish-human> <budget> <outfile>
    ( PATH="$stub:$PATH" STUB_STATE="$1" STUB_FIN="$2" MV_BACKUP_WAIT_S="$3" \
      MV_SAMEPORT_LOG="$R/guard.log" MV_BACKUP_UNIT=mv-backup.service MV_BACKUP_QUIET_MIN=10 \
      await_backup_window ) > "$4" 2>&1
  }
  fin_recent=$(date -u -d '-2 minutes' '+%Y-%m-%d %H:%M:%S UTC')
  fin_old=$(date -u -d '-30 minutes' '+%Y-%m-%d %H:%M:%S UTC')
  run_guard active "$fin_old" 0 "$R/bw-run.log";  expect 5 $? "RED: a running backup refuses the flip"
  grep -q "REFUSED: mv-backup.service is running now" "$R/bw-run.log"; expect 0 $? "the running refusal names the backup unit"
  grep -q "Next timer: Sat 2027-01-02 01:19:39 UTC" "$R/bw-run.log"; expect 0 $? "the refusal names the next timer"
  grep -q "not the release" "$R/bw-run.log"; expect 0 $? "the refusal says it is the backup and not the release"
  run_guard inactive "$fin_recent" 0 "$R/bw-win.log"; expect 5 $? "RED: a backup two minutes old with no budget refuses the flip"
  grep -q "exited 2 min ago, inside the 10-minute quiet window" "$R/bw-win.log"; expect 0 $? "the window refusal names the age and the window"
  run_guard inactive "$fin_old" 0 "$R/bw-ok.log"; expect 0 $? "GREEN: a backup thirty minutes old lets the flip proceed"
  grep -q "backup window: clear" "$R/bw-ok.log"; expect 0 $? "the passing direction says clear and why"
  run_guard inactive "n/a" 0 "$R/bw-never.log"; expect 0 $? "GREEN: a box whose backup has never run is not blocked"

  # THE PAGE GATE'S DECISION, IN BOTH DIRECTIONS, including the exit code that must never read as
  # green: 2 means the gate enumerated NO ROUTES, and a pass over an empty set is the quietest
  # failure there is. A gate nobody has seen fail is a gate nobody tested.
  expect "pass" "$(page_gate_decision 0 130)" "GREEN: exit 0 with routes is a pass"
  expect "fail the gate enumerated no routes" "$(page_gate_decision 0 0)" "RED: exit 0 with NO routes is not a pass"
  expect "fail a route failed the gate" "$(page_gate_decision 1 128)" "RED: exit 1 fails the flip"
  expect "fail the gate enumerated no routes" "$(page_gate_decision 2 0)" "RED: exit 2 fails the flip"
  expect "fail the gate refused on usage or IO" "$(page_gate_decision 3 0)" "RED: exit 3 fails the flip"
  expect "fail the gate exceeded its 300s bound" "$(page_gate_decision 124 0)" "RED: a wall-clock timeout is a failure"
  expect "fail the gate exited 9" "$(page_gate_decision 9 130)" "RED: an unknown exit is a failure, not a pass"

  # THE BASELINE'S RECORD, classified rather than ordered: a sha cannot be ordered without git on
  # this box, so the flip says which release the record is about and refuses only when it cannot
  # read one at all.
  expect "same-release" "$(baseline_freshness bb bb cc)" "a record for THIS release is recognised"
  expect "previous-release" "$(baseline_freshness cc bb cc)" "a record one release behind is recognised, and the flip proceeds"
  expect "other-release" "$(baseline_freshness aa bb cc)" "a record for another release is named as such"
  expect "unreadable" "$(baseline_freshness "" bb cc)" "a baseline with no build field is unreadable, which fails closed"

  # THE ACTOR, NOT ONLY THE ARITHMETIC: a stub gate driven through the REAL call site, green then
  # red. rollback() is replaced inside the subshell so the assertion is about the call site and the
  # reason it carries - pm2 is not touched, and nothing here can flip anything.
  mkdir -p "$R/fixture-front/.next"
  e2="$R/eco-gate.json"
  printf '{"apps":[{"name":"app-front","cwd":"%s","env":{"PORT":"3048"}}]}\n' "$R/fixture-front" > "$e2"
  printf '{"build":"bb","measured_at":"2027-01-02T00:00:00Z","routes":{"/":1}}\n' > "$R/baseline-fixture.json"
  gate_stub="$R/stub-gate.py"
  cat > "$gate_stub" <<'GATESTUB'
import os, sys
print("routes enumerated: 130 (128 prerendered HTML, 2 non-HTML artefacts)")
sys.exit(int(os.environ.get("STUB_GATE_RC", "0")))
GATESTUB
  gate_run(){ # <stub-exit-code> ; prints what the call site said, exits with what the call site exited with
    (
      rollback(){ echo "ROLLBACK-CALLED $*"; exit 6; }
      MV_PAGE_GATE="$gate_stub"; MV_PAGE_BASELINE="$R/baseline-fixture.json"
      MV_SAMEPORT_LOG="$R/gate.log"; NF_ECO="$e2"; EXPECT=bb; PREV=cc; F_PORT=3048
      STUB_GATE_RC="$1"; export MV_PAGE_GATE MV_PAGE_BASELINE MV_SAMEPORT_LOG STUB_GATE_RC
      page_gate_or_rollback
    ) 2>&1
  }
  out_green=$(gate_run 0); expect 0 $? "GREEN: a passing gate lets the flip continue"
  printf '%s' "$out_green" | grep -q "page gate: PASS on 130 route" ; expect 0 $? "the passing direction names PASS and the route count"
  printf '%s' "$out_green" | grep -q "baseline_build=bb" ; expect 0 $? "the passing direction prints the baseline's build on the record"
  out_red=$(gate_run 1); expect 6 $? "RED: a gate returning 1 drives the inline rollback, exit 6"
  printf '%s' "$out_red" | grep -q "ROLLBACK-CALLED the page gate failed: a route failed the gate" ; expect 0 $? "the red path carries the gate's own reason into the rollback"
  printf '%s' "$out_red" | grep -q "baseline build bb" ; expect 0 $? "the red path names the baseline's build"
  printf '%s' "$out_red" | grep -q "next-dir $R/fixture-front/.next" ; expect 0 $? "the red path names the tree it gated, derived from the eco"
  out_none=$(gate_run 2); expect 6 $? "RED: exit 2, no routes enumerated, also drives the rollback"
  out_timeout=$(gate_run 124); expect 6 $? "RED: a wall-clock timeout drives the rollback"

  # order assertions: the contract's order passes, a swap of two steps fails
  good="$R/order-good.log"
  printf 'x\nbackup window\nmigration apply\nmigration gate\nforecast before the stop\ny\nstart the public poller\nz\nstop the old front\npost-stop store snapshot\nreadiness reads before the front\nstart the new front\npage gate\npublic identity\nstop the poller and compute downtime\n' > "$good"
  assert_order "$good" >/dev/null; expect 0 $? "a correct order passes the assertion"
  badorder="$R/order-mig.log"
  printf 'x\nbackup window\nmigration gate\nmigration apply\nforecast before the stop\nstart the public poller\nstop the old front\npost-stop store snapshot\nreadiness reads before the front\nstart the new front\npage gate\npublic identity\nstop the poller and compute downtime\n' > "$badorder"
  assert_order "$badorder" >/dev/null; expect 1 $? "RED: the gate before the apply is out of order"
  bad="$R/order-bad.log"
  printf 'x\nbackup window\nforecast before the stop\nstart the new front\nstart the public poller\nstop the old front\npost-stop store snapshot\nreadiness reads before the front\npublic identity\nstop the poller and compute downtime\n' > "$bad"
  assert_order "$bad" >/dev/null; expect 1 $? "a step out of order fails the assertion"
  : > "$R/order-empty.log"
  assert_order "$R/order-empty.log" >/dev/null; expect 1 $? "an empty dry-run log fails the assertion"

  # the migration apply and gate: both directions. A stub runner that exits 0 lets the flip
  # continue; one that exits 3 stops it; an unnamed tree or a missing runner is a REFUSAL, not a
  # silent skip, because both mean the question was never asked.
  # the runner is invoked with python3, so the stub must be python rather than a shell script
  mig_stub="$R/mig-stub.py"
  printf 'import os, sys\nsys.exit(int(os.environ.get("STUB_MIG_RC", "0")))\n' > "$mig_stub"
  chmod +x "$mig_stub"  # the step now proves its runner executable before running it
  mig_run(){ # <apply|gate> <root> <stub-rc> -> prints the step's own words, returns its code
    (
      MV_SAMEPORT_LOG="$R/mig.log"; SHA=abc123
      MV_MIGRATE_APPLY_PY="$mig_stub"; MV_MIGRATION_GATE_PY="$mig_stub"
      MV_MIG_MANIFEST="$R/none.json"; MV_MIG_RECORDS="$R/recs"; mkdir -p "$MV_MIG_RECORDS"
      STUB_MIG_RC="$3"; export MV_SAMEPORT_LOG SHA MV_MIGRATE_APPLY_PY MV_MIGRATION_GATE_PY MV_MIG_MANIFEST MV_MIG_RECORDS STUB_MIG_RC
      migration_step "$1" "$2"
    ) 2>&1
  }
  mig_run apply "$R/fixture-back" 0 >/dev/null; expect 0 $? "GREEN: an apply that exits 0 lets the flip continue"
  mig_run gate  "$R/fixture-back" 0 >/dev/null; expect 0 $? "GREEN: a gate that exits 0 lets the flip continue"
  mig_run apply "$R/fixture-back" 3 >/dev/null; expect 3 $? "RED: an apply that exits 3 stops the flip with its own code"
  mig_run gate  "$R/fixture-back" 3 >/dev/null; expect 3 $? "RED: a gate that exits 3 stops the flip with its own code"
  mig_run gate  ""                0 >/dev/null; expect 2 $? "RED: an unnamed release tree refuses rather than skipping the gate"
  (
    MV_SAMEPORT_LOG="$R/mig.log"; SHA=abc123
    MV_MIGRATE_APPLY_PY="$R/no-such-runner.py"; MV_MIGRATION_GATE_PY="$R/no-such-runner.py"
    export MV_SAMEPORT_LOG SHA MV_MIGRATE_APPLY_PY MV_MIGRATION_GATE_PY
    migration_step gate "$R/fixture-back"
  ) >/dev/null 2>&1; expect 2 $? "RED: a missing runner refuses rather than passing the gate"

  # the dump: only online entries survive, a stopped colour is dropped, and an unreadable or
  # all-stopped dump is left alone rather than emptied - an empty dump resurrects nothing.
  printf '%s' '[{"name":"front-live","status":"online"},{"name":"back-live","status":"online"},{"name":"front-old","status":"stopped"},{"name":"back-old","status":"stopped"}]' > "$R/dump-fixture.json"
  expect 2 "$(dump_online_only "$R/dump-fixture.json" | jq 'length')" "the dump keeps two entries from a four-entry dump"
  expect "front-live back-live" "$(dump_online_only "$R/dump-fixture.json" | jq -r '[.[].name]|join(" ")')" "the dump keeps the online pair and drops both stopped colours"
  printf '%s' '[{"name":"front-old","status":"stopped"}]' > "$R/dump-all-stopped.json"
  expect 0 "$(dump_online_only "$R/dump-all-stopped.json" | jq 'length')" "an all-stopped dump yields no online entry"
  printf '%s' 'not json' > "$R/dump-broken.json"
  expect '' "$(dump_online_only "$R/dump-broken.json")" "an unreadable dump yields nothing rather than a wrong list"

  [ "$fail" = 0 ] && { echo "SELFTEST PASSED"; exit 0; } || { echo "SELFTEST FAILED ($fail)"; exit 1; }
fi

# ── ARGUMENTS ────────────────────────────────────────────────────────────────────────────────
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  sed -n '/^# ── WHICH FLIP/,/^# ── usage/p' "$0" | sed 's/^# \{0,1\}//'
  echo
  echo "usage: $(basename "$0") <sha> <new_front_eco> <new_back_eco> <rb_front_eco> <rb_back_eco> <front_port> <back_port> <expected_build> <previous_build>"
  echo
  sed -n '/^# ── usage/,/^# ── exit codes/p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
fi
if [ "$#" -ne 9 ]; then
  echo "usage: $(basename "$0") <sha> <new_front_eco> <new_back_eco> <rb_front_eco> <rb_back_eco> <front_port> <back_port> <expected_build> <previous_build>" >&2
  echo "see the header of this file for what each one is and which flip is for which situation" >&2
  exit 2
fi

SHA="$1"; NF_ECO="$2"; NB_ECO="$3"; RB_F_ECO="$4"; RB_B_ECO="$5"
F_PORT="$6"; B_PORT="$7"; EXPECT="$8"; PREV="$9"
SHA8="${SHA:0:8}"
LOG="${MV_SAMEPORT_LOG:-/home/ubuntu/sameport-flip-${SHA8}.log}"
DTLOG="${MV_DOWNTIME_DIR}/downtime-${SHA8}.log"
MARKER="${MV_FLIP_MARKER:-/home/ubuntu/FLIP-IN-PROGRESS}"
OUT="${MV_REPORTS_DIR}/sameport-flip-latest.json"
STORE="${MV_STORE_PATH:-/home/ubuntu/manavivaha-data/state/data_db.json}"

require_safety_inputs || exit 2

# A same-port cutover with both colours on one port is nonsense; catch it before anything stops.
if [ "$F_PORT" = "$B_PORT" ]; then
  echo "REFUSING: the front and backend ports are both '$F_PORT'; this variant runs both colours on the same pair of distinct ports" >&2
  exit 2
fi

mkdir -p "$(dirname "$LOG")" 2>/dev/null || true

PM2="/home/ubuntu/bin/mv-pm2.sh"
[ -x "$PM2" ] || PM2="pm2"
pm2do(){ sudo -u manavivaha env PM2_HOME="$PM2_HOME" "$PM2" "$@"; }
app_name(){ eco_field "$1" apps.0.name; }

mem_available_mb(){ awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo; }
swapfree_kb(){ awk '/SwapFree/{print $2}' /proc/meminfo; }
pswpout(){ awk '/^pswpout/{print $2}' /proc/vmstat; }
oom_count(){ sudo -n dmesg 2>/dev/null | grep -c "Out of memory" || echo 0; }
port_pid(){ sudo -n ss -lptnH "sport = :$1" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2; }
rss_mb(){ local p="${1:-}"; [ -n "$p" ] && awk '/VmRSS/{printf "%d", $2/1024}' "/proc/$p/status" 2>/dev/null || echo 0; }
pub_bid(){ curl -s -m 8 "${MV_PUBLIC_URL}/healthz?cb=$(date +%s%N)" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
bid(){ curl -s -m 5 "http://127.0.0.1:${1}/healthz?cb=$(date +%s%N)" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }

# ── OUTCOME RECORDS ──────────────────────────────────────────────────────────────────────────
# Every ending writes one, including the ones that never started, and the store proof goes in it.
# A record that only exists for success is how a silent half-flip becomes folklore.
STORE_PROOF_PRE=""; STORE_PROOF_POST=""; CURLY=""; DT_RESULT=""; CD_SHA_BEFORE=""; CD_SHA_AFTER=""; POLLER_PID=""
store_proof(){ # <label>
  local label="$1" doc sha
  doc=$(priv "python3 /home/ubuntu/bin/mv-store-count.py --store '$STORE'" 2>/dev/null | sed -n 's/.*doc_hash=//p' | head -1)
  sha=$(priv "sha256sum '$STORE'" 2>/dev/null | cut -d' ' -f1)
  printf '%s doc_hash=%s sha256=%s store=%s\n' "$label" "${doc:-UNREADABLE}" "${sha:-UNREADABLE}" "$STORE"
}
result(){ # <outcome> <detail> <buildId-seen> <exit-code>
  local oc="$1" det="$2" seen="${3:-}" rc="${4:-0}" pre_doc pre_sha post_doc post_sha doc_eq sha_eq note=""
  if [ -n "${STORE_PROOF_PRE:-}" ]; then
    pre_doc=$(printf '%s' "$STORE_PROOF_PRE" | sed -n 's/.*doc_hash=\([^ ]*\).*/\1/p')
    pre_sha=$(printf '%s' "$STORE_PROOF_PRE" | sed -n 's/.*sha256=\([^ ]*\).*/\1/p')
    if [ -n "${STORE_PROOF_POST:-}" ]; then
      post_doc=$(printf '%s' "$STORE_PROOF_POST" | sed -n 's/.*doc_hash=\([^ ]*\).*/\1/p')
      post_sha=$(printf '%s' "$STORE_PROOF_POST" | sed -n 's/.*sha256=\([^ ]*\).*/\1/p')
    else
      post_doc="UNRESOLVED"; post_sha="UNRESOLVED"
    fi
    case "${pre_doc:-}:${post_doc:-}" in
      *UNRESOLVED*|*UNREADABLE*|:*|*:) doc_eq="NOT PROVED (a side could not be read)" ;;
      *) if [ "${pre_doc:-x}" = "${post_doc:-y}" ]; then doc_eq="EQUAL"; else doc_eq="CHANGED"; fi ;;
    esac
    if [ "${pre_sha:-x}" = "${post_sha:-y}" ]; then sha_eq="same bytes"; else sha_eq="file rewritten, content per doc_hash"; fi
    note="; store doc_hash pre=${pre_doc:-?} post=${post_doc:-?} ${doc_eq}; sha256 pre=${pre_sha:-?} post=${post_sha:-?} (${sha_eq})"
    say "store proof [${oc}]: doc_hash pre=${pre_doc:-?} post=${post_doc:-?} ${doc_eq} | sha256 pre=${pre_sha:-?} post=${post_sha:-?} (${sha_eq})"
    if [ "$oc" = "did_not_flip" ] && [ "$doc_eq" = "CHANGED" ]; then
      oc="did_not_flip_STORE_CONTENT_CHANGED"
      note="$note; THE STORE CONTENT CHANGED ACROSS THIS ABORT, so this is NOT reported as a clean did_not_flip"
      say "store proof: refusing to report did_not_flip - the store CONTENT moved across this abort"
    fi
    if [ "$oc" = "did_not_flip" ] && [ "$doc_eq" = "NOT PROVED (a side could not be read)" ]; then
      oc="did_not_flip_STORE_PROOF_UNAVAILABLE"
      note="$note; the store content was NOT proved unchanged because a side could not be read"
      say "store proof: refusing to report did_not_flip - the store content could not be read on one side"
    fi
  else
    note="; store proof: no pre-start hash was taken, so this record does not claim the store is unchanged"
  fi
  priv "mkdir -p '$MV_REPORTS_DIR'" 2>/dev/null || true
  local body
  body=$(printf '{"outcome":"%s","variant":"sameport","detail":"%s","buildId_seen":"%s","sha":"%s","finished_utc":"%s","store_path":"%s","caddy_sha_before":"%s","caddy_sha_after":"%s","downtime":"%s","log":"%s"}' \
    "$oc" "$det$note" "$seen" "$SHA" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$STORE" "${CD_SHA_BEFORE:-not-read}" "${CD_SHA_AFTER:-not-read}" "${DT_RESULT:-not-computed}" "$LOG")
  printf '%s\n' "$body" | priv "tee '$OUT' >/dev/null"
  printf '%s\n' "$body" | priv "tee '$MV_REPORTS_DIR/sameport-flip-${SHA8}-$(date -u +%Y%m%dT%H%M%SZ).json' >/dev/null" 2>/dev/null || true
  say "OUTCOME ${oc}: $det"
  exit "$rc"
}

stop_poller(){
  if [ -n "${POLLER_PID:-}" ]; then
    kill "$POLLER_PID" 2>/dev/null || true
    wait "$POLLER_PID" 2>/dev/null || true
    POLLER_PID=""
  fi
  pkill -f "mv-sameport-poll-${SHA8}" 2>/dev/null || true
}

clear_marker(){ [ "${MARKER_MINE:-0}" = "1" ] && sudo -n rm -f "$MARKER"; return 0; }
trap 'stop_poller; clear_marker' EXIT INT TERM

write_marker(){ # <phase>
  printf '{"pid":%d,"started_utc":"%s","sha":"%s","variant":"sameport","phase":"%s","caddy_moved":false,"expects_minutes":10}\n' \
    "$$" "$FLIP_STARTED" "$SHA" "$1" | sudo -n tee "$MARKER" >/dev/null
  MARKER_MINE=1
  say "flip marker: variant=sameport phase=$1 sha=$SHA"
}

# ── ROLLBACK: THE SAME OPERATION IN REVERSE ──────────────────────────────────────────────────
# Stop the new pair, start the old pair on the same ports. No Caddy move, no mv-flip-abort.sh:
# that script's abort assumes the old colour is still serving on its own ports behind a moved
# Caddyfile, and in this variant nothing moved.
rollback(){
  local why="${1:-unspecified}"
  say "ROLLBACK: $why"
  stop_poller
  pm2do stop "$(app_name "$NF_ECO")" >/dev/null 2>&1 || true
  pm2do stop "$(app_name "$NB_ECO")" >/dev/null 2>&1 || true
  local i=0
  while [ "$i" -lt 20 ]; do
    [ -z "$(port_pid "$F_PORT")" ] && [ -z "$(port_pid "$B_PORT")" ] && break
    sleep 1; i=$((i+1))
  done
  pm2do start "$RB_B_ECO" >/dev/null 2>&1 || true
  pm2do start "$RB_F_ECO" >/dev/null 2>&1 || true
  i=0
  while [ "$i" -lt 60 ]; do
    if [ "$(bid "$F_PORT")" = "$PREV" ]; then say "ROLLBACK: old front on $F_PORT serves $PREV after ${i}s"; break; fi
    sleep 1; i=$((i+1))
  done
  say "ROLLBACK: old front on $F_PORT reports '$(bid "$F_PORT")' (expected $PREV); old backend on $B_PORT pid=$(port_pid "$B_PORT")"
  STORE_PROOF_POST=$(store_proof post)
  result "rolled_back" "$why; new pair stopped, old pair started on the same ports; the rollback's own downtime is in $DTLOG" "$(pub_bid)" 6
}

# ── DRY RUN ──────────────────────────────────────────────────────────────────────────────────
# Every privileged operation, in the contract's order, starting and stopping nothing. The order
# assertions in assert_order() are the point: a readiness probe or a page gate that drifts after
# the stop keeps every operation passing while the outage grows.
if [ "${MV_SAMEPORT_DRY_RUN:-0}" = "1" ]; then
  DRY="$R/dry.log"; : > "$DRY"
  d(){ printf '%s\n' "$*" >> "$DRY"; echo "  DRY OK  $*"; }
  d "backup window: wait until $MV_BACKUP_UNIT has been idle for ${MV_BACKUP_QUIET_MIN} min (up to ${MV_BACKUP_WAIT_S}s), or refuse naming the backup and its next timer - before the poller"
  d "migration apply: python3 $MV_MIGRATE_APPLY_PY --release-root <new backend tree> --manifest $MV_MIG_MANIFEST, a refusal or a failed apply stops the flip here, before anything is stopped"
  d "migration gate: python3 $MV_MIGRATION_GATE_PY --migrations-dir <new backend tree>/backend/migrations, a migration not recorded by its store and not exempt stops the flip here"
  d "forecast before the stop: MemAvailable + the old pair's RSS, printed before anything stops"
  d "start the public poller at ${MV_PUBLIC_URL}/healthz once a second into $DTLOG"
  d "stop the old front ($(app_name "$RB_F_ECO"))"
  d "stop the old backend ($(app_name "$RB_B_ECO"))"
  d "wait for $F_PORT and $B_PORT to be free, then refuse if either still has a listener"
  d "post-stop store snapshot to $MV_STORE_SNAPSHOT_DIR/sameport-${SHA8}-poststop.json"
  d "memory gate after the stop: MemAvailable >= ${MV_MIN_AVAILABLE_MB}MB"
  d "start the new backend ($(app_name "$NB_ECO")) on $B_PORT"
  d "readiness reads before the front: $(readiness_reads | cut -d'|' -f1,2 | tr '\n' ' ')"
  d "swap gate: pswpout rise <= ${MV_MAX_SWAPOUT_PAGES} pages and MemAvailable >= ${MV_MIN_AVAILABLE_MB_AFTER}MB"
  d "start the new front ($(app_name "$NF_ECO")) on $F_PORT and wait for buildId $EXPECT (a wait, not a failure)"
  d "page gate: python3 $MV_PAGE_GATE --base http://127.0.0.1:$F_PORT --next-dir <new tree>/.next --baseline $MV_PAGE_BASELINE, exit 0 with routes only, and a red gate rolls back inline"
  d "public identity: ${MV_PUBLIC_URL}/healthz and /api/health report $EXPECT within ${MV_PUBLIC_TIMEOUT_S}s"
  d "stop the poller and compute downtime from $DTLOG"
  d "store proof post, pm2 save, the dump pruned to the online entries, Caddyfile hash compared against the pre-run hash"
  if assert_order "$DRY"; then echo "DRY RUN PASSED"; exit 0; else echo "DRY RUN FAILED"; exit 1; fi
fi

# ── STATIC CHECKS: EVERYTHING HERE REFUSES BEFORE ANYTHING STOPS ────────────────────────────
FLIP_STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
decision=$(marker_decision "$MARKER" $$ "$(date +%s)" 1800)
case "$decision" in
  refuse*) set -- $decision; say "REFUSED: a flip is already in progress (pid $2, ${3}s old)"; exit 3 ;;
  takeover*) set -- $decision; say "stale flip marker from pid $2 (${3}s old) - taking it over" ;;
esac

for f in "$NF_ECO" "$NB_ECO" "$RB_F_ECO" "$RB_B_ECO"; do
  if [ ! -r "$f" ]; then
    say "REFUSED: cannot read eco $f; nothing stopped, site untouched"
    result "did_not_start" "eco $f is missing or unreadable; nothing stopped" "" 5
  fi
done
for pair in "$NF_ECO:front:$F_PORT" "$NB_ECO:back:$B_PORT"; do
  f=${pair%%:*}; rest=${pair#*:}; role=${rest%%:*}; want=${rest##*:}
  got=$(eco_port "$f")
  if [ -n "$got" ] && [ "$got" != "$want" ]; then
    say "REFUSED: $role eco $f carries PORT=$got but this flip was told $want; the port that decides is the eco's, so the arguments disagree with the ecos; nothing stopped"
    result "did_not_start" "$role eco carries PORT=$got and the flip was told $want; nothing stopped" "" 5
  fi
  if [ -z "$(app_cwd "$f")" ]; then
    say "REFUSED: $role eco $f has no apps[0].cwd; nothing stopped"
    result "did_not_start" "$role eco has no cwd, so the tree it would run cannot be named; nothing stopped" "" 5
  fi
done
OLD_F_APP=$(app_name "$RB_F_ECO"); OLD_B_APP=$(app_name "$RB_B_ECO")
NEW_F_APP=$(app_name "$NF_ECO"); NEW_B_APP=$(app_name "$NB_ECO")
if [ "$NEW_F_APP" = "$OLD_F_APP" ] || [ "$NEW_B_APP" = "$OLD_B_APP" ]; then
  say "REFUSED: the new and rollback ecos name the same pm2 app ($NEW_F_APP/$NEW_B_APP); a flip cannot stop and start one name; nothing stopped"
  result "did_not_start" "new and rollback ecos share an app name; nothing stopped" "" 5
fi

write_marker "static"
CD_SHA_BEFORE=$(priv "sha256sum /etc/caddy/Caddyfile" 2>/dev/null | cut -d' ' -f1)
say "caddy: sha256 before = ${CD_SHA_BEFORE:-UNREADABLE} (this variant never edits it; the hash is compared at the end)"
say "flip start sha=$SHA variant=sameport ports=$F_PORT/$B_PORT expect=$EXPECT prev=$PREV log=$LOG"
STORE_PROOF_PRE=$(store_proof pre)
say "$STORE_PROOF_PRE"

M0=$(mem_available_mb); SW0=$(swapfree_kb); PS0=$(pswpout); OOM0=$(oom_count)
OLD_F_PID=$(port_pid "$F_PORT"); OLD_B_PID=$(port_pid "$B_PORT")
FRSS=$(rss_mb "$OLD_F_PID"); BRSS=$(rss_mb "$OLD_B_PID")
# (3) THE FORECAST, BEFORE ANYTHING STOPS. The number that decides the start is on the record
# before it is spent, so a later reading can be judged against a prediction rather than a shrug.
say "forecast before the stop: MemAvailable=${M0}MB SwapFree=${SW0}kB pswpout=$PS0 front_rss=${FRSS}MB back_rss=${BRSS}MB forecast_after_stop=$(forecast_after_stop "$M0" "$FRSS" "$BRSS")MB"
if [ -z "$OLD_F_PID" ] || [ -z "$OLD_B_PID" ]; then
  say "REFUSED: expected the old pair listening on $F_PORT/$B_PORT before the stop (front pid '${OLD_F_PID:-none}', backend pid '${OLD_B_PID:-none}'); nothing stopped"
  result "did_not_start" "the old colour is not listening on $F_PORT/$B_PORT, so there is nothing to cut over from; nothing stopped" "$(pub_bid)" 5
fi
if [ "$(bid "$F_PORT")" != "$PREV" ]; then
  say "REFUSED: the front on $F_PORT reports '$(bid "$F_PORT")', not the expected previous build $PREV; nothing stopped"
  result "did_not_start" "the front on $F_PORT does not report the previous build $PREV; nothing stopped" "$(bid "$F_PORT")" 5
fi
if ! require_safety_inputs; then
  result "did_not_start" "a safety input was missing or malformed; nothing stopped" "" 2
fi

# THE BACKUP WINDOW, BEFORE THE POLLER AND BEFORE ANYTHING STOPS. A flip started inside
# mv-backup.service's footprint reads the backup's memory as the release's, which is how a
# healthy build got blamed on 2027-01-01. Wait for it, or refuse naming it.
if ! await_backup_window; then
  result "did_not_start" "mv-backup.service was running or inside its ${MV_BACKUP_QUIET_MIN}-minute quiet window; that footprint is the backup's, not the release's; nothing stopped" "" 5
fi

# ── THE MIGRATION APPLY AND GATE: AFTER THE BACKUP WINDOW, BEFORE THE POLLER, BEFORE ANY STOP ──
# A refusal here costs nothing at all: nothing stopped, nothing started, Caddy untouched, no
# public gap, and no poller to tidy up.
MIG_ROOT=$(app_cwd "$NB_ECO")
if ! migration_step apply "$MIG_ROOT"; then
  say "migration apply: refused or failed -> nothing stopped, old colour serving, Caddy untouched (record: $MV_MIG_RECORDS/migration-apply-latest.json)"
  result "did_not_start" "migration apply refused or failed: an unrecorded migration the manifest does not classify additive_safe, or an apply that did not record what it ran; nothing stopped, old colour serving, Caddy untouched; record at $MV_MIG_RECORDS/migration-apply-latest.json" "" 2
fi
say "migration apply: every migration the release carries is recorded or exempt, and the apply is a no-op when nothing is outstanding"
if ! migration_step gate "$MIG_ROOT"; then
  say "migration gate: a migration in this release is not recorded by its store and is not exempt -> nothing stopped, old colour serving, Caddy untouched (record: $MV_MIG_RECORDS/migration-gate-latest.json)"
  result "did_not_start" "migration gate refused: a migration in the release is not recorded by the store it applies to, and carries no exemption reason; nothing stopped, old colour serving, Caddy untouched; record at $MV_MIG_RECORDS/migration-gate-latest.json" "" 2
fi
say "migration gate: every migration in the release is recorded by its store or exempt with a reason"

# ── (2) THE POLLER STARTS BEFORE ANYTHING IS STOPPED ────────────────────────────────────────
# One request a second for the whole window. It has to be running before the stop, or the last 200
# before the gap is not in the log and the downtime comes back UNMEASURED.
mkdir -p "$MV_DOWNTIME_DIR" 2>/dev/null || true
rm -f "$DTLOG"
POLL="$R/poll.sh"
cat > "$POLL" <<POLLEOF
#!/bin/bash
# mv-sameport-poll-${SHA8}: one request a second, so the public gap can be re-derived from the log.
while :; do
  code=\$(curl -s -o /dev/null -m 5 -w "%{http_code}" "${MV_PUBLIC_URL}/healthz?cb=\$(date +%s%N)")
  printf "%s %s\n" "\$(date +%s)" "\$code" >> "$DTLOG"
  sleep 1
done
POLLEOF
chmod 755 "$POLL"
setsid nohup "$POLL" >/dev/null 2>&1 < /dev/null &
POLLER_PID=$!
say "start the public poller: pid=$POLLER_PID into $DTLOG"
sleep 3
say "poller lines after 3s: $(wc -l < "$DTLOG" 2>/dev/null || echo 0) last=$(tail -1 "$DTLOG" 2>/dev/null)"

# ── THE STOP ─────────────────────────────────────────────────────────────────────────────────
write_marker "stopping"
say "stop the old front ($OLD_F_APP, pid $OLD_F_PID)"
pm2do stop "$OLD_F_APP" >/dev/null 2>&1; say "stop front rc=$?"
say "stop the old backend ($OLD_B_APP, pid $OLD_B_PID)"
pm2do stop "$OLD_B_APP" >/dev/null 2>&1; say "stop backend rc=$?"

# (4) THE POST-STOP STORE SNAPSHOT, in the only window it exists in this variant: the old colour is
# dead and the new one has not started. Root-only, never /tmp - a full copy of the member store in
# /tmp is exactly what mv-plaintext-sweep.service exists to catch.
SNAP="$MV_STORE_SNAPSHOT_DIR/sameport-${SHA8}-poststop.json"
priv "cp '$STORE' '$SNAP' && chmod 600 '$SNAP'" || { say "FAILURE: could not take the post-stop store snapshot"; rollback "post-stop store snapshot failed"; }
say "post-stop store snapshot: $(priv "stat -c %s '$SNAP'" 2>/dev/null) bytes sha=$(priv "sha256sum '$SNAP'" 2>/dev/null | cut -c1-16)"

i=0
while [ "$i" -lt 30 ]; do
  if [ -z "$(port_pid "$F_PORT")" ] && [ -z "$(port_pid "$B_PORT")" ]; then break; fi
  sleep 1; i=$((i+1))
done
if [ -n "$(port_pid "$F_PORT")" ] || [ -n "$(port_pid "$B_PORT")" ]; then
  say "FAILURE: a listener is still on $F_PORT/$B_PORT after ${i}s; a port still bound means the old colour did not die"
  rollback "the old colour did not release $F_PORT/$B_PORT within ${i}s"
fi
say "ports free after ${i}s: $F_PORT and $B_PORT have no listener"

M1=$(mem_available_mb); SW1=$(swapfree_kb)
say "memory after the stop: MemAvailable=${M1}MB (forecast was $(forecast_after_stop "$M0" "$FRSS" "$BRSS")MB) SwapFree=${SW1}kB"
if [ "$M1" -lt "$MV_MIN_AVAILABLE_MB" ]; then
  say "MEMORY GATE [after-stop]: MemAvailable ${M1}MB is below the ${MV_MIN_AVAILABLE_MB}MB before-start bar -> starting the old pair again instead of a colour that cannot boot"
  say "MEMORY GATE [after-stop]: the backup last exited $(( ( $(date +%s) - $(backup_last_finish_epoch) ) / 60 )) min ago; a recent mv-backup run swaps the live pair out and lowers this number, so read the timer before reading this as a build problem"
  rollback "MemAvailable ${M1}MB after the stop is below the ${MV_MIN_AVAILABLE_MB}MB before-start bar"
fi
say "MEMORY GATE [after-stop]: MemAvailable ${M1}MB >= ${MV_MIN_AVAILABLE_MB}MB"

# ── START THE NEW BACKEND, THEN ASK IT THE READS THE PRERENDER MAKES ────────────────────────
write_marker "starting"
say "start the new backend ($NEW_B_APP) on $B_PORT"
pm2do start "$NB_ECO" >/dev/null 2>&1; say "start backend rc=$?"
i=0
while [ "$i" -lt 60 ]; do
  if [ -n "$(port_pid "$B_PORT")" ]; then say "listener on $B_PORT appeared after ${i}s pid=$(port_pid "$B_PORT")"; break; fi
  sleep 1; i=$((i+1))
done
[ -n "$(port_pid "$B_PORT")" ] || rollback "nothing listened on $B_PORT within 60s of starting the new backend"

# (5) TWO READINESS READS, EACH AGAINST ITS PAGE'S BUDGET, ASSERTED ON A NON-EMPTY BODY.
# A 200 carrying an empty body is the failure this exists to catch: the page would bake an empty
# select and ISR would leave it wrong until the next revalidation.
rr_ok=1
while IFS='|' read -r path budget need who; do
  [ -n "${path:-}" ] || continue
  ok=0; last_code=000; last_ms=0
  for i in $(seq 1 30); do
    out=$(curl -s -m 5 -o "$R/realread.json" -w '%{http_code} %{time_total}' "http://127.0.0.1:${B_PORT}${path}" 2>/dev/null || echo "000 0")
    last_code=${out%% *}
    last_ms=$(python3 -c "print(int(float('${out##* }' or 0)*1000))" 2>/dev/null || echo 0)
    if [ "$last_code" = "200" ] && [ "$last_ms" -le "$budget" ] \
       && python3 -c "import json,sys;d=json.load(open(sys.argv[1]));sys.exit(0 if d else 1)" "$R/realread.json" 2>/dev/null; then
      ok=1; break
    fi
    sleep 2
  done
  if [ "$ok" = "1" ]; then
    say "readiness read ${path} answered in ${last_ms}ms (budget ${budget}ms; page: ${who})"
  else
    say "READINESS READ FAILED: ${path} did not answer with a non-empty body inside the ${budget}ms its page allows (last: HTTP ${last_code} in ${last_ms}ms); ${who} would bake an empty page"
    rr_ok=0
  fi
done < <(readiness_reads)
[ "$rr_ok" = "1" ] || rollback "a readiness read the prerender depends on did not answer inside its page's budget"

M2=$(mem_available_mb); PS1=$(pswpout); OOM1=$(oom_count)
d=$(( PS1 - PS0 ))
say "swap gate: pswpout baseline=$PS0 now=$PS1 delta=$d pages (bound ${MV_MAX_SWAPOUT_PAGES}), MemAvailable=${M2}MB (floor ${MV_MIN_AVAILABLE_MB_AFTER}MB), oom events ${OOM0}->${OOM1}"
if [ "$OOM1" -gt "$OOM0" ]; then rollback "the OOM killer fired during the start"; fi
if [ "$d" -gt "$MV_MAX_SWAPOUT_PAGES" ]; then rollback "$d pages swapped out since the baseline, over the ${MV_MAX_SWAPOUT_PAGES}-page bound"; fi
if [ "$M2" -lt "$MV_MIN_AVAILABLE_MB_AFTER" ]; then rollback "MemAvailable ${M2}MB is below the ${MV_MIN_AVAILABLE_MB_AFTER}MB floor with the new backend up (mv-backup.service last exited $(( ( $(date +%s) - $(backup_last_finish_epoch) ) / 60 )) min ago: a recent backup lowers this number without the release being at fault)"; fi
say "swap gate: PASS"

# ── START THE NEW FRONT. A "not yet" is a WAIT; only a timeout is a failure ─────────────────
say "start the new front ($NEW_F_APP) on $F_PORT"
pm2do start "$NF_ECO" >/dev/null 2>&1; say "start front rc=$?"
fp=""
i=0
while [ "$i" -lt 20 ]; do
  fp=$(port_pid "$F_PORT")
  [ -n "$fp" ] && { say "listener on $F_PORT appeared after ${i}s pid=$fp"; break; }
  sleep 1; i=$((i+1))
done
[ -n "$fp" ] || rollback "nothing listened on $F_PORT within 20s of starting the new front (a timeout, not a slow bind)"
say "front env: $(tr '\0' '\n' < "/proc/$fp/environ" 2>/dev/null | grep -E '^(BACKEND_URL|PORT)=' | tr '\n' ' ')"
f_ok=0; seen=""
for i in $(seq 1 "$MV_READY_TIMEOUT_S"); do
  seen=$(bid "$F_PORT")
  if [ "$seen" = "$EXPECT" ]; then f_ok=1; say "front on $F_PORT serves $EXPECT after ${i}s"; break; fi
  sleep 1
done
[ "$f_ok" = "1" ] || rollback "the front on $F_PORT did not serve $EXPECT within ${MV_READY_TIMEOUT_S}s (last: '${seen:-none}')"

# ── THE PAGE GATE, ON THE RELEASE PATH. A red gate rolls back here, before the public identity
#    check and before anything is called verified. ────────────────────────────────────────────
page_gate_or_rollback

# ── PUBLIC IDENTITY, AND THE DOWNTIME THE VISITOR SAW ───────────────────────────────────────
write_marker "verifying"
pub=""; api=""
for i in $(seq 1 "$MV_PUBLIC_TIMEOUT_S"); do
  pub=$(pub_bid)
  api=$(curl -s -m 8 "${MV_PUBLIC_URL}/api/health?cb=$(date +%s%N)" 2>/dev/null | grep -o '"release":"[^"]*"' | cut -d'"' -f4)
  if [ "$pub" = "$EXPECT" ] && [ "$api" = "$SHA" ]; then say "public identity after ${i}s: healthz=$pub api=$api"; break; fi
  sleep 1
done
if [ "$pub" != "$EXPECT" ] || [ "$api" != "$SHA" ]; then
  say "public identity FAILED: healthz='${pub:-none}' api='${api:-none}' expected $EXPECT / $SHA"
  rollback "the public endpoints did not report $EXPECT / $SHA within ${MV_PUBLIC_TIMEOUT_S}s"
fi

stop_poller
DT_RESULT=$(compute_downtime "$DTLOG")
say "downtime: $DT_RESULT (log $DTLOG)"
say "caddy: sha256 after = $(priv "sha256sum /etc/caddy/Caddyfile" 2>/dev/null | cut -d' ' -f1)"
CD_SHA_AFTER=$(priv "sha256sum /etc/caddy/Caddyfile" 2>/dev/null | cut -d' ' -f1)
if [ "${CD_SHA_BEFORE:-x}" != "${CD_SHA_AFTER:-y}" ]; then
  say "CADDY CHANGED during a same-port flip, which this variant must never do: before=${CD_SHA_BEFORE:-?} after=${CD_SHA_AFTER:-?}"
  rollback "the Caddyfile changed during a same-port flip"
fi

pm2do save >/dev/null 2>&1; say "pm2 save rc=$?"
# pm2 save writes the whole list, stopped colours included, and resurrect starts every name it
# finds. Prune it to what is running so a reboot brings back this release and nothing else. A
# failure here does not roll back a verified release; it is said out loud and the dump stays as
# pm2 wrote it.
prune_dump_path "${PM2_HOME}/dump.pm2" || say "dump prune did not complete: the dump keeps every entry pm2 saved, which a resurrect will start"
say "pm2 entries: $(pm2do jlist 2>/dev/null | python3 -c 'import sys,json;[print(a["name"]+"="+a["pm2_env"]["status"],end=" ") for a in json.load(sys.stdin)]' 2>/dev/null)"
STORE_PROOF_POST=$(store_proof post)
say "flipped and verified: buildId=$pub api=$api downtime=$DT_RESULT"
result "flipped" "same-port cutover verified: public healthz and api on $EXPECT/$SHA, old pair stopped, new pair on $F_PORT/$B_PORT, Caddyfile unchanged, downtime $DT_RESULT" "$pub" 0

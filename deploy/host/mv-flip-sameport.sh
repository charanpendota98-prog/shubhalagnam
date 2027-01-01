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
#      number that decides the start is on the record before it is spent. MemAvailable here is the
#      MINIMUM of a window, not one read - see 7.
#   4. A POST-STOP STORE SNAPSHOT. Taken at the moment the old colour is dead and before the new
#      one starts - the only moment that snapshot can be taken in this variant, and the side that
#      blue/green does not have. Kept root-only in /var/lib/manavivaha, never in /tmp.
#   5. TWO READINESS READS, EACH AGAINST ITS OWN PAGE'S BUDGET. /api/safety/tips at 800ms and
#      /internal/community-snapshot at 4000ms, both asserted on a NON-EMPTY body rather than a 200,
#      before the front is started. A listening backend is not a backend that answers the reads the
#      prerender makes.
#   6. A DURABLE PER-SECOND DOWNTIME LOG. /home/ubuntu/downtime-<sha8>.log, kept after the run, so
#      the gap can be re-derived later without trusting this script's own arithmetic.
#   7. WINDOWED MEMORY GATES, NOT SINGLE READS. Every memory bar in this file is compared against
#      the MINIMUM across a stated window, and the window is printed beside the number. Measured
#      on this box on 2027-01-01: MemAvailable moved 36MB in sixteen minutes while the box sat
#      idle, so a single read near a bar is a coin toss with a number attached. A check that reads
#      one instant and reports a verdict is claiming to know a distribution from one point.
#
# And, borrowed from mv-flip.sh because a script that can only report success is not a check:
# the flip marker that refuses a concurrent flip, a dry run with order assertions, the safety
# inputs that have no permissive default, memory/swap gates, a store proof carrying both doc_hash
# and sha256, and an outcome record for every ending.
#
# ── WHAT THE FIRST LIVE RUN FOUND (2027-01-01) ───────────────────────────────────────────────
# This script had never run on this box until the 5adbc934 cutover. Its 31 tests stub pm2, so they
# never take the real pm2 path, and the first live run found a double privilege drop in it: it
# called mv-pm2.sh under `sudo -u manavivaha`, while mv-pm2.sh already drops privilege itself, so
# the inner sudo failed as manavivaha and both stops returned 1 with their stderr discarded. The
# ports stayed bound, the port check refused, and the flip rolled back having stopped nothing - the
# right failure, from a defect 31 green tests could not see. Fixed here, and the stops now print
# what pm2 said instead of only an rc.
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
# The windows those bars are measured over. Two, because the two places cost different things: the
# pre-stop window is free and long, the in-outage window is short because every second of it is
# public. Neither has a permissive default in the sense the three bars do - these are sample counts
# with a stated shape, and require_safety_inputs refuses fewer than two samples, because a window
# of one sample is the single read this exists to replace.
MV_MEM_WINDOW_BEFORE_SAMPLES="${MV_MEM_WINDOW_BEFORE_SAMPLES:-15}"
MV_MEM_WINDOW_BEFORE_INTERVAL_S="${MV_MEM_WINDOW_BEFORE_INTERVAL_S:-5}"
MV_MEM_WINDOW_STOP_SAMPLES="${MV_MEM_WINDOW_STOP_SAMPLES:-3}"
MV_MEM_WINDOW_STOP_INTERVAL_S="${MV_MEM_WINDOW_STOP_INTERVAL_S:-1}"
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
  require_window_inputs
  return $?
}

# The windows have defaults, so they are not in the no-permissive-default list above; but a window
# of one sample is a single read wearing a window's clothes, and a window that cannot be numbered
# cannot be printed in the log. Both are refused before anything stops.
require_window_inputs(){
  local v val bad=0
  for v in MV_MEM_WINDOW_BEFORE_SAMPLES MV_MEM_WINDOW_BEFORE_INTERVAL_S \
           MV_MEM_WINDOW_STOP_SAMPLES MV_MEM_WINDOW_STOP_INTERVAL_S; do
    eval "val=\${$v:-}"
    if ! printf '%s' "${val:-}" | grep -Eq '^[0-9]+$'; then
      echo "REFUSING: $v is unset or not a whole number (got '${val:-}')." >&2
      bad=1
    fi
  done
  if [ "$bad" = 0 ] && { [ "$MV_MEM_WINDOW_BEFORE_SAMPLES" -lt 2 ] || [ "$MV_MEM_WINDOW_STOP_SAMPLES" -lt 2 ]; }; then
    echo "REFUSING: a memory window of fewer than two samples is the single-instant read this gate" >&2
    echo "  exists to replace. The windows: BEFORE ${MV_MEM_WINDOW_BEFORE_SAMPLES}x${MV_MEM_WINDOW_BEFORE_INTERVAL_S}s," >&2
    echo "  STOP ${MV_MEM_WINDOW_STOP_SAMPLES}x${MV_MEM_WINDOW_STOP_INTERVAL_S}s." >&2
    bad=1
  fi
  [ "$bad" = 0 ] || return 2
  return 0
}

# ── THE PURE PIECES, DEFINED BEFORE ANY ARGUMENT IS READ SO THE SELFTEST NEEDS NO FLIP ────────

# MemAvailable once the old pair is stopped: current + the pair's own resident set. This is the
# forecast, not the gate - the gate is what the measured number is compared against afterwards.
forecast_after_stop(){ # <memavailable_mb> <front_rss_mb> <back_rss_mb>
  local m="${1:-0}" f="${2:-0}" b="${3:-0}"
  printf '%s\n' "$(( m + f + b ))"
}

# ── A GATE THAT READS ONE INSTANT IS NOT A GATE ──────────────────────────────────────────────
# Measured on this box on 2027-01-01: MemAvailable moved 36MB in sixteen minutes while the box sat
# idle (333,320 -> 322,960 -> 349,740 kB across three readings, load 0.00). A bar that a number
# swinging by more than a tenth of itself can pass or fail by luck is a coin toss with a number
# attached, and the failure is asymmetric: a lucky pass starts a cutover with less headroom than it
# thinks, an unlucky reading refuses a window that was fine.
#
# SO EVERY MEMORY GATE IN THIS FILE COMPARES THE MINIMUM ACROSS A STATED WINDOW, and prints the
# window beside the number - samples, interval and span - so a reader sees what was measured rather
# than what was sampled once. The bars themselves are unchanged; this is how they are measured, not
# what they are.
#
# TWO WINDOWS, because the two places cost different things:
#   BEFORE  taken before anything stops, so it is free - fifteen samples five seconds apart, 70s of
#           span from first to last. This is where the forecast comes from.
#   STOP    taken inside the outage, so every second of it is public - three samples a second apart,
#           2s of span. Ten extra seconds on a 22-second gap is 45 percent more downtime for a
#           measurement, so this one is deliberately the cheap one.
#
# WHAT THE SHORT WINDOW CANNOT DO, said here so it is not mistaken for the long one: three samples a
# second apart will catch a wild sample and it will NOT catch a slow trend. That trade is the right
# one here, because the pre-stop window already gives seventy seconds of view before anything stops,
# and the in-outage read exists to catch the one thing the pre-stop cannot see - what the stop itself
# did to memory. An outlier is exactly that. Do not read the two as the same instrument: one is a
# trend check, the other an outlier check wearing the same name.

# The minimum of a series on stdin. Empty when the series is empty or holds nothing numeric, and an
# empty minimum REFUSES at the gate rather than passing: a window that could not be read is not a
# window that was healthy.
window_min(){ awk 'NF==1 && $1 ~ /^[0-9]+$/ { if (m=="" || $1+0 < m+0) m=$1 } END { if (m!="") print m }'; }

# The window in the words the log uses: samples, interval, and the span they cover.
window_describe(){ # <samples> <interval_s>
  local n="${1:-0}" i="${2:-0}"
  case "$n" in ''|*[!0-9]*) n=0 ;; esac
  case "$i" in ''|*[!0-9]*) i=0 ;; esac
  printf 'samples=%s interval=%ss span=%ss' "$n" "$i" "$(( (n>1 ? n-1 : 0) * i ))"
}

# The decision, pure: 0 pass, 1 refuse. An unreadable minimum refuses, and so does an unreadable bar.
mem_gate_verdict(){ # <bar_mb> <min_mb>
  local bar="${1:-}" min="${2:-}"
  case "${min:-}" in ''|*[!0-9]*) return 1 ;; esac
  case "${bar:-}" in ''|*[!0-9]*) return 1 ;; esac
  [ "$min" -ge "$bar" ]
}

# The one line every windowed memory gate prints: the minimum, the window it came from, the bar, and
# then the verdict. Both numbers and the window, never the verdict alone.
mem_gate_line(){ # <label> <bar_mb> <min_mb> <samples> <interval_s>
  local label="${1:-}" bar="${2:-}" min="${3:-}" n="${4:-0}" i="${5:-0}" verdict=PASS minword
  mem_gate_verdict "$bar" "$min" || verdict=REFUSE
  minword="UNREADABLE"
  case "${min:-}" in ''|*[!0-9]*) ;; *) minword="${min}MB" ;; esac
  printf 'MEMORY GATE [%s]: min MemAvailable=%s over %s (bar %sMB) -> %s' \
    "$label" "$minword" "$(window_describe "$n" "$i")" "$bar" "$verdict"
}

# Sample MemAvailable <samples> times, <interval> seconds apart, and print the minimum. Sets
# MEM_WINDOW_VALUES so the log can show the series the minimum came from.
MEM_WINDOW_VALUES=""
mem_window(){ # <samples> <interval_s>
  local n="${1:-1}" i="${2:-0}" k v
  MEM_WINDOW_VALUES=""
  for k in $(seq 1 "$n"); do
    v=$(mem_available_mb)
    MEM_WINDOW_VALUES="${MEM_WINDOW_VALUES}${MEM_WINDOW_VALUES:+ }${v:-0}"
    if [ "$k" -lt "$n" ] && [ "$i" -gt 0 ]; then sleep "$i"; fi
  done
  printf '%s\n' $MEM_WINDOW_VALUES | window_min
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
  for pat in "forecast before the stop" "start the public poller" "stop the old front" "post-stop store snapshot" \
             "readiness reads before the front" "start the new front" "public identity" "stop the poller and compute downtime"; do
    line=$(grep -n "$pat" "$log" | head -1 | cut -d: -f1)
    n=$((n+1))
    if [ -z "$line" ]; then echo "ORDER FAIL: '$pat' is not in the dry run"; fail=1; continue; fi
    if [ "$line" -le "$last" ]; then echo "ORDER FAIL: '$pat' appears before the step it must follow"; fail=1; fi
    last="$line"
  done
  [ "$fail" = "0" ] && echo "DRY RUN ORDER OK: $(printf '%s' "$n") steps, in the contract's order"
  return "$fail"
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

  # windowed memory gates: the minimum decides, and both directions are red cases
  low="412 408 305 410 415"
  high="240 238 250 410 236"
  ok="402 398 401"
  expect 305 "$(printf '%s\n' $low | window_min)" "the window minimum is the lowest sample, not the first or the last"
  expect 236 "$(printf '%s\n' $high | window_min)" "one high sample does not move the minimum"
  expect "MEMORY GATE [t]: min MemAvailable=305MB over samples=5 interval=1s span=4s (bar 330MB) -> REFUSE" "$(mem_gate_line t 330 "$(printf '%s\n' $low | window_min)" 5 1)" "a single low sample inside an otherwise healthy window refuses"
  expect "REFUSE" "$(mem_gate_line t 330 "$(printf '%s\n' $high | window_min)" 5 1 | sed 's/.*-> //')" "a single high sample inside a low window does not rescue it"
  expect "PASS" "$(mem_gate_line t 330 "$(printf '%s\n' $ok | window_min)" 3 5 | sed 's/.*-> //')" "an entirely healthy window passes"
  expect "MEMORY GATE [t]: min MemAvailable=UNREADABLE over samples=6 interval=1s span=5s (bar 330MB) -> REFUSE" "$(mem_gate_line t 330 "" 6 1)" "a window that could not be read refuses, and says UNREADABLE rather than a zero"
  expect "samples=6 interval=1s span=5s" "$(window_describe 6 1)" "the window prints its samples, interval and span"
  expect "samples=15 interval=5s span=70s" "$(window_describe 15 5)" "the pre-stop window is 70s from first to last"
  expect "samples=3 interval=1s span=2s" "$(window_describe 3 1)" "the in-outage window is 2s of span, deliberately the cheap one"
  ( MV_MEM_WINDOW_STOP_SAMPLES=1; MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=250; MV_MAX_SWAPOUT_PAGES=16384; require_safety_inputs ) >/dev/null 2>&1; expect 2 $? "a window of one sample is refused"
  ( MV_MEM_WINDOW_BEFORE_INTERVAL_S=x; MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=250; MV_MAX_SWAPOUT_PAGES=16384; require_safety_inputs ) >/dev/null 2>&1; expect 2 $? "a non-numeric sample interval is refused"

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

  # order assertions: the contract's order passes, a swap of two steps fails
  good="$R/order-good.log"
  printf 'x\nforecast before the stop\ny\nstart the public poller\nz\nstop the old front\npost-stop store snapshot\nreadiness reads before the front\nstart the new front\npublic identity\nstop the poller and compute downtime\n' > "$good"
  assert_order "$good" >/dev/null; expect 0 $? "a correct order passes the assertion"
  bad="$R/order-bad.log"
  printf 'x\nforecast before the stop\nstart the new front\nstart the public poller\nstop the old front\npost-stop store snapshot\nreadiness reads before the front\npublic identity\nstop the poller and compute downtime\n' > "$bad"
  assert_order "$bad" >/dev/null; expect 1 $? "a step out of order fails the assertion"
  : > "$R/order-empty.log"
  assert_order "$R/order-empty.log" >/dev/null; expect 1 $? "an empty dry-run log fails the assertion"
  # A REQUIRED STEP SIMPLY MISSING, which is not the same failure as one out of order: the step is
  # absent from the log entirely. Found on 2027-01-01 by breaking this branch deliberately and
  # watching the suite stay green - a case the first 21 never exercised.
  missing="$R/order-missing.log"
  printf 'forecast before the stop\nstart the public poller\nstop the old front\npost-stop store snapshot\nreadiness reads before the front\nstart the new front\npublic identity\n' > "$missing"
  assert_order "$missing" >/dev/null; expect 1 $? "a required step missing fails the assertion"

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

# THE WRAPPER IS THE PRIVILEGE DROP, so the caller must be root and the inner sudo must not run a
# second time. mv-pm2.sh ends `exec sudo -u manavivaha env PM2_HOME=... pm2 "$@"`; calling it under
# `sudo -u manavivaha` made it run sudo AS manavivaha, which answered "manavivaha is not in the
# sudoers file" and exited 1. On 2027-01-01 that cost a window: both stops failed, the ports stayed
# bound, the port check refused and the flip rolled back with nothing stopped. The 31 tests did not
# catch it because they stub pm2 and never take the real path.
PM2="/home/ubuntu/bin/mv-pm2.sh"
if [ -x "$PM2" ]; then
  pm2do(){ sudo -n "$PM2" "$@"; }
else
  PM2="pm2"
  pm2do(){ sudo -n -u manavivaha env PM2_HOME="$PM2_HOME" pm2 "$@"; }
fi
app_name(){ eco_field "$1" apps.0.name; }
app_cwd(){ eco_field "$1" apps.0.cwd; }

mem_available_mb(){ awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo; }
swapfree_kb(){ awk '/SwapFree/{print $2}' /proc/meminfo; }
pswpout(){ awk '/^pswpout/{print $2}' /proc/vmstat; }
# grep -c prints a count even when it matches nothing, and its exit status is 1 in that case, so the
# old form ran BOTH and returned "0\n0". That made the swap gate print "[: 0 0: integer expression
# expected" on every run and pass anyway. One number, always.
oom_count(){ local n; n=$(sudo -n dmesg 2>/dev/null | grep -c "Out of memory" 2>/dev/null); printf '%s' "${n:-0}"; }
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
  d "forecast before the stop: MemAvailable MINIMUM over ${MV_MEM_WINDOW_BEFORE_SAMPLES}x${MV_MEM_WINDOW_BEFORE_INTERVAL_S}s plus the old pair's RSS, printed before anything stops"
  d "start the public poller at ${MV_PUBLIC_URL}/healthz once a second into $DTLOG"
  d "stop the old front ($(app_name "$RB_F_ECO"))"
  d "stop the old backend ($(app_name "$RB_B_ECO"))"
  d "wait for $F_PORT and $B_PORT to be free, then refuse if either still has a listener"
  d "post-stop store snapshot to $MV_STORE_SNAPSHOT_DIR/sameport-${SHA8}-poststop.json"
  d "memory gate after the stop: min MemAvailable over ${MV_MEM_WINDOW_STOP_SAMPLES}x${MV_MEM_WINDOW_STOP_INTERVAL_S}s >= ${MV_MIN_AVAILABLE_MB}MB"
  d "start the new backend ($(app_name "$NB_ECO")) on $B_PORT"
  d "readiness reads before the front: $(readiness_reads | cut -d'|' -f1,2 | tr '\n' ' ')"
  d "swap gate: pswpout rise <= ${MV_MAX_SWAPOUT_PAGES} pages and min MemAvailable over ${MV_MEM_WINDOW_STOP_SAMPLES}x${MV_MEM_WINDOW_STOP_INTERVAL_S}s >= ${MV_MIN_AVAILABLE_MB_AFTER}MB"
  d "start the new front ($(app_name "$NF_ECO")) on $F_PORT and wait for buildId $EXPECT (a wait, not a failure)"
  d "public identity: ${MV_PUBLIC_URL}/healthz and /api/health report $EXPECT within ${MV_PUBLIC_TIMEOUT_S}s"
  d "stop the poller and compute downtime from $DTLOG"
  d "store proof post, pm2 save, Caddyfile hash compared against the pre-run hash"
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

M0=$(mem_window "$MV_MEM_WINDOW_BEFORE_SAMPLES" "$MV_MEM_WINDOW_BEFORE_INTERVAL_S")
M0_SERIES="$MEM_WINDOW_VALUES"
M0_WINDOW=$(window_describe "$MV_MEM_WINDOW_BEFORE_SAMPLES" "$MV_MEM_WINDOW_BEFORE_INTERVAL_S")
SW0=$(swapfree_kb); PS0=$(pswpout); OOM0=$(oom_count)
OLD_F_PID=$(port_pid "$F_PORT"); OLD_B_PID=$(port_pid "$B_PORT")
FRSS=$(rss_mb "$OLD_F_PID"); BRSS=$(rss_mb "$OLD_B_PID")
# (3) THE FORECAST, BEFORE ANYTHING STOPS. The number that decides the start is on the record
# before it is spent, so a later reading can be judged against a prediction rather than a shrug.
say "forecast before the stop: MemAvailable_min=${M0}MB over ${M0_WINDOW} series=[${M0_SERIES}] SwapFree=${SW0}kB pswpout=$PS0 front_rss=${FRSS}MB back_rss=${BRSS}MB forecast_after_stop=$(forecast_after_stop "$M0" "$FRSS" "$BRSS")MB"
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
stop_out=$(pm2do stop "$OLD_F_APP" 2>&1); stop_rc=$?
[ -n "${stop_out:-}" ] && say "pm2 said: $stop_out"
say "stop front rc=$stop_rc"
say "stop the old backend ($OLD_B_APP, pid $OLD_B_PID)"
stop_out=$(pm2do stop "$OLD_B_APP" 2>&1); stop_rc=$?
[ -n "${stop_out:-}" ] && say "pm2 said: $stop_out"
say "stop backend rc=$stop_rc"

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

M1=$(mem_window "$MV_MEM_WINDOW_STOP_SAMPLES" "$MV_MEM_WINDOW_STOP_INTERVAL_S")
M1_SERIES="$MEM_WINDOW_VALUES"
M1_WINDOW=$(window_describe "$MV_MEM_WINDOW_STOP_SAMPLES" "$MV_MEM_WINDOW_STOP_INTERVAL_S")
SW1=$(swapfree_kb)
say "memory after the stop: MemAvailable_min=${M1}MB over ${M1_WINDOW} series=[${M1_SERIES}] (forecast was $(forecast_after_stop "$M0" "$FRSS" "$BRSS")MB) SwapFree=${SW1}kB"
say "$(mem_gate_line after-stop "$MV_MIN_AVAILABLE_MB" "$M1" "$MV_MEM_WINDOW_STOP_SAMPLES" "$MV_MEM_WINDOW_STOP_INTERVAL_S")"
if ! mem_gate_verdict "$MV_MIN_AVAILABLE_MB" "$M1"; then
  rollback "the minimum MemAvailable over the ${M1_WINDOW} window after the stop was ${M1:-UNREADABLE}MB, below the ${MV_MIN_AVAILABLE_MB}MB before-start bar"
fi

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

M2=$(mem_window "$MV_MEM_WINDOW_STOP_SAMPLES" "$MV_MEM_WINDOW_STOP_INTERVAL_S")
M2_SERIES="$MEM_WINDOW_VALUES"
M2_WINDOW=$(window_describe "$MV_MEM_WINDOW_STOP_SAMPLES" "$MV_MEM_WINDOW_STOP_INTERVAL_S")
PS1=$(pswpout); OOM1=$(oom_count)
d=$(( PS1 - PS0 ))
say "swap gate: pswpout baseline=$PS0 now=$PS1 delta=$d pages (bound ${MV_MAX_SWAPOUT_PAGES}), MemAvailable_min=${M2}MB over ${M2_WINDOW} series=[${M2_SERIES}] (floor ${MV_MIN_AVAILABLE_MB_AFTER}MB), oom events ${OOM0}->${OOM1}"
say "$(mem_gate_line after-floor "$MV_MIN_AVAILABLE_MB_AFTER" "$M2" "$MV_MEM_WINDOW_STOP_SAMPLES" "$MV_MEM_WINDOW_STOP_INTERVAL_S")"
if [ "$OOM1" -gt "$OOM0" ]; then rollback "the OOM killer fired during the start"; fi
if [ "$d" -gt "$MV_MAX_SWAPOUT_PAGES" ]; then rollback "$d pages swapped out since the baseline, over the ${MV_MAX_SWAPOUT_PAGES}-page bound"; fi
if ! mem_gate_verdict "$MV_MIN_AVAILABLE_MB_AFTER" "$M2"; then rollback "the minimum MemAvailable over the ${M2_WINDOW} window with the new backend up was ${M2:-UNREADABLE}MB, below the ${MV_MIN_AVAILABLE_MB_AFTER}MB floor"; fi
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

# ── PUBLIC IDENTITY, AND THE DOWNTIME THE VISITOR SAW ───────────────────────────────────────
write_marker "verifying"
pub=""; api=""
for i in $(seq 1 "$MV_PUBLIC_TIMEOUT_S"); do
  pub=$(pub_bid)
  # The API answers with a space after the colon ("release": "..."), so a pattern without one can
  # never match. On 2027-01-01 that made this loop blind: the build was correct and serving, the
  # loop could not see it, and it would have rolled back a healthy release at its timeout. Match
  # the key and let the space be optional.
  api=$(curl -s -m 8 "${MV_PUBLIC_URL}/api/health?cb=$(date +%s%N)" 2>/dev/null | grep -oE '"release"[[:space:]]*:[[:space:]]*"[^"]*"' | sed 's/.*"\([^"]*\)"$/\1/')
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
say "pm2 entries: $(pm2do jlist 2>/dev/null | python3 -c 'import sys,json;[print(a["name"]+"="+a["pm2_env"]["status"],end=" ") for a in json.load(sys.stdin)]' 2>/dev/null)"
STORE_PROOF_POST=$(store_proof post)
say "flipped and verified: buildId=$pub api=$api downtime=$DT_RESULT"
result "flipped" "same-port cutover verified: public healthz and api on $EXPECT/$SHA, old pair stopped, new pair on $F_PORT/$B_PORT, Caddyfile unchanged, downtime $DT_RESULT" "$pub" 0

#!/usr/bin/env bash
PM2_HOME="${PM2_HOME:-/home/manavivaha/.pm2}"; export PM2_HOME
# The refusal half of the flip - restore_old_backend and the three refusals - lives in its own file
# so it can be tested with a fake pm2 and a fake curl, with no daemon and no live port. One
# implementation: this script and the test call the same functions.
# shellcheck source=/dev/null
. "$(dirname "$0")/mv-flip-refusals.sh"
# Blue/green flip. New colour comes up on idle ports, is health-checked THERE, Caddy is
# reloaded onto it, and only then is the old colour stopped. A failure before the Caddy
# reload changes nothing; a failure after it flips Caddy back to the still-running old one.
#
# usage: mv-flip.sh <sha> <new_front_eco> <new_back_eco> <rb_front_eco> <rb_back_eco> \
#                   <expected_build> <previous_build> <old_front_app> <old_back_app> \
#                   <new_front_port> <new_back_port> <old_front_port> <old_back_port>
set -u

# The readiness probe and its selftest are defined before any argument is read, so the selftest can
# run with no flip arguments at all (and with none of the flip's side effects).
R="${MV_FLIP_SCRATCH:-/tmp/mv-flip-scratch-$$}"
mkdir -p "$R" || { echo "cannot create scratch $R" >&2; exit 2; }
_probe_say(){ if declare -F say >/dev/null 2>&1; then say "$@"; else echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; fi; }


# ── THE READINESS READS: what the PRERENDER needs, not what the port answers ──────────────────
# A LISTENING BACKEND IS NOT A BACKEND THAT ANSWERS THE READS THE PRERENDER MAKES. Measured on
# dd05420d: the front began serving at 03:35:14 and the new backend answered /api/health at
# 03:35:09. The first /safety prerender landed in that gap, its read timed out at 800ms, and the
# page baked an empty select - one option list with zero entries in 104KB of HTML - and sat wrong
# for 9h45m because ISR only re-renders on the first request after expiry.
#
# THAT WAS ONE ROUTE. This is the generalisation: every read the prerender makes, each against the
# budget its own page allows, and each asserted on WHAT THE PAGE NEEDS rather than on a 200 - a 200
# carrying an empty body is exactly the failure this exists to catch.
#
#   path                          budget   page that gives up at that budget
#   /api/safety/tips              800ms    /safety, /en/safety (the page's own fetch timeout)
#   /internal/community-snapshot  4000ms   the caste pages and their indexability metadata
#                                          (AbortSignal.timeout, default 4000)
#
# NOT COVERED, and it says so rather than implying coverage: the parameterised routes that read the
# backend per request (vendors/[id], p/[slug], r/[code], org/[slug]) cannot be probed at flip time
# without inventing a slug, so a green probe says nothing about them; and every client-side fetch
# happens after the page is served. Adding a row here is how a new prerender read gets covered.
readiness_reads(){
  cat <<'ROWS'
/api/safety/tips|800|nonempty|/safety, /en/safety
/internal/community-snapshot|4000|nonempty|the caste pages and their indexability metadata
ROWS
}

# 0 when every read answered with a body the page can select from, inside that page's budget.
# 2 when one did not; the reason is printed and the CALLER decides what to do about it, so this is
# testable with no pm2 and no live colour.
probe_real_reads(){ # <base-url> [attempts]
  local base="$1" attempts="${2:-30}" entry path budget need who i out last_code last_ms ok
  while IFS='|' read -r path budget need who; do
    [ -n "${path:-}" ] || continue
    ok=0; last_code=000; last_ms=0
    for i in $(seq 1 "$attempts"); do
      out=$(curl -s -m 5 -o "$R/realread.json" -w '%{http_code} %{time_total}' "${base}${path}" 2>/dev/null || echo "000 0")
      last_code=${out%% *}
      last_ms=$(python3 -c "print(int(float('${out##* }' or 0)*1000))" 2>/dev/null || echo 0)
      if [ "$last_code" = "200" ] && [ "$last_ms" -le "$budget" ] \
         && python3 -c "import json,sys;d=json.load(open(sys.argv[1]));sys.exit(0 if d else 1)" "$R/realread.json" 2>/dev/null; then
        ok=1; break
      fi
      sleep 2
    done
    if [ "$ok" != "1" ]; then
      _probe_say "READINESS READ FAILED: ${path} did not answer with a non-empty body inside the ${budget}ms its page allows (last: HTTP ${last_code} in ${last_ms}ms); ${who} would bake an empty page"
      return 2
    fi
    _probe_say "readiness read ${path} answered in ${last_ms}ms (budget ${budget}ms, page: ${who})"
  done < <(readiness_reads)
  return 0
}

# ── SELFTEST: red against a deliberately not-ready backend, green against a ready one, and red
# against a 200 that carries an empty body. A gate nobody has seen fail is a gate nobody tested.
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
    echo "  right thing. The values the box runs, as printed in FLIP-RUNBOOK.md step 5:" >&2
    echo "    MV_MIN_AVAILABLE_MB=330        the box's pre-start bar" >&2
    echo "    MV_MIN_AVAILABLE_MB_AFTER=250  floor 150 + margin 100, the rule derived 2026-12-27" >&2
    echo "    MV_MAX_SWAPOUT_PAGES=16384     2.4x the 6,673 pages measured on attempt 4" >&2
    echo "  Pass all three on the command line; see FLIP-RUNBOOK.md." >&2
    return 2
  fi
  return 0
}

if [ "${MV_FLIP_SELFTEST_MEMINPUTS:-0}" = "1" ]; then
  m_fail=0
  m_expect(){ local want="$1" got="$2" label="$3"; if [ "$want" = "$got" ]; then echo "PASS $label"; else echo "FAIL $label (want rc=$want got rc=$got)"; m_fail=$((m_fail+1)); fi; }
  ( MV_MIN_AVAILABLE_MB=""; MV_MIN_AVAILABLE_MB_AFTER=""; MV_MAX_SWAPOUT_PAGES="" ; require_safety_inputs ) >/dev/null 2>&1; m_expect 2 $? "no inputs at all is refused"
  ( MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=""; MV_MAX_SWAPOUT_PAGES=16384 ; require_safety_inputs ) >/dev/null 2>&1; m_expect 2 $? "a missing floor is refused"
  ( MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER="lots"; MV_MAX_SWAPOUT_PAGES=16384 ; require_safety_inputs ) >/dev/null 2>&1; m_expect 2 $? "a non-numeric floor is refused"
  ( MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=250; MV_MAX_SWAPOUT_PAGES="" ; require_safety_inputs ) >/dev/null 2>&1; m_expect 2 $? "a missing swap bound is refused"
  ( MV_MIN_AVAILABLE_MB=330; MV_MIN_AVAILABLE_MB_AFTER=250; MV_MAX_SWAPOUT_PAGES=16384 ; require_safety_inputs ) >/dev/null 2>&1; m_expect 0 $? "the rule's own three numbers pass"
  [ "$m_fail" = 0 ] && { echo "SELFTEST PASSED"; exit 0; } || { echo "SELFTEST FAILED"; exit 1; }
fi

if [ "${MV_FLIP_SELFTEST_READINESS:-0}" = "1" ]; then
  st_fail=0
  st_expect(){ local want="$1" got="$2" label="$3"; if [ "$want" = "$got" ]; then echo "PASS $label"; else echo "FAIL $label (want rc=$want got rc=$got)"; st_fail=$((st_fail+1)); fi; }
  # A FRESH PORT PER RUN, AND A CONTROL REQUEST BEFORE THE VERDICT. The first version reused one
  # port across three runs: the second bind failed in TIME_WAIT, every probe got connection
  # refused, and both red cases "passed" because the fixture was not there - a red for the wrong
  # reason is the same defect as a green for the wrong reason. The control request makes "the
  # fixture answered" a fact the verdict depends on rather than an assumption.
  st_run(){
    local mode="$1"
    ST_PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
    FIXTURE_MODE="$mode" python3 -c '
import http.server, json, os, sys, time
mode = os.environ["FIXTURE_MODE"]
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if mode == "slow":
            time.sleep(1.2)
        body = b"" if mode == "empty" else json.dumps({"items": [1, 2, 3]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass
http.server.HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
' "$ST_PORT" &
    local pid=$! up=0 i
    for i in $(seq 1 20); do
      if curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${ST_PORT}/api/safety/tips" 2>/dev/null | grep -q 200; then up=1; break; fi
      sleep 0.2
    done
    if [ "$up" != "1" ]; then
      kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
      echo "FIXTURE NOT UP (${mode}) - the verdict below would be meaningless"
      return 99
    fi
    probe_real_reads "http://127.0.0.1:${ST_PORT}" 1 >/dev/null 2>&1
    local rc=$?
    kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
    return $rc
  }
  st_run empty; st_expect 2 $? "a 200 with an empty body is refused"
  st_run slow;  st_expect 2 $? "a body slower than the page budget is refused"
  st_run ready; st_expect 0 $? "a ready backend passes"
  [ "$st_fail" = 0 ] && { echo "SELFTEST PASSED"; exit 0; } || { echo "SELFTEST FAILED"; exit 1; }
fi
# WHAT THIS PROVES AND WHAT IT CANNOT SEE: deploy/FLIP-PROOF.md. Read it before you
# trust a green flip: it names the routes and the classes of failure this script does not
# look at, and the two claims a green flip does not make.
# ── THE CADDY MOVE IS ASSERTED BEFORE THE LIVE FILE IS TOUCHED ────────────────────────────────
# The move is a string substitution on two exact patterns, so all it guarantees is that the lines
# it MATCHED changed. A third upstream, a handler written as `to localhost:8036`, a reverse_proxy
# carrying a scheme, a port built from a variable or a second site block on the old pair all
# survive untouched and keep serving the OLD COLOUR while the API moves. That is a split identity,
# and it is worse than an outage: both endpoints answer and the site looks up.
#
# The post-reload caddy-ports check cannot close this. It runs AFTER the reload and compares the
# upstreams it can parse, so it catches "the flip half-took and rolled back", not "the flip
# half-took". This runs on the backup, before anything is written, and refuses on:
#   LEFTOVER                     a line that still names an old port and was NOT changed by the
#                                substitution (the handler in another form)
#   NO-FRONT-MOVED / NO-BACK-MOVED   nothing matched that pattern, so that colour would not move
#   CHANGED-BUT-NOT-PREDICTED / PREDICTED-BUT-UNCHANGED
#                                the substitution did something other than exactly what it predicted
# Comments are exempt from LEFTOVER: a comment cannot serve traffic, and refusing on one would
# block a legitimate flip.
caddy_move_check(){ # <file> <old_front> <new_front> <old_back> <new_back>; moved file on stdout
  awk -v of="$2" -v nf="$3" -v ob="$4" -v nb="$5" '
    {
      old=$0; pred=0; isf=0; isb=0; line=$0
      if (index(old, "reverse_proxy localhost:" of)) { pred=1; isf=1 }
      if (index(old, "reverse_proxy localhost:" ob)) { pred=1; isb=1 }
      if (isf) gsub("reverse_proxy localhost:" of, "reverse_proxy localhost:" nf, line)
      if (isb) gsub("reverse_proxy localhost:" ob, "reverse_proxy localhost:" nb, line)
      print line
      if (line != old) {
        changed++
        if (!pred) { print "  CADDY MOVE: CHANGED-BUT-NOT-PREDICTED line " FNR ": " old > "/dev/stderr"; bad=1 }
        if (isf) fmoved++
        if (isb) bmoved++
      } else if (pred) {
        print "  CADDY MOVE: PREDICTED-BUT-UNCHANGED line " FNR ": " old > "/dev/stderr"; bad=1
      }
      if (line == old && line !~ /^[ \t]*#/) {
        if (line ~ ("(localhost|127\\.0\\.0\\.1|\\[::1\\]):" of "([^0-9]|$)") ||
            line ~ ("(localhost|127\\.0\\.0\\.1|\\[::1\\]):" ob "([^0-9]|$)")) {
          print "  CADDY MOVE: LEFTOVER line " FNR ": " line > "/dev/stderr"; bad=1
        }
      }
    }
    END{
      if (fmoved+0 == 0) { print "  CADDY MOVE: NO-FRONT-MOVED - nothing matched reverse_proxy localhost:" of > "/dev/stderr"; bad=1 }
      if (bmoved+0 == 0) { print "  CADDY MOVE: NO-BACK-MOVED - nothing matched reverse_proxy localhost:" ob > "/dev/stderr"; bad=1 }
      print "  CADDY MOVE: changed=" changed+0 " front_moved=" fmoved+0 " back_moved=" bmoved+0 > "/dev/stderr"
      exit (bad+0) ? 2 : 0
    }' "$1"
}

# A check that has only ever passed on a clean file has not been tested. These five fixtures are
# the shapes that actually break the move, and the `to`-handler one is the case this exists for.
if [ "${MV_FLIP_SELFTEST_CADDYMOVE:-0}" = "1" ]; then
  c_fail=0
  c_expect(){ local want="$1" got="$2" label="$3"; if [ "$want" = "$got" ]; then echo "PASS $label"; else echo "FAIL $label (want rc=$want got rc=$got)"; c_fail=$((c_fail+1)); fi; }
  c_says(){ if grep -q "$1" "$2"; then echo "PASS $3"; else echo "FAIL $3 (expected '$1' in the report)"; c_fail=$((c_fail+1)); fi; }
  T=$(mktemp -d)
  cat > "$T/clean" <<'CADDY'
manavivaha.in {
	reverse_proxy localhost:3050
	handle /api/* {
		reverse_proxy localhost:8040
	}
}
CADDY
  cat > "$T/toform" <<'CADDY'
manavivaha.in {
	reverse_proxy localhost:3050
	handle /api/* {
		reverse_proxy localhost:8040
	}
	handle /old/* {
		reverse_proxy {
			to localhost:8040
		}
	}
}
CADDY
  cat > "$T/scheme" <<'CADDY'
manavivaha.in {
	reverse_proxy localhost:3050
	handle /api/* {
		reverse_proxy https://localhost:8040
	}
}
CADDY
  cat > "$T/none" <<'CADDY'
manavivaha.in {
	handle /api/* {
		reverse_proxy {
			to localhost:8040
		}
	}
}
CADDY
  cat > "$T/comment" <<'CADDY'
manavivaha.in {
	# was reverse_proxy localhost:8040 before the move
	reverse_proxy localhost:3050
	handle /api/* {
		reverse_proxy localhost:8040
	}
}
CADDY
  caddy_move_check "$T/clean" 3050 3046 8040 8036 >/dev/null 2>"$T/r1"; c_expect 0 $? "a file where every reference is in the recognised form passes"
  caddy_move_check "$T/toform" 3050 3046 8040 8036 >/dev/null 2>"$T/r2"; c_expect 2 $? "a 'to localhost:<old>' handler REFUSES"
  c_says "LEFTOVER line 8" "$T/r2" "  and the refusal names line 8, the handler that would keep serving the old colour"
  caddy_move_check "$T/scheme" 3050 3046 8040 8036 >/dev/null 2>"$T/r3"; c_expect 2 $? "a reverse_proxy carrying a scheme REFUSES"
  c_says "LEFTOVER line 4" "$T/r3" "  and names line 4"
  caddy_move_check "$T/none" 3050 3046 8040 8036 >/dev/null 2>"$T/r4"; c_expect 2 $? "a file with no recognised reference REFUSES rather than moving nothing"
  c_says "NO-FRONT-MOVED" "$T/r4" "  and says the front would not have moved"
  caddy_move_check "$T/comment" 3050 3046 8040 8036 >/dev/null 2>"$T/r5"; c_expect 0 $? "a comment naming an old port is exempt"
  if caddy_move_check "$T/clean" 3050 3046 8040 8036 2>/dev/null | grep -q "reverse_proxy localhost:3046" && \
     caddy_move_check "$T/clean" 3050 3046 8040 8036 2>/dev/null | grep -q "reverse_proxy localhost:8036"; then
    echo "PASS the passing fixture really is rewritten onto 3046/8036"
  else
    echo "FAIL the passing fixture was not rewritten onto the new pair"; c_fail=$((c_fail+1))
  fi
  rm -rf "$T"
  [ "$c_fail" = 0 ] && { echo "SELFTEST PASSED"; exit 0; } || { echo "SELFTEST FAILED"; exit 1; }
fi

# ── THE NEW COLOUR MUST BE LOOPBACK-ONLY BEFORE CADDY POINTS AT IT ────────────────────────────
# mv-preflight-flip.sh can only check the CURRENT colour: it runs before the new one exists, and its
# own comment says "no release other than the current colour may listen on anything but loopback".
# On 2026-12-20 a front came up on 0.0.0.0 for want of a HOSTNAME - reachable without Caddy, no TLS,
# no headers, no /api routing - and nothing in the flip said so. The new colour's own sockets exist
# only here, so they are checked here, before the reload, and a refusal writes nothing.
# It sits beside the Caddy move assertion on purpose: nothing about the move may be half-done, and
# neither may the colour it points at.
loopback_only(){ # <port> <label> -> 0 every listener is loopback, 1 something is not, 2 nothing listens
  local port="$1" label="$2" addrs a bad=0
  addrs=$(${MV_LISTEN_SS_CMD:-ss} -ltnH "sport = :$port" 2>/dev/null | awk 'NF{print $4}')
  [ -n "$addrs" ] || { echo "LISTEN GATE: nothing is listening on $port ($label)"; return 2; }
  while IFS= read -r a; do
    [ -n "$a" ] || continue
    case "$a" in
      127.0.0.1:*|\[::1\]:*) : ;;
      *) echo "LISTEN GATE: $label is listening on $a - NOT loopback"; bad=1 ;;
    esac
  done <<< "$addrs"
  [ "$bad" = 0 ] && echo "LISTEN GATE: $label listens only on $(printf '%s' "$addrs" | tr '\n' ' ')"
  [ "$bad" = 0 ] && return 0 || return 1
}

# Red, not just green: the shapes ss actually prints on this box, plus real sockets bound here.
if [ "${MV_FLIP_SELFTEST_LISTEN:-0}" = "1" ]; then
  l_fail=0
  l_expect(){ local want="$1" got="$2" label="$3"; if [ "$want" = "$got" ]; then echo "PASS $label"; else echo "FAIL $label (want rc=$want got rc=$got)"; l_fail=$((l_fail+1)); fi; }
  l_says(){ if printf '%s' "$2" | grep -q "$1"; then echo "PASS $3"; else echo "FAIL $3 (expected '$1' in the output)"; l_fail=$((l_fail+1)); fi; }
  T=$(mktemp -d)
  cat > "$T/ss-loop" <<'SH'
#!/bin/sh
echo "LISTEN 0 511 127.0.0.1:39501 0.0.0.0:*"
echo "LISTEN 0 511 [::1]:39501 [::]:*"
SH
  cat > "$T/ss-any4" <<'SH'
#!/bin/sh
echo "LISTEN 0 511 0.0.0.0:39502 0.0.0.0:*"
SH
  cat > "$T/ss-any6" <<'SH'
#!/bin/sh
echo "LISTEN 0 511 *:39503 *:*"
SH
  cat > "$T/ss-mixed" <<'SH'
#!/bin/sh
echo "LISTEN 0 511 127.0.0.1:39504 0.0.0.0:*"
echo "LISTEN 0 511 0.0.0.0:39504 0.0.0.0:*"
SH
  cat > "$T/ss-none" <<'SH'
#!/bin/sh
exit 0
SH
  chmod +x "$T"/ss-*
  out=$(MV_LISTEN_SS_CMD="$T/ss-loop" loopback_only 39501 "front"); l_expect 0 $? "127.0.0.1 and [::1] only PASSES"
  l_says "127.0.0.1:39501" "$out" "  and prints the address it saw"
  MV_LISTEN_SS_CMD="$T/ss-any4" loopback_only 39502 "front" >"$T/o2" 2>&1; l_expect 1 $? "0.0.0.0 REFUSES"
  l_says "0.0.0.0:39502" "$(cat "$T/o2")" "  and names the wildcard address"
  MV_LISTEN_SS_CMD="$T/ss-any6" loopback_only 39503 "front" >"$T/o3" 2>&1; l_expect 1 $? "* (IPv6 any) REFUSES"
  MV_LISTEN_SS_CMD="$T/ss-mixed" loopback_only 39504 "front" >"$T/o4" 2>&1; l_expect 1 $? "loopback plus a wildcard on the same port REFUSES"
  MV_LISTEN_SS_CMD="$T/ss-none" loopback_only 39505 "front" >"$T/o5" 2>&1; l_expect 2 $? "nothing listening REFUSES"
  l_says "nothing is listening" "$(cat "$T/o5")" "  and says so rather than passing"
  # and against real sockets on this machine, not only fixtures
  python3 -c 'import socket,time
s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.bind(("127.0.0.1",39511)); s.listen(1); time.sleep(25)' &
  P1=$!
  python3 -c 'import socket,time
s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.bind(("0.0.0.0",39512)); s.listen(1); time.sleep(25)' &
  P2=$!
  sleep 1
  loopback_only 39511 "real loopback socket" >"$T/o6" 2>&1; l_expect 0 $? "a real socket bound to 127.0.0.1 PASSES"
  loopback_only 39512 "real wildcard socket" >"$T/o7" 2>&1; l_expect 1 $? "a real socket bound to 0.0.0.0 REFUSES"
  l_says "0.0.0.0:39512" "$(cat "$T/o7")" "  and names it"
  loopback_only 39513 "real empty port" >/dev/null 2>&1; l_expect 2 $? "a real empty port REFUSES"
  kill $P1 $P2 2>/dev/null; wait $P1 $P2 2>/dev/null
  rm -rf "$T"
  [ "$l_fail" = 0 ] && { echo "SELFTEST PASSED"; exit 0; } || { echo "SELFTEST FAILED"; exit 1; }
fi

MV_FLIP_DRY_RUN="${MV_FLIP_DRY_RUN:-0}"
if [ "${1:-}" = "--dry-run" ]; then MV_FLIP_DRY_RUN=1; shift; fi
SHA="$1"; NF_ECO="$2"; NB_ECO="$3"; RF_ECO="$4"; RB_ECO="$5"; EXPECT="$6"; PREV="$7"
OLD_F="$8"; OLD_B="$9"; NF_PORT="${10}"; NB_PORT="${11}"; OF_PORT="${12}"; OB_PORT="${13}"
OUT="/home/ubuntu/flip-result-${SHA}.json"; LOG="/home/ubuntu/flip-${SHA}.log"
# ROUTE TEXT COMPARISON. The capture is the OLD colour's visible text, the compare is the NEW
# colour's, and the expectations file is keyed by the release being deployed because the decision to
# change a page belongs to the release rather than to the flip.
ROUTE_CAPTURE_DIR="${MV_ROUTE_CAPTURE_DIR:-/home/ubuntu/route-captures}"
ROUTE_SET="${MV_ROUTE_SET:-/ /en /terms /en/terms /privacy /en/privacy /safety /en/safety /pricing /en/pricing}"
PRICE_ROUTES="${MV_PRICE_ROUTES:-/pricing /en/pricing}"
ROUTE_EXPECT_FILE="${MV_ROUTE_EXPECT_FILE:-$ROUTE_CAPTURE_DIR/expectations-${SHA}.txt}"

# SCRATCH DIR FOR THE REAL-READ PROBE. It was defined only inside dry_run() as `local R`, and the
# real path at the probe used it anyway: under set -u every attempt died on "R: unbound variable"
# before curl ran, the loop could only time out, and the log printed "HTTP  in 0ms" - a probe that
# never fired, reading as a backend that answered nothing.
R="${MV_FLIP_SCRATCH:-/tmp/mv-flip-scratch-$$}"
mkdir -p "$R" || { echo "cannot create scratch $R" >&2; exit 2; }

# ── DRY RUN: every privileged operation, in order, starting nothing ───────────────────────────
DRY_FAIL=0; DRY_N=0
dry(){ local d="$1"; shift; DRY_N=$((DRY_N+1))
  if "$@" >/dev/null 2>&1; then printf "  DRY OK   [%02d] %s\n" "$DRY_N" "$d"
  else printf "  DRY FAIL [%02d] %s\n" "$DRY_N" "$d"; DRY_FAIL=$((DRY_FAIL+1)); fi; }
dry_print(){ DRY_N=$((DRY_N+1)); printf "  DRY OK   [%02d] %s (would run, not run)\n" "$DRY_N" "$1"; }
dry_run(){
  local R=/tmp/mv-flip-dryrun
  # THE MEMBER-STORE SNAPSHOT NEVER GOES IN /tmp. It used to: a full copy of the live store was
  # written to /tmp/mv-flip-dryrun/varlib/pre.json and left there after the run, which is exactly
  # the exposure mv-plaintext-sweep.service exists to catch - on 2026-12-24 01:38Z it found that
  # file as a REAL hit, 244,659 bytes, 21 member records. The Caddy copy and the count markers stay
  # in /tmp because the deploy user has to read them and they carry no member data; the store copy
  # goes in a root-only directory under /var/lib/manavivaha and is removed on exit, INCLUDING on
  # failure, so a failed dry run cannot leave it behind either.
  local SD
  SD=$(priv "mktemp -d /var/lib/manavivaha/flip-dryrun-store.XXXXXXXX") || return 1
  priv "chmod 700 '$SD'" || return 1
  DRY_STORE="$SD"; trap 'sudo -n rm -rf "$DRY_STORE"' EXIT INT TERM
  rm -rf "$R"; mkdir -p "$R/varlib" "$R/caddy" || return 1
  echo "DRY RUN: scratch root $R; live Caddyfile, live store and every process are READ ONLY"
  local lbf lbp st
  # Self-contained on purpose: the dry run must work wherever it is invoked, so it does not call
  # this script's own helpers (defined further down). Each line is the same privileged shape the
  # flip uses at that step, which is what makes it a real check rather than a description.
  lbf=$(sudo ss -lptnH "sport = :$OF_PORT" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2)
  lbp=$(sudo ss -lptnH "sport = :$OB_PORT" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2)
  dry "ss read: pid on the old front port" test -n "$lbf"
  dry "ss read: pid on the old backend port" test -n "$lbp"
  st=$(sudo sh -c "tr '\0' '\n' < /proc/$lbp/environ" 2>/dev/null | sed -n 's/^TSAP_DB_FILE=//p' | head -1)
  dry "store path from the live backend environment" test -n "$st"
  dry "admin key from a process environment" test -n "$(sudo sh -c "tr '\0' '\n' < /proc/$lbp/environ" 2>/dev/null | sed -n 's/^ADMIN_KEY=//p' | head -1)"
  dry "readlink /proc/<front pid>/exe" sudo readlink "/proc/$lbf/exe"
  dry "read /proc/<pid>/cmdline" sh -c "tr '\0' ' ' < /proc/$lbp/cmdline"
  dry "mkdir the store-report directory (scratch, root-owned 700 to mirror /var/lib/manavivaha)" priv "mkdir -p '$R/varlib' && chmod 700 '$R/varlib'"
  dry "store count 1 with the redirect INSIDE sudo" priv "python3 /home/ubuntu/bin/mv-store-count.py --store '$st' > '$R/varlib/pre.txt' 2>/dev/null"
  dry "store count 2 the same way" priv "python3 /home/ubuntu/bin/mv-store-count.py --store '$st' > '$R/varlib/post.txt' 2>/dev/null"
  dry "store snapshot cp into a root-only directory outside /tmp" priv "cp '$st' '$SD/pre.json'"
  dry "chmod 600 the snapshot" priv "chmod 600 '$SD/pre.json'"
  dry "marker write (scratch, same tee idiom)" sh -c "printf '{\"pid\":1}' | sudo -n tee '$R/FLIP-IN-PROGRESS' >/dev/null"
  dry "marker clear (scratch)" priv "rm -f '$R/FLIP-IN-PROGRESS'"
  dry "copy the live Caddyfile to a scratch backup" priv "cp /etc/caddy/Caddyfile '$R/caddy/Caddyfile.bak'"
  dry "port substitution on a scratch copy" sh -c "cp /etc/caddy/Caddyfile '$R/caddy/Caddyfile' && sed -i 's|reverse_proxy localhost:$OB_PORT|reverse_proxy localhost:$NB_PORT|g; s|reverse_proxy localhost:$OF_PORT|reverse_proxy localhost:$NF_PORT|g' '$R/caddy/Caddyfile'"
  dry "caddy validate the scratch copy" priv "caddy validate --config '$R/caddy/Caddyfile'"
  dry "postflip caddy-ports against the MOVED scratch copy" env CADDYFILE="$R/caddy/Caddyfile" bash /home/ubuntu/bin/mv-postflip-checks.sh caddy-ports "$NF_PORT" "$NB_PORT"
  dry "restore the scratch copy from its backup" priv "cp '$R/caddy/Caddyfile.bak' '$R/caddy/Caddyfile'"
  dry "store subset compare against the snapshot" priv "python3 /home/ubuntu/bin/store_subset.py '$SD/pre.json' '$st'"
  dry "pm2 jlist read as the app user" sudo -u manavivaha pm2 jlist
  dry "pm2 pid read as the app user" sudo -u manavivaha pm2 pid manavivaha-backend-8c5b5978
  dry "git rev-list read as the repo owner" sudo -u ubuntu git -C /home/ubuntu/shubhalagnam rev-list --count HEAD..HEAD
  dry "liveness check on a pid" sudo kill -0 "$lbp"
  dry_print "pm2 start a colour"
  # THE ORDER IS THE CHECK. A future edit that puts the page gate back after the stop leaves every
  # operation still passing while the flip goes back to aborting with a dead backend, so the order is
  # asserted on the printed output below rather than trusted to the code above staying in this shape.
  dry_print "route text capture against the OLD colour, before anything stops"
  dry_print "tree integrity and postflip page gate on the new front port"
  dry_print "route text compare and the prices check against the new colour"
  dry_print "stop the OLD backend and reload the new store"
  dry_print "pm2 delete a colour"
  dry_print "pm2 save"
  dry_print "systemctl reload caddy"
  dry_print "caddy reload"
  if awk '/DRY OK   \[[0-9]+\] tree integrity and postflip page gate/{g=NR} /DRY OK   \[[0-9]+\] stop the OLD backend and reload/{s=NR} END{exit !(g && s && g < s)}' "$LOG"; then
    echo "DRY RUN ORDER OK: the page gate precedes the old-backend stop"
  else
    echo "DRY RUN ORDER FAIL: the page gate does not precede the old-backend stop"
    DRY_FAIL=$((DRY_FAIL+1))
  fi
  if awk '/DRY OK   \[[0-9]+\] route text capture against the OLD colour/{c=NR} /DRY OK   \[[0-9]+\] route text compare and the prices check/{m=NR} /DRY OK   \[[0-9]+\] stop the OLD backend and reload/{s=NR} END{exit !(c && m && s && c < s && m < s)}' "$LOG"; then
    echo "DRY RUN ORDER OK: capture and compare both precede the old-backend stop"
  else
    echo "DRY RUN ORDER FAIL: the route comparison is not reached before the old-backend stop"
    DRY_FAIL=$((DRY_FAIL+1))
  fi
  echo "DRY RUN: $DRY_N operations, $DRY_FAIL failed"
  [ "$DRY_FAIL" = "0" ]
}

PM2="/home/ubuntu/bin/mv-pm2.sh"
exec >>"$LOG" 2>&1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
# The store snapshots live in /var/lib/manavivaha, which is root-only. Reading them as the deploy
# user fails with EACCES and yields an EMPTY string - which made the post-finish comparison compare
# nothing to nothing and call it a match. Every read of a snapshot goes through this one function.
store_records(){ priv "sed -n 's/^  \(records=.*\)/\1/p' '$1'" 2>/dev/null | head -1; }

# ── ONE PRIVILEGE IDIOM ────────────────────────────────────────────────────────────────────────
# This script runs as the deploy user, not as root, so every privileged operation goes through
# this helper. "$1" is ONE string, already quoted by the caller: "$*" would re-split it and the
# shell would re-parse the pieces, so an argument containing a space or a quote would change
# meaning. Any redirection the operation needs happens INSIDE the elevated shell - `sudo cmd >
# file` does its `>` as the caller and fails on a root-owned directory, which is how four flip
# attempts were stopped on 2026-12-22.
priv(){ sudo -n sh -c "$1"; }

# Which path made the new colour see the old colour's final flush is part of the result, not a
# note in the log: on the day nobody remembers which branch ran, and the two cost very different
# amounts of downtime. Recorded on every outcome, including the ones that never got that far.
# >>> preflight-gates: two assertions that come from measurement rather than judgement
# SAFETY INPUTS DO NOT DEFAULT TO SOMETHING LOOSER THAN THE RULE.
# These two used to default to 300 and 150 while the box runs 330 and 250. Omitting a variable
# therefore produced a flip that PROCEEDED on a margin nobody chose, and every signal said it
# worked - the same shape as the BACK_PORT=8027 defect: a default looser than the rule reads as
# healthy. Typing nothing must not be less safe than typing the right thing, so there is no
# permissive fallback any more: absent, empty or non-numeric REFUSES with a message that names the
# rule's own numbers. A flip that cannot state its memory floor does not start.

MV_MIN_AVAILABLE_MB="${MV_MIN_AVAILABLE_MB:-}"
# Main's ruling 2026-12-22 09:00 IST: the 450MB before-start number was a heuristic standing in for
# conditions that now actually exist and are enforced - the 150MB floor, the 2048-page swap bound and
# the OOM check, all of which run through the start and the swap. The before-start gate only has to
# answer one question: is there room to boot a colour whose measured peak is 135MB and 190MB. 300MB
# answers that with margin. It is not to go below 300MB without main.
MV_MIN_AVAILABLE_MB_AFTER="${MV_MIN_AVAILABLE_MB_AFTER:-}"
MV_MEM_WAIT_S="${MV_MEM_WAIT_S:-300}"
mem_available_mb(){ awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo; }

# 450MB is a fresh pair's peak (295MB) plus 150MB of margin. Below it we WAIT rather than start:
# a colour that cannot get its pages up answers late or not at all, and on this box the thing that
# pays for that is the colour that is still serving members.

wait_for_memory(){
  local tag="$1" waited=0 a
  while :; do
    a=$(mem_available_mb)
    if [ "${a:-0}" -ge "$MV_MIN_AVAILABLE_MB" ]; then
      say "MEMORY GATE [$tag]: MemAvailable ${a}MB >= ${MV_MIN_AVAILABLE_MB}MB"
      return 0
    fi
    if [ "$waited" -ge "$MV_MEM_WAIT_S" ]; then
      say "MEMORY GATE [$tag]: MemAvailable ${a}MB still below ${MV_MIN_AVAILABLE_MB}MB after waiting ${waited}s"
      return 1
    fi
    if [ $((waited % 30)) -eq 0 ]; then
      say "MEMORY GATE [$tag]: MemAvailable ${a}MB below ${MV_MIN_AVAILABLE_MB}MB; waiting (${waited}s of ${MV_MEM_WAIT_S}s)"
    fi
    sleep 10; waited=$((waited + 10))
  done
}

# The second memory check is a different question with a different number: by then the new
# colour's peak is already paid for, so the threshold is 150MB of headroom, not 450MB, and
# waiting would achieve nothing because the new colour is up.
mem_after_ok(){
  local a
  a=$(mem_available_mb)
  if [ "${a:-0}" -lt "$MV_MIN_AVAILABLE_MB_AFTER" ]; then
    say "MEMORY GATE [before-stopping-old]: MemAvailable ${a}MB is below ${MV_MIN_AVAILABLE_MB_AFTER}MB with the new colour up"
    return 1
  fi
  say "MEMORY GATE [before-stopping-old]: MemAvailable ${a}MB >= ${MV_MIN_AVAILABLE_MB_AFTER}MB with the new colour up"
  return 0
}

# SWAP GATE. Main's ruling of 2026-12-22 08:55 IST, recorded here with its reasoning:
# The previous form of this gate - "zero pages swapped out since the baseline" - was not measuring
# memory pressure. It was measuring whether the kernel evicted a single page, on a box that already
# has about 500MB swapped and is starting a second Node server. Zero pages there is not a safety
# property, it is a lottery, and three runs three minutes apart proved it: pass at 518MB of headroom,
# fail at 463MB, fail at 456MB, identical work each time. A gate whose outcome depends on which way
# the wind blows is not a gate either. Bounding the eviction and holding a hard floor on what is
# actually available measures the thing that matters.
#
# Four conditions, all enforced here, all printed in the flip record:
#   1. pswpout delta from the baseline at most MV_MAX_SWAPOUT_PAGES (16384 pages, 2.4x the 6,673
#      pages measured on attempt 4 - passed in, no default; see the note under the assignment).
#   2. MemAvailable at least MV_MIN_AVAILABLE_MB_AFTER (250MB, the rule of 2026-12-27: floor 150 +
#      margin 100) at every checkpoint, not only the end.
#   3. No OOM killer event in dmesg since the baseline.
#   4. If any of the three fails, refuse and roll back exactly as before.
# Anything above the bound is a real pressure signal and is still a refusal. It is not to be widened
# further without going back to main, and a refusal under these conditions is the box telling us the
# truth, not a bad roll of the dice to re-run.
# CALIBRATED, NOT CHOSEN. Main's ruling 2026-12-22 09:03 IST: 2048 was a guess made before anything
# had measured what a two-colour flip costs on this box. Attempt 4 measured it - 6,673 pages swapped
# out while MemAvailable held at 262MB (well above the 150MB floor), zero OOM events, 3.5GB of free
# swap. So the eviction was not a pressure signal; it was the kernel paying for the second colour out
# of swap that exists to be used. The bound is now 2.4x the measured cost. This number is calibrated
# from that measurement and is not a free parameter: the next person must not quietly raise it again,
# and the floor, the OOM comparison and the refusal-with-rollback all stay exactly as they are.
#
# NO DEFAULT ANY MORE, AND THE 2048 IN THE OLDER COMMENTS WAS STALE. 16384 is the derived bound (2.4x
# the 6,673 pages attempt 4 measured) and it is what every flip has actually run: the live flip's own
# log line reads "bound 16384 pages", as do the 2026-12-24 and 2026-12-25 flips. The "2048 pages = 8MB"
# in the file header and in this block's condition 1 was a comment that stopped matching the code when
# the bound was recalibrated on 2026-12-22, and it has already misled twice: it went into
# memory-gate-evidence.md on 2026-12-27 as "the swap bound stays 2048", and from there into a plan to
# pass 2048 at the invocation. On 2026-12-27 09:0x the stale comments here were corrected to 16384 and
# the default was removed, so the number is passed in and cannot drift from what the operator read.
# A 2048 bound would not have been conservative: real flips have swapped out 4,434, 7,684 and 9,250
# pages and PASSED, and the swap gate runs AFTER Caddy moves, so a bound below them buys a rollback and
# the 34-76 s API gap rather than safety.
MV_MAX_SWAPOUT_PAGES="${MV_MAX_SWAPOUT_PAGES:-}"
swap_state(){ echo "$(awk '/^pswpout/{print $2}' /proc/vmstat) $(awk '/^SwapFree/{print $2}' /proc/meminfo)"; }
# awk, not grep -c: awk always exits 0, so a zero count cannot masquerade as a failed check.
oom_count(){ sudo dmesg 2>/dev/null | awk '/[Oo]ut of memory|oom-kill|Killed process/{n++} END{print n+0}'; }
take_swap_baseline(){
  SWAP_BASE=$(swap_state); OOM_BASE=$(oom_count)
  say "SWAP GATE: baseline pswpout=$(echo "$SWAP_BASE" | cut -d" " -f1) pages, SwapFree=$(echo "$SWAP_BASE" | cut -d" " -f2)kB, oom events so far=${OOM_BASE}; bound ${MV_MAX_SWAPOUT_PAGES} pages, floor ${MV_MIN_AVAILABLE_MB_AFTER}MB"
}
check_swap_since_baseline(){
  local now o f bo bf d a om rise_kb rise_pages
  now=$(swap_state); o=$(echo "$now" | cut -d" " -f1); f=$(echo "$now" | cut -d" " -f2)
  bo=$(echo "${SWAP_BASE:-0 0}" | cut -d" " -f1); bf=$(echo "${SWAP_BASE:-0 0}" | cut -d" " -f2)
  d=$(( ${o:-0} - ${bo:-0} )); a=$(mem_available_mb); om=$(oom_count)
  if [ "${om:-0}" -gt "${OOM_BASE:-0}" ]; then
    say "SWAP GATE: the OOM killer fired $(( om - ${OOM_BASE:-0} )) time(s) since the baseline (dmesg) - a real pressure signal, refusing"
    return 1
  fi
  if [ "${a:-0}" -lt "${MV_MIN_AVAILABLE_MB_AFTER}" ]; then
    say "SWAP GATE: MemAvailable ${a}MB is below the ${MV_MIN_AVAILABLE_MB_AFTER}MB floor at this checkpoint - refusing"
    return 1
  fi
  if [ "$d" -gt "$MV_MAX_SWAPOUT_PAGES" ]; then
    say "SWAP GATE: $d pages were swapped OUT since the baseline, over the ${MV_MAX_SWAPOUT_PAGES}-page bound - a real pressure signal, refusing"
    return 1
  fi
  # Main's ruling 2026-12-22 09:04 IST: this condition and the pswpout bound above measure ONE
  # quantity - pages leaving RAM for swap - in two different units. A 6MB fall in SwapFree is 1,536
  # pages swapped out, a tenth of the bound calibrated from the attempt-4 measurement, so the old
  # zero-tolerance form here refused a state the bound above had already decided was acceptable. The
  # two are now expressed in the same units against the same number and must never disagree again.
  # Do not reintroduce a separate zero-tolerance copy of this rule.
  rise_kb=$(( ${bf:-0} - ${f:-0} )); [ "$rise_kb" -lt 0 ] && rise_kb=0
  rise_pages=$(( rise_kb / 4 ))
  if [ "$rise_pages" -gt "$MV_MAX_SWAPOUT_PAGES" ]; then
    say "SWAP GATE: swap in use rose by ${rise_kb}kB (${rise_pages} pages), over the ${MV_MAX_SWAPOUT_PAGES}-page bound - refusing"
    return 1
  fi
  SWAP_VERDICT="pswpout delta ${d}/${MV_MAX_SWAPOUT_PAGES} pages (bounded), swap in use rose ${rise_pages}/${MV_MAX_SWAPOUT_PAGES} pages (same quantity, same bound), MemAvailable ${a}MB >= ${MV_MIN_AVAILABLE_MB_AFTER}MB floor, no OOM event (${OOM_BASE} before, ${om} now)"
  say "SWAP GATE: PASS - $SWAP_VERDICT"
  return 0
}

# On a 956MB box another instance or a build is memory the flip does not have, and it would fail
# at exactly the moment headroom is needed. Only the live pair may be resident when a new colour
# starts. Name what is running rather than just refusing.
only_live_pair_resident(){
  local old_b_pid old_f_pid pid cmd others=""
  old_b_pid=$($PM2 pid "$OLD_B" 2>/dev/null | tail -1)
  old_f_pid=$($PM2 pid "$OLD_F" 2>/dev/null | tail -1)
  # The live front's command line is not "node server.js": Next.js renames the process to
  # "next-server (v16.4.6)", so a pattern built from the launcher is blind to the very process
  # this gate exists to catch. Match every shape, and skip this script and its parent, whose own
  # command lines can carry these strings and would otherwise be reported as an intruder.
  for pid in $(pgrep -f "uvicorn backend.main" 2>/dev/null) \
             $(pgrep -f "next-server" 2>/dev/null) \
             $(pgrep -f "node .*server\.js" 2>/dev/null); do
    [ "$pid" = "${old_b_pid:-}" ] && continue
    [ "$pid" = "${old_f_pid:-}" ] && continue
    [ "$pid" = "$$" ] && continue
    [ "$pid" = "${PPID:-0}" ] && continue
    cmd=$(tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | cut -c1-110)
    others="${others}${pid}:${cmd} | "
  done
  if [ -n "$others" ]; then
    say "RESIDENT GATE: something other than the live pair is running: $others"
    return 1
  fi
  say "RESIDENT GATE: only the live pair is resident (front ${old_f_pid:-unknown}, backend ${old_b_pid:-unknown})"
  return 0
}
# <<< preflight-gates

STORE_PATH_USED="not-recorded"
store_proof(){ # $1 = label -> one line: doc_hash, sha256, and the store it read
  # CONTENT IS THE VERDICT, BYTES ARE INFORMATION. A flip that starts a backend against the live
  # store and then aborts must prove the content unchanged before it reports did_not_flip: the
  # 07:33 abort wrote data_db.json with identical content and a moved saved_at, and a byte
  # comparison would have called that a change while a content comparison calls it what it is.
  # doc_hash answers "did the content change"; sha256 answers "did the file change"; the pair is
  # the useful signal, so both are printed and only doc_hash decides.
  local label="$1" st pid doc sha
  st="${STORE_PATH_USED:-}"
  # STORE_PATH_USED carries the literal "not-recorded" until the flip itself sets it, and a
  # non-path there made this helper declare the store unresolvable at the one moment it mattered.
  case "$st" in /*) ;; *) st="" ;; esac
  [ -n "$st" ] && sudo -n test -f "$st" || st=""
  # FOUR SOURCES, in order: the flip's own path, the path cached by the pre call, the old backend's
  # environment, the new backend's environment. The post read must not depend on a process the flip
  # has already stopped - that is exactly what made the completed flip's post proof UNRESOLVED while
  # the pre side resolved. The cache test goes through sudo for the same reason the read does: the
  # state directory is 0700 app-user, so a plain [ -f ] as the deploy user answers no.
  if [ -z "$st" ] && [ -n "${STORE_PATH_CACHED:-}" ] && sudo -n test -f "${STORE_PATH_CACHED}"; then
    st="$STORE_PATH_CACHED"
  fi
  if [ -z "$st" ]; then
    local port pid
    for port in "$OB_PORT" "$NB_PORT"; do
      pid=$(sudo -n ss -lptnH "sport = :$port" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2)
      if [ -n "${pid:-}" ]; then
        st=$(sudo -n sh -c "tr '\0' '\n' < /proc/$pid/environ" 2>/dev/null | sed -n 's/^TSAP_DB_FILE=//p' | head -1)
        [ -n "$st" ] && break
      fi
    done
  fi
  if [ -z "$st" ] || ! sudo -n test -f "$st"; then
    printf '%s doc_hash=UNRESOLVED sha256=UNRESOLVED (no store path could be resolved)\n' "$label"
    return 0
  fi
  STORE_PATH_CACHED="$st"
  doc=$(sudo -n python3 /home/ubuntu/bin/mv-store-count.py --store "$st" 2>/dev/null | sed -n 's/.*doc_hash=//p' | head -1)
  sha=$(sudo -n sha256sum "$st" 2>/dev/null | awk '{print $1}')
  printf '%s doc_hash=%s sha256=%s store=%s\n' "$label" "${doc:-UNREADABLE}" "${sha:-UNREADABLE}" "$st"
}

result(){
  local oc="$1" det="$2" seen="$3" post pre_doc pre_sha post_doc post_sha note=""
  post=$(store_proof post)
  if [ -n "${STORE_PROOF_PRE:-}" ]; then
    pre_doc=$(printf '%s' "$STORE_PROOF_PRE" | sed -n 's/.*doc_hash=\([^ ]*\).*/\1/p')
    pre_sha=$(printf '%s' "$STORE_PROOF_PRE" | sed -n 's/.*sha256=\([^ ]*\).*/\1/p')
    post_doc=$(printf '%s' "$post" | sed -n 's/.*doc_hash=\([^ ]*\).*/\1/p')
    post_sha=$(printf '%s' "$post" | sed -n 's/.*sha256=\([^ ]*\).*/\1/p')
    case "${pre_doc:-}:${post_doc:-}" in
      *UNRESOLVED*|*UNREADABLE*|:*|*:) doc_eq="NOT PROVED (a side could not be read)" ;;
      *) if [ "${pre_doc:-x}" = "${post_doc:-y}" ]; then doc_eq="EQUAL"; else doc_eq="CHANGED"; fi ;;
    esac
    if [ "${pre_sha:-x}" = "${post_sha:-y}" ]; then sha_eq="same bytes"; else sha_eq="file rewritten, content per doc_hash"; fi
    note="; store doc_hash pre=${pre_doc:-?} post=${post_doc:-?} ${doc_eq}; sha256 pre=${pre_sha:-?} post=${post_sha:-?} (${sha_eq})"
    say "store proof [${oc}]: doc_hash pre=${pre_doc:-?} post=${post_doc:-?} ${doc_eq} | sha256 pre=${pre_sha:-?} post=${post_sha:-?} (${sha_eq})"
    if [ "$oc" = "did_not_flip" ] && [ "$doc_eq" = "NOT PROVED (a side could not be read)" ]; then
      oc="did_not_flip_STORE_PROOF_UNAVAILABLE"
      note="$note; the store content was NOT proved unchanged because a side could not be read, so this is NOT reported as a clean did_not_flip"
      say "store proof: refusing to report did_not_flip - the store content could not be read on one side"
    fi
    if [ "$oc" = "did_not_flip" ] && [ "$doc_eq" = "CHANGED" ]; then
      oc="did_not_flip_STORE_CONTENT_CHANGED"
      note="$note; THE STORE CONTENT CHANGED ACROSS THIS ABORT, so this is NOT reported as a clean did_not_flip"
      say "store proof: refusing to report did_not_flip - the store CONTENT moved across this abort"
    fi
  else
    note="; store proof: no pre-start hash was taken, so this record does not claim the store is unchanged"
  fi
  printf '{"outcome":"%s","detail":"%s","buildId_seen":"%s","finished_utc":"%s","store_path":"%s"}\n' "$oc" "$det$note" "$seen" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$STORE_PATH_USED" > "$OUT"
}
bid(){ curl -s -m 5 "http://127.0.0.1:${1}/healthz" 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
wait_bid(){ local port="$1" want="$2" i seen=""; for i in $(seq 1 30); do seen=$(bid "$port"); [ "$seen" = "$want" ] && { echo "$seen"; return 0; }; sleep 2; done; echo "$seen"; return 1; }
pub_bid(){ curl -s -m 8 https://manavivaha.in/healthz 2>/dev/null | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4; }
drift_line(){
  # Three states, never two: agree / drift / NOT MEASURED. Unknown must not borrow
  # either verdict. The release directory is named with the SHORT sha; passing the full
  # 40 characters made the script print usage and exit non-zero, which used to be
  # reported as "BACKEND DRIFT" on a release that was in fact identical to main.
  local short d behind rel out
  short=$(printf "%s" "$SHA" | cut -c1-8)
  rel="/home/ubuntu/manavivaha-back-${short}"
  out="/home/ubuntu/drift-${short}.txt"
  if [ ! -d "$rel" ]; then
    d="drift NOT MEASURED (no release directory $rel)"
  elif bash /home/ubuntu/bin/mv-release-drift.sh "$rel" >"$out" 2>&1; then
    d="backend agrees with main"
  elif grep -q "result:" "$out" 2>/dev/null; then
    d="BACKEND DRIFT, see $out"
  else
    d="drift NOT MEASURED (the drift script could not run; see $out)"
  fi
  # git refuses under dubious ownership as root and prints nothing useful, so ask as the
  # owner of the clone. A failed count is "unknown", not zero.
  behind=$(sudo -u ubuntu git -C /home/ubuntu/shubhalagnam rev-list --count "${SHA}..origin/main" 2>/dev/null)
  [ -n "$behind" ] || behind="unknown"
  DRIFT_TEXT="$d; frontend NOT COMPARED (built artefact, no manifest yet); main is ${behind} commit(s) ahead of live"
  say "drift: $DRIFT_TEXT"
}

MARKER=/home/ubuntu/FLIP-IN-PROGRESS
FLIP_STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
MARKER_MINE=0
write_marker(){
  # A flip stops a port and stops a process, and from outside that looks exactly like a
  # crash: 8032 closing, /api/health 000, a log ending "Shutting down". On 2026-12-21 that
  # reading caused a second backend to be started against the same store while a flip was
  # in progress. This marker is the fact that tells them apart: during a flip, Caddy moving
  # IS the flip, so the phase is recorded rather than inferred.
  printf "{\"pid\":%d,\"started_utc\":\"%s\",\"sha\":\"%s\",\"expects_minutes\":15,\"phase\":\"%s\",\"caddy_moved\":%s}\n" \
    "$$" "$FLIP_STARTED" "$SHA" "$1" "$2" | sudo tee "$MARKER" >/dev/null
  MARKER_MINE=1
  say "flip marker: phase=$1 caddy_moved=$2 sha=$SHA"
}
clear_marker(){ [ "$MARKER_MINE" = "1" ] && sudo rm -f "$MARKER"; return 0; }
trap "clear_marker" EXIT INT TERM

if [ -f "$MARKER" ]; then
  other_pid=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get(\"pid\",0))" "$MARKER" 2>/dev/null || echo 0)
  other_age=$(( $(date +%s) - $(stat -c %Y "$MARKER" 2>/dev/null || date +%s) ))
  if [ "$other_age" -lt 1800 ] && [ "$other_pid" != "$$" ] && sudo kill -0 "$other_pid" 2>/dev/null; then
    say "REFUSED: a flip is already in progress (pid $other_pid, ${other_age}s old)"; exit 3
  fi
  say "stale flip marker from pid $other_pid (${other_age}s old) - taking it over"
fi
say "flip start sha=$SHA new=$NF_PORT/$NB_PORT old=$OF_PORT/$OB_PORT expect=$EXPECT prev=$PREV"
require_safety_inputs || exit 2
if [ "${MV_FLIP_DRY_RUN:-0}" = "1" ]; then
  echo "=== DRY RUN $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
  if dry_run; then echo "DRY RUN PASSED"; exit 0; else echo "DRY RUN FAILED"; exit 1; fi
fi

# ---------------------------------------------------------------------------------------------
# COLD-TREE IDENTITY, asked before anything is started. The manifest check that runs later, after
# the new colour is serving, can only see the files the manifest lists: by then the app has
# written its own route cache into .next/server - measured 2026-12-22, one driven pass over the
# 129 routes added 805 files and three and a half hours of live traffic added 891. So the exact
# question, "is the tree on disk exactly the tree the artefact carried", can only be asked HERE,
# while the tree is cold. That ordering is part of the check, not a comment about it.
# There is deliberately no allowlist: those two numbers are the argument against one, because a
# list derived from a measurement of runtime writes is wrong the moment traffic changes.
# Exit 2 means the check could not see its subject (no tree, no manifest, empty manifest), and a
# check that cannot see its subject must not pass.
COLD_FRONT=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0].get('cwd',''))" "$NF_ECO" 2>/dev/null)
COLD_BACK=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0].get('cwd',''))" "$NB_ECO" 2>/dev/null)
if ! /home/ubuntu/bin/mv-verify-tree.sh --strict "${COLD_FRONT:-/nonexistent-tree}"; then
  say "cold-tree identity: the new front tree is not exactly the tree its artefact carried -> nothing started, Caddy untouched"
  result "did_not_start" "the new front tree is not exactly the tree its artefact carried (an added or a missing file); nothing started, old colour serving, Caddy untouched" ""
  exit 2
fi
if ! /home/ubuntu/bin/mv-verify-tree.sh --backend "${COLD_FRONT:-/nonexistent-tree}" "${COLD_BACK:-/nonexistent-tree}"; then
  say "cold-tree identity: the new backend tree is not exactly the artefact's backend -> nothing started, Caddy untouched"
  result "did_not_start" "the new backend tree is not exactly the backend the artefact carried; nothing started, old colour serving, Caddy untouched" ""
  exit 2
fi
say "cold-tree identity: front tree is exactly its manifest, backend tree is exactly the artefact's backend"

# -- MIGRATION APPLY, before the gate and before anything is started ---------------------------
# The gate below refuses a flip when a migration the release carries is not RECORDED, and
# applying is what records it. So the apply runs FIRST and the gate runs AFTER it, as a
# post-condition that proves the recording happened on the real store rather than a promise in
# a manifest. Check-then-apply deadlocks on the first release that carries a real migration.
#
# It runs HERE, while the tree is cold and the old colour is still serving, so a failure costs
# nothing: nothing started, nothing stopped, Caddy untouched, no public gap.
#
# THE INTERPRETER IS NOT NEGOTIABLE. The apply must use the release's own venv python, read
# from the release's run-api.sh. System python3 CANNOT import enterprise_sql at all: it does
# "from PIL import Image" at module level, so the obvious python3 -c fails on every flip.
# Read the docstring in mv-migrate-apply.py before "simplifying" it back.
#
# THREE LIMITS, stated where the next person will read them:
#   1. SQL migrations only. A member-store JSON migration like 003 keeps its own explicit
#      runner; the manifest exempts the ones that are safe to leave unapplied.
#   2. Additive, not destructive. An unrecorded migration the manifest does not classify
#      additive_safe is REFUSED by name here, because applying DDL while the old colour serves
#      is safe for additive and unsafe for destructive. That refusal is the apply declining its
#      own unsafe case from data we already hold, not a second gate.
#   3. On the first flip that carries a real migration this writes to the member store as part
#      of the flip. That is why the failure path stops rather than continuing.
MV_MIG_STATE_DIR="${MV_MIG_STATE_DIR:-/home/ubuntu/manavivaha-data/state}"
MV_MIG_STORE="${MV_MIG_STORE:-/home/ubuntu/manavivaha-data/state/data_db.json}"
MV_MIG_RECORDS="${MV_MIG_RECORDS:-/var/lib/manavivaha/reports}"
if [ -z "${COLD_BACK:-}" ]; then
  say "migration apply: COLD_BACK is not set at this point, so the release to apply cannot be named -> nothing started, Caddy untouched"
  result "did_not_start" "migration apply refused: COLD_BACK was not set when the apply ran, so the release carrying the migrations could not be named; nothing started, old colour serving, Caddy untouched" ""
  exit 2
fi
if ! python3 /home/ubuntu/bin/mv-migrate-apply.py \
      --release-root "$COLD_BACK" \
      --manifest /home/ubuntu/bin/migrations.manifest.json \
      --state-dir "$MV_MIG_STATE_DIR" --store "$MV_MIG_STORE" \
      --record-dir "$MV_MIG_RECORDS" --release-sha "$SHA"; then
  say "migration apply: a migration was refused or the apply failed -> nothing started, old colour serving, Caddy untouched (record: $MV_MIG_RECORDS/migration-apply-latest.json)"
  result "did_not_start" "migration apply refused or failed: an unrecorded migration the manifest does not classify additive_safe, or an apply that did not record what it ran; nothing started, old colour serving, Caddy untouched; record at $MV_MIG_RECORDS/migration-apply-latest.json" ""
  exit 2
fi
say "migration apply: every migration the release carries is recorded or exempt, and the apply is a no-op when nothing is outstanding"

# -- MIGRATION GATE, before anything is started ----------------------------------------------
# Nothing in this script runs a migration. This checks that every migration the release carries is
# either recorded by the store it applies to, or exempt in deploy/host/migrations.manifest.json with a
# stated reason. It sits HERE, after the cold-tree identity check and before the static preflight,
# so a refusal happens while the old colour is still serving: nothing started, nothing stopped,
# Caddy untouched, no public gap. A gate that ran later could only refuse into a 502.
MV_MIG_STATE_DIR="${MV_MIG_STATE_DIR:-/home/ubuntu/manavivaha-data/state}"
MV_MIG_STORE="${MV_MIG_STORE:-/home/ubuntu/manavivaha-data/state/data_db.json}"
if [ -z "${COLD_BACK:-}" ]; then
  say "migration gate: COLD_BACK is not set at this point, so the release migrations directory cannot be named -> nothing started, Caddy untouched"
  result "did_not_start" "migration gate refused: COLD_BACK was not set when the gate ran, so the directory holding this release migrations could not be named; nothing started, old colour serving, Caddy untouched" ""
  exit 2
fi
MV_MIG_RECORDS="${MV_MIG_RECORDS:-/var/lib/manavivaha/reports}"
if ! python3 /home/ubuntu/bin/mv-migration-gate.py \
      --migrations-dir "$COLD_BACK/backend/migrations" \
      --manifest /home/ubuntu/bin/migrations.manifest.json \
      --state-dir "$MV_MIG_STATE_DIR" --store "$MV_MIG_STORE" \
      --record-dir "$MV_MIG_RECORDS" --release-sha "$SHA"; then
  say "migration gate: a migration in this release is not recorded by its store and is not exempt -> nothing started, old colour serving, Caddy untouched (record: $MV_MIG_RECORDS/migration-gate-latest.json)"
  result "did_not_start" "migration gate refused: a migration in the release is not recorded by the store it applies to, and carries no exemption reason; nothing started, old colour serving, Caddy untouched; record at $MV_MIG_RECORDS/migration-gate-latest.json" ""
  exit 2
fi
say "migration gate: every migration in the release is recorded by its store or exempt with a reason"

# Static preflight: nothing is started and Caddy is not touched until these facts hold.
if ! bash /home/ubuntu/bin/mv-preflight-flip.sh static "$NF_ECO" "$NB_ECO" "$NF_PORT" "$NB_PORT" "$OLD_F" "$OLD_B"; then
  result "did_not_flip" "static preflight refused; nothing started, old colour serving, Caddy untouched" ""
  say "ABORT static preflight"; exit 2
fi
for f in "$NF_ECO" "$NB_ECO" "$RF_ECO" "$RB_ECO"; do
  [ -f "$f" ] || { result "did_not_start" "missing $f" ""; say "ABORT missing $f"; exit 2; }
done
[ "$(bid "$OF_PORT")" = "$PREV" ] || say "WARN old colour on $OF_PORT does not report $PREV"

# Both gates run BEFORE a new colour is started, and the memory gate runs again before the old
# backend is stopped - the second check is the one that matters, because by then the new pair is
# resident and the old colour is still serving.
if ! wait_for_memory before-start; then
  result "did_not_flip" "MemAvailable stayed below ${MV_MIN_AVAILABLE_MB}MB for ${MV_MEM_WAIT_S}s; nothing started, old colour serving, Caddy untouched" ""
  say "ABORT memory gate"; exit 2
fi
if ! only_live_pair_resident; then
  result "did_not_flip" "another instance or a build is resident beside the live pair; nothing started, old colour serving, Caddy untouched (named in the log)" ""
  say "ABORT resident gate"; exit 2
fi
take_swap_baseline

STORE_PROOF_PRE=$(store_proof pre)
say "store proof: nothing has started yet; ${STORE_PROOF_PRE}"
write_marker starting false
NF_APP=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO")
NB_APP=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO")
# >>> start-new-colour: staggered on purpose
# The backend's boot peak is ~117MB and the front's ~178MB. Started in the same breath they
# coincide, and the moment when four processes are resident is the tightest the box gets. The
# front's BACKEND_URL comes from its own eco, so nothing requires it to start first; waiting for
# the backend's own port pays its peak before the front's begins, which removes about 178MB from
# that moment for ~7 seconds of off-traffic time. If the backend never answers, the front is never
# started and nothing else has moved.
NB_READY_S=0
start_new_colour(){
  local i code
  say "starting the new backend on $NB_PORT alone, so its boot peak is paid before the front's"
  $PM2 start "$NB_ECO" >/dev/null 2>&1
  for i in $(seq 1 30); do
    code=$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NB_PORT}/api/health" 2>/dev/null || echo 000)
    case "$code" in 200) NB_READY_S=$((i * 2)); break ;; esac
    sleep 2
  done
  if [ "${NB_READY_S:-0}" = "0" ]; then
    say "the new backend did NOT answer on $NB_PORT within 60s; the new front was never started and the old colour is untouched"
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    return 1
  fi
  # A LISTENING BACKEND IS NOT A BACKEND THAT ANSWERS THE READ THE PRERENDER MAKES.
  # Measured on dd05420d: the front began serving at 03:35:14 and the new backend answered
  # /api/health at 03:35:09. The first /safety prerender landed in that gap, its read timed out at
  # 800ms, and the page baked an empty select - one option list with zero entries in 104KB of HTML
  # - and sat wrong for 9h45m because ISR only re-renders on the first request after expiry.
  # /api/health is not that read: it answers before the store, the queues and the community
  # snapshot are warm. So the front does not start until the real read answers INSIDE the page's
  # own budget, and a backend that never manages it fails the flip instead of baking a bad page.
  # Every prerender read, not just /safety's: readiness_reads() above carries the list, the budgets
  # and what is deliberately not covered. A refusal here deletes the new colour and returns before
  # the front is started, so nothing has served and the old colour is untouched.
  if ! probe_real_reads "http://127.0.0.1:${NB_PORT}"; then
    say "the new front was never started and the old colour is untouched"
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    return 2
  fi
  say "all readiness reads answered inside their page budgets after ${NB_READY_S}s; now starting the new frontend on $NF_PORT"
  $PM2 start "$NF_ECO" >/dev/null 2>&1
  return 0
}
# <<< start-new-colour
# >>> admin-key identity: a rotated-out key must not reach the new colour
# The per-release launcher sources its own run-api.env AFTER pm2 sets the eco environment, so the
# FILE wins. That is why a rotation takes effect on a restart - and why a new release directory
# carrying an old env file comes up with a dead ADMIN_KEY, fails the store-reload check, and reads
# as a store problem that has nothing to do with the store. On 2026-12-23 the live key was rotated
# and 53 eco files still carried the old one, so this is not hypothetical.
# Compared by sha256 of the VALUE: never the value itself, never the file (other keys in the file
# change for their own reasons). Unreadable refuses too - a guard that cannot see its subject must
# not be indistinguishable from one that saw no problem.
# BOTH READS GO THROUGH PRIVILEGE, and the reason is the whole point: the release env file is
# 0600 app-user and /proc/<pid>/environ is 0400 of the process owner, so the deploy user gets
# Permission denied for both. That empty answer used to be indistinguishable from "there is no
# key", and the guard refused a key that was present and identical on both sides. Each helper now
# also records WHY it got nothing, per side, so the message can tell a denial from an absence.
admin_key_sha_of_file(){ # <env file> -> sha256 of the ADMIN_KEY value; sets ADMIN_KEY_WHY_FILE
  local f="$1" tmp rc out
  ADMIN_KEY_WHY_FILE=""
  tmp=$(mktemp) || { ADMIN_KEY_WHY_FILE="cannot create a temp file"; return 0; }
  sudo -n cat "$f" >"$tmp" 2>/dev/null
  rc=$?
  if [ "$rc" -ne 0 ]; then
    if sudo -n test -e "$f"; then ADMIN_KEY_WHY_FILE="Permission denied reading $f"
    else ADMIN_KEY_WHY_FILE="not found: $f"; fi
    rm -f "$tmp"; return 0
  fi
  out=$(python3 - "$tmp" <<'PYEOF'
import hashlib, sys
for line in open(sys.argv[1], errors="replace"):
    t = line.strip()
    for p in ("export ADMIN_KEY=", "ADMIN_KEY="):
        if t.startswith(p):
            print(hashlib.sha256(t[len(p):].encode()).hexdigest())
            raise SystemExit(0)
PYEOF
)
  rm -f "$tmp"
  if [ -n "${out:-}" ]; then printf '%s\n' "$out"
  else ADMIN_KEY_WHY_FILE="no ADMIN_KEY line in $f"; fi
}
admin_key_sha_of_pid(){ # <pid> -> sha256 of that process's ADMIN_KEY; sets ADMIN_KEY_WHY_PID
  local pid="$1" tmp rc out
  ADMIN_KEY_WHY_PID=""
  if [ ! -d "/proc/$pid" ]; then ADMIN_KEY_WHY_PID="not found: no process $pid"; return 0; fi
  tmp=$(mktemp) || { ADMIN_KEY_WHY_PID="cannot create a temp file"; return 0; }
  sudo -n cat "/proc/$pid/environ" >"$tmp" 2>/dev/null
  rc=$?
  if [ "$rc" -ne 0 ]; then
    ADMIN_KEY_WHY_PID="Permission denied reading /proc/$pid/environ"
    rm -f "$tmp"; return 0
  fi
  out=$(python3 - "$tmp" <<'PYEOF'
import hashlib, sys
raw = open(sys.argv[1], "rb").read()
for item in raw.split(b"\0"):
    if item.startswith(b"ADMIN_KEY="):
        print(hashlib.sha256(item.split(b"=", 1)[1]).hexdigest())
        raise SystemExit(0)
PYEOF
)
  rm -f "$tmp"
  if [ -n "${out:-}" ]; then printf '%s\n' "$out"
  else ADMIN_KEY_WHY_PID="no ADMIN_KEY variable in /proc/$pid/environ"; fi
}
admin_key_guard(){
  local new_env="$COLD_BACK/run-api.env" live_pid live_sha new_sha
  live_pid=$(pgrep -u manavivaha -f "port ${OB_PORT}" 2>/dev/null | head -1)
  if [ -z "${live_pid:-}" ]; then
    say "ADMIN_KEY GUARD FAIL: no live backend process found on port ${OB_PORT}, so the live admin key cannot be read; refusing rather than comparing against nothing"
    result "did_not_start" "the admin-key guard could not read the live backend's ADMIN_KEY (no process on ${OB_PORT}); nothing started" ""
    return 2
  fi
  live_sha=$(admin_key_sha_of_pid "$live_pid")
  new_sha=$(admin_key_sha_of_file "$new_env")
  if [ -z "${live_sha:-}" ] || [ -z "${new_sha:-}" ]; then
    say "ADMIN_KEY GUARD FAIL: could not read a key to compare. live pid $live_pid: ${ADMIN_KEY_WHY_PID:-no key and no reason recorded}; new env $new_env: ${ADMIN_KEY_WHY_FILE:-no key and no reason recorded}. A permission denial and a missing key are different faults and are named as such here; refusing"
    result "did_not_start" "the admin-key guard could not read an ADMIN_KEY from the live process or from $new_env; nothing started" ""
    return 2
  fi
  if [ "$live_sha" != "$new_sha" ]; then
    say "ADMIN_KEY GUARD FAIL: the new release carries a DIFFERENT admin key from the live one (live ${live_sha:0:12}.. new ${new_sha:0:12}..); the new colour would come up with a rotated-out key and fail a store-reload check for a reason that has nothing to do with the store"
    result "did_not_start" "admin key mismatch between the live process and $new_env; nothing started, old colour serving" ""
    return 2
  fi
  say "admin-key guard ok: $new_env carries the live key (sha256 ${new_sha:0:12}.. live ${live_sha:0:12}.. both read through privilege)"
  return 0
}
# <<< admin-key identity

if ! admin_key_guard; then
  say "ABORT admin-key guard"; exit 2
fi
if ! start_new_colour; then
  rc=$?
  if [ "$rc" = "2" ]; then
    result "did_not_flip" "the new backend answered /api/health on $NB_PORT but a read the prerender makes did not answer with a non-empty body inside its page budget (see the READINESS READ FAILED line above for which); the new front was never started, so no page was baked empty, the old colour is serving, Caddy untouched" ""
  else
    result "did_not_flip" "the new backend never answered on $NB_PORT; the new front was never started, the old colour is serving, Caddy untouched" ""
  fi
  say "ABORT staggered start"; exit 1
fi
if seen=$(wait_bid "$NF_PORT" "$EXPECT"); then
  say "new front serves $seen on $NF_PORT"
  # Post-start preflight: the new backend's OWN port, the front's BACKEND_URL port, and the
  # new backend's pm2 record. The public path is never evidence about the new colour here.
  # The backend boots slower than the front: it loads the store, hardening and the queues, so
  # its port answers some seconds after the front serves. Wait for it, bounded, instead of
  # asking the preflight a question that cannot be answered yet. This only decides WHEN to ask;
  # the preflight still judges what the port says and fails closed.
  nb_waited=0
  for i in $(seq 1 30); do
    c=$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NB_PORT}/api/health" 2>/dev/null || echo 000)
    case "$c" in 200) nb_waited=$((i*2)); break ;; esac
    sleep 2
  done
  say "new backend on $NB_PORT answered after ${nb_waited}s of waiting"
  if ! bash /home/ubuntu/bin/mv-preflight-flip.sh post-start "$NF_APP" "$NB_APP" "$NF_PORT" "$NB_PORT" "$EXPECT"; then
    say "post-start preflight refused -> nothing flipped, old colour untouched"
    $PM2 delete "$NF_APP" >/dev/null 2>&1
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    result "did_not_flip" "post-start preflight refused; old colour left running, Caddy untouched" "$seen"
    exit 1
  fi
  # A route that exercises a server-side backend fetch, twice. /healthz alone passed during
  # both windows on 2026-12-20 where a real route was failing.
  route_ok=0
  for i in 1 2; do
    # X-MV-Flip-Probe marks a request as ours rather than a member's. The boot-only store reload
    # refuses once a member request has been served, and these probes are not member traffic.
    c=$(curl -s -m 8 -H 'X-MV-Flip-Probe: 1' -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NF_PORT}/castes/kapu-bride" 2>/dev/null)
    [ "$c" = "200" ] && route_ok=$((route_ok+1))
    sleep 1
  done
  if [ "$route_ok" -lt 2 ]; then
    say "a caste hub on the new colour answered 200 only $route_ok/2 times -> refusing to flip"
    $PM2 delete "$NF_APP" >/dev/null 2>&1
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    result "did_not_flip" "new colour served the build but a backend-reading route failed ($route_ok/2); old colour untouched, Caddy untouched" "$seen"
    exit 1
  fi
  # The front's interpreter is a hand-written line in the eco file, and nothing else checks it.
  # If it is ever written as bare `node` or taken from PATH, the front comes up on node 20 while
  # the build, the artefact and healthz all stay green - the failure mode with no red light.
  # Check the running process, not the config.
  NF_PID=$($PM2 pid "$NF_APP" 2>/dev/null | tail -1)
  NF_EXE=$(sudo readlink "/proc/${NF_PID}/exe" 2>/dev/null)
  if [ "$NF_EXE" != "/opt/node22/bin/node" ]; then
    say "front interpreter is '${NF_EXE:-unknown}' (expected /opt/node22/bin/node) -> refusing to flip"
    $PM2 delete "$NF_APP" >/dev/null 2>&1
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    result "did_not_flip" "front came up on interpreter '${NF_EXE:-unknown}' not /opt/node22/bin/node; old colour untouched, Caddy untouched" "$seen"
    exit 1
  fi
  say "front interpreter proved: /opt/node22/bin/node (pid $NF_PID)"

  # STORE READ 1 OF 2, BEFORE ANYTHING IS TOUCHED. /healthz returns only status, buildId and
  # release and never touches the store, so a release whose data is unreachable would report ok.
  # Read the store the OLD backend is configured to use. An unreadable count is a refusal, not a
  # pass. Refusing here changes nothing: Caddy is untouched and the old colour is still serving.
  store_file_of(){ local pid="$1"; [ -n "$pid" ] && sudo sh -c "tr '\0' '\n' < /proc/$pid/environ" 2>/dev/null | sed -n 's/^TSAP_DB_FILE=//p' | head -1; }
  OB_PID=$(sudo ss -lptnH "sport = :$OB_PORT" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2)
  NB_PID=$(sudo ss -lptnH "sport = :$NB_PORT" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2)
  OB_STORE=$(store_file_of "$OB_PID"); NB_STORE=$(store_file_of "$NB_PID")
  sudo mkdir -p /var/lib/manavivaha
  STORE_PRE="/var/lib/manavivaha/flip-${SHA:0:8}-store-pre.txt"
  STORE_POST="/var/lib/manavivaha/flip-${SHA:0:8}-store-post.txt"
  if [ -z "$OB_STORE" ] || ! priv "python3 /home/ubuntu/bin/mv-store-count.py --store '$OB_STORE' > '$STORE_PRE' 2>/dev/null"; then
    say "STORE READ 1 FAILED: cannot read the store the old backend on $OB_PORT uses (file '${OB_STORE:-unknown}') -> refusing to flip"
    $PM2 delete "$NF_APP" >/dev/null 2>&1
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    result "did_not_flip" "store read 1 failed: old backend on $OB_PORT has no readable TSAP_DB_FILE ('${OB_STORE:-none}'); old colour untouched, Caddy untouched" "$seen"
    exit 1
  fi
  if [ -z "$(store_records "$STORE_PRE")" ]; then
    say "STORE READ 1 EMPTY: $STORE_PRE carries no records= line, so the post-finish comparison would compare nothing to nothing -> refusing to flip"
    $PM2 delete "$NF_APP" >/dev/null 2>&1
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    result "did_not_flip" "store read 1 wrote no records= line to $STORE_PRE (the snapshot exists but reads back empty); the post-finish comparison would be vacuous; old colour untouched, Caddy untouched" "$seen"
    exit 1
  fi
  say "store read 1 (old backend $OB_PORT, ${OB_STORE}): $(store_records "$STORE_PRE")"
  # A SNAPSHOT OF THE STORE ITSELF, not of its counts. The post-finish check proves the store
  # afterwards is a SUPERSET of this: every record present here still present and unchanged.
  # Counts and saved_at are the wrong instrument - the shutdown flush restamps saved_at, so a
  # clobbered store always looks newest, and a reverted field never moves a count.
  PRE_JSON="${STORE_PRE%.txt}.json"
  if ! sudo cp "$OB_STORE" "$PRE_JSON" 2>/dev/null; then
    say "STORE SNAPSHOT FAILED: could not copy $OB_STORE to $PRE_JSON -> refusing to flip"
    $PM2 delete "$NF_APP" >/dev/null 2>&1
    $PM2 delete "$NB_APP" >/dev/null 2>&1
    result "did_not_flip" "could not snapshot the store for the post-finish comparison; old colour untouched, Caddy untouched" ""
    exit 1
  fi
  sudo chmod 600 "$PRE_JSON"
  say "store snapshot for the post-finish comparison: $PRE_JSON"

# ---------------------------------------------------------------------------------------------
# REORDERED SEQUENCE, 2026-12-22. The old backend is stopped BEFORE Caddy moves, and the new
# colour is then made to load the store from disk AFTER that final flush - through the boot-only
# reload route when it exists, by restarting the backend when it does not. MV_STORE_PATH picks.
#
# Why: the shutdown flush is unconditional (DBSTORE.save(force=True) -> _write_atomic), and the
# old colour's in-memory snapshot is older than anything the new colour wrote. Stopping it after
# Caddy moved therefore overwrote member edits with older data, and it restamped saved_at while
# doing it, so a timestamp check called it clean. Measured on copies: a member's field reverted,
# saved_at seven seconds NEWER, every count unchanged.
#
# The price, stated rather than hidden: API routes answer 502 for the few seconds between the
# old backend stopping and the Caddy reload. Data loss outranks a short 502.
idle_checks(){
  local tag="$1" c
  c=$(curl -s -m 5 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NB_PORT}/api/health" 2>/dev/null || echo 000)
  case "$c" in 200) ;; *) say "IDLE CHECK FAIL [$tag]: new backend /api/health on $NB_PORT -> $c"; return 1 ;; esac
  c=$(curl -s -m 8 -H 'X-MV-Flip-Probe: 1' -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NF_PORT}/castes/kapu-bride" 2>/dev/null || echo 000)
  [ "$c" = "200" ] || { say "IDLE CHECK FAIL [$tag]: a backend-reading route on $NF_PORT -> $c"; return 1; }
  c=$(curl -s -m 8 -H 'X-MV-Flip-Probe: 1' -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NF_PORT}/matches" 2>/dev/null || echo 000)
  [ "$c" = "200" ] || { say "IDLE CHECK FAIL [$tag]: /matches on $NF_PORT -> $c"; return 1; }
  say "IDLE CHECKS OK [$tag]: backend api 2xx on $NB_PORT, caste route 200 and /matches 200 on $NF_PORT"
  return 0
}
if ! idle_checks before-stop; then
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  result "did_not_flip" "the new colour did not answer on its idle ports before anything stopped; old colour untouched, Caddy untouched" "$seen"
  exit 1
fi
if ! mem_after_ok || ! check_swap_since_baseline; then
  say "the new colour is up but one of the four conditions failed (see the SWAP GATE line above, which names the condition that failed: the calibrated swap-out bound, the 150MB floor, the OOM comparison, or swap in use rising) -> NOT stopping the old backend, removing the new colour"
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  result "did_not_flip" "with the new colour up, MemAvailable or swap failed the pre-flight (MemAvailable must stay >= ${MV_MIN_AVAILABLE_MB_AFTER}MB, no swap-out, swap in use not rising); old backend left serving, new colour removed, Caddy untouched" "$seen"
  exit 1
fi
# ---------------------------------------------------------------------------------------------
# ROUTE TEXT CAPTURE, AGAINST THE OLD COLOUR, WHILE IT IS STILL WHOLE.
#
# WHY HERE, AND NOT "JUST BEFORE THE CADDY MOVE". The capture has to be of the OLD site as a reader
# sees it, which means the old front AND the old backend both alive. The old backend is stopped a few
# lines below the page gate, so a capture taken when the Caddy move is imminent would render the old
# colour's pages against a dead backend and record errors instead of the old site.
#
# WHY IT IS IN THE SCRIPT AT ALL. On 2026-12-25 the comparison had not run since 2026-12-24 08:46:
# two releases went live with no text comparison at all, because the step lived in a person. A guard
# that lives in a person works exactly as long as that person remembers, and it cannot fail closed.
say "route capture: reading the OLD colour's visible text on $OF_PORT for $PREV, before anything stops"
if ! CAPTURE_DIR="$ROUTE_CAPTURE_DIR" bash /home/ubuntu/bin/mv-capture-routes.sh capture "http://127.0.0.1:$OF_PORT" "$PREV" $ROUTE_SET; then
  refuse_route_capture_prestop "$seen"
fi

# ---------------------------------------------------------------------------------------------
# TREE INTEGRITY AND THE PAGE GATE, BEFORE THE OLD BACKEND IS STOPPED.
#
# WHY HERE AND NOT AFTER THE START. Both checks read the NEW colour on its own port and touch
# nothing on the old one, so neither needs the old backend to be dead. Running them after the stop
# put a 26-second gate (measured 2026-12-24) between the old backend's death and the Caddy move, and
# if that gate refused, the site was already broken: old colour live, its backend gone, Caddy not yet
# moved. Before the stop, a refusal is a clean abort with the old colour fully serving. The placement
# is part of the guard, not an optimisation.
#
# THE ORDER THAT MUST NOT CHANGE, and it is not the same for both checks. mv-verify-tree.sh --strict
# is exact set equality against the tree as unpacked, and ONE driven pass over the routes adds files
# to .next/server (measured: 805 on 2026-12-22). The page gate IS such a pass. So the strict check
# runs BEFORE anything drives a route and must never be moved after the gate - it would then fail on
# the gate's own output and read as a corrupted tree. The post-start manifest check is NON-STRICT
# (sha256sum -c over the listed files) and tolerates those extra files, so the two are not
# interchangeable even though both are "the tree matches its manifest".
#
# WHAT THE GATE CANNOT SEE HERE: the new backend holds the store as it was at BOOT, before the old
# colour's flush and before the reload below. A page that rendered a COUNT from the store would be
# checked against data about to be replaced. The gate's assertions are structural - no <title>, no
# <h1>, a <select> with zero <option> - and a one-flush difference cannot move any of them. Anyone
# adding a data assertion to the gate has to know it runs against a pre-flush snapshot.
# ---------------------------------------------------------------------------------------------
# TREE INTEGRITY. The tree this flip is about to start was verified against MANIFEST.sha256 when it
# was unpacked, and not since. On 2026-12-22 that gap was thirty minutes (unpack check 09:31:42Z,
# flip 10:01:28Z), and nothing else in this script looks at the tree's contents - only at the
# buildId it serves - so a file edited in place in that window would have flipped clean. The check
# is the same sha256sum -c over the manifest the tarball carried that build-release.sh runs, so
# there is one definition of "the tree is the tree", and it refuses before Caddy moves.
# The backend tree carries no MANIFEST.sha256, so this covers the front tree only; that limit is
# named here rather than left to be discovered.
NEW_FRONT_TREE=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0].get('cwd',''))" "$NF_ECO" 2>/dev/null)
if ! /home/ubuntu/bin/mv-verify-tree.sh "${NEW_FRONT_TREE:-/nonexistent-tree}"; then
  # NOTHING HAS BEEN STOPPED AT THIS POINT, so the pre-stop refusal is the right one: it deletes the
  # new colour, asserts the old backend still answers, and says in the log that the abort happened
  # before anything was stopped. The post-stop refuse_tree_integrity restores the old backend from
  # its eco, which here would start a second one against a port that already has one.
  refuse_tree_integrity_prestop "$seen"
fi

# ---------------------------------------------------------------------------------------------
# POST-FLIP PAGE GATE. Every prerendered route is requested ONCE on the new front's own port, and
# the FIRST response body is asserted, before Caddy moves. Requesting a stale ISR route triggers a
# background re-render, so a second request would heal the very defect being looked for: this pass
# never retries a route. A page that baked an empty state (no <title>, no <h1>, or a <select> with
# zero <option>) aborts the flip while the old colour is still serving, which it can now do because
# this pass runs BEFORE the old backend is stopped. The loading WORD is NOT a
# rule: on 2026-12-22 it matched 21 healthy pages whose policy prose contains it. The pass itself is
# committed in the repo at deploy/host/mv-postflip-pages.py; the copy here is the one that runs.
NEW_FRONT=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0].get('cwd',''))" "$NF_ECO" 2>/dev/null)
if [ -z "$NEW_FRONT" ] || [ ! -d "$NEW_FRONT/.next" ]; then
  refuse_page_gate_no_next_prestop "$seen" "$NEW_FRONT"
fi
if ! python3 /home/ubuntu/bin/mv-postflip-pages.py --base "http://127.0.0.1:$NF_PORT" --next-dir "$NEW_FRONT/.next"; then
  refuse_page_gate_red_prestop "$seen"
fi
say "postflip page gate: every prerendered route first response was clean"

# ---------------------------------------------------------------------------------------------
# ROUTE TEXT COMPARE AND THE PRICES CHECK, BEFORE THE OLD BACKEND IS STOPPED.
#
# The capture above is the OLD colour; this reads the NEW colour on its own port and compares what a
# reader sees. A route that changed without being declared in
# $ROUTE_CAPTURE_DIR/expectations-<new build>.txt fails the flip HERE, while the old colour is still
# fully serving, so the abort costs nothing.
#
# /pricing IS DECLARED AND STILL CHECKED. Its plan block re-renders with live counts - 130,567 bytes
# at capture and 130,390 ten minutes later on the SAME colour on 2026-12-21 - so text equality can
# never pass there. It is declared in the expectations file with that reason and given a check of its
# own instead of a silent exclusion: 200, real visible text, and a price marker still present. An
# exclusion with no check of its own is the hole this guard would otherwise leave.
say "route compare: the NEW colour's visible text against the capture for $PREV (expectations: $ROUTE_EXPECT_FILE)"
if ! CAPTURE_DIR="$ROUTE_CAPTURE_DIR" EXPECT_FILE="$ROUTE_EXPECT_FILE" bash /home/ubuntu/bin/mv-capture-routes.sh compare "http://127.0.0.1:$NF_PORT" "$PREV" $ROUTE_SET; then
  refuse_route_compare_prestop "$seen"
fi
say "prices check: $PRICE_ROUTES must still render with prices"
if ! bash /home/ubuntu/bin/mv-capture-routes.sh prices "http://127.0.0.1:$NF_PORT" $PRICE_ROUTES; then
  refuse_route_compare_prestop "$seen"
fi
say "route comparison: no undeclared visible-text change on any captured route, and the price pages still carry prices"

write_marker stopping-old-backend false
OLD_B_PID=$(sudo ss -lptnH "sport = :$OB_PORT" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2)
say "stopping the OLD backend $OLD_B (pid ${OLD_B_PID:-unknown}) BEFORE the Caddy move, so its flush lands while the new colour is still off-traffic"
$PM2 delete "$OLD_B" >/dev/null 2>&1
waited=0
for i in $(seq 1 15); do
  if [ -z "${OLD_B_PID:-}" ] || ! sudo kill -0 "$OLD_B_PID" 2>/dev/null; then break; fi
  sleep 1; waited=$((waited+1))
done
if [ -n "${OLD_B_PID:-}" ] && sudo kill -0 "$OLD_B_PID" 2>/dev/null; then
  say "OLD BACKEND PID $OLD_B_PID still alive after ${waited}s -> refusing to move Caddy"
  $PM2 delete "$NF_APP" >/dev/null 2>&1; $PM2 delete "$NB_APP" >/dev/null 2>&1
  result "did_not_flip" "the old backend did not exit after being stopped; Caddy untouched, new colour stopped, old frontend still serving" "$seen"
  exit 1
fi
# >>> store-path block: how the new colour is made to see the old colour's final flush
OLD_B_EXIT_EPOCH=$(date +%s)
say "old backend exited after ${waited}s; its flush has landed"
# restart: kill and start the new backend so it re-reads the store. Measured cost on this box is a
#          backend cold start, 34 to 76 seconds, and every one of those seconds is a 502 on the API
#          path because the old backend is already stopped. Kept working on purpose: a fallback
#          nobody exercises is not a fallback.
# reload:  POST the boot-only store reload on the new backend. It re-reads the store and rebinds
#          the in-memory collections, milliseconds rather than a boot. It refuses once a member
#          request has been served, which is why our probes carry X-MV-Flip-Probe.
# MV_STORE_PATH=auto (default) tries the route and falls back to the restart; reload requires the
# route and stops the flip if it is unavailable; restart never calls it.
STORE_PATH="${MV_STORE_PATH:-auto}"
RELOAD_WHY=""
GAP_MS=0
OLD_RESTORED="not attempted"
say "store path policy: $STORE_PATH"

admin_key_of(){ local pid="$1"; [ -n "$pid" ] && sudo sh -c "tr '\0' '\n' < /proc/$pid/environ" 2>/dev/null | sed -n 's/^ADMIN_KEY=//p' | head -1; }

# 0 when the reload happened, 1 when the route refused or was absent (RELOAD_WHY says why).
reload_route(){
  RELOAD_WHY=""
  local nb_pid key cfg code body bodytext
  nb_pid=$($PM2 pid "$NB_APP" 2>/dev/null | tail -1)
  key=$(admin_key_of "$nb_pid")
  if [ -z "${key:-}" ]; then RELOAD_WHY="no ADMIN_KEY in the new backend's environment (pid ${nb_pid:-unknown})"; return 1; fi
  # The key goes in a 600 config file rather than on the command line, so it never appears in ps.
  cfg=$(mktemp /tmp/mv-reload.XXXXXX); chmod 600 "$cfg"
  printf 'header = "x-admin-key: %s"\nheader = "X-MV-Flip-Probe: 1"\n' "$key" > "$cfg"
  body=$(curl -s -m 20 -K "$cfg" -X POST -w '\n%{http_code}' "http://127.0.0.1:${NB_PORT}/api/admin/store/reload" 2>/dev/null)
  rm -f "$cfg"
  code=$(printf '%s' "$body" | tail -1)
  bodytext=$(printf '%s' "$body" | sed '$d')
  if [ "$code" != "200" ]; then RELOAD_WHY="route answered ${code:-none}: $(printf '%s' "$bodytext" | head -c 300)"; return 1; fi
  # The route reports the store it read. A file stamped before the old backend exited did not
  # include its flush - but that is a WARNING, not a failure: a skipped or failed flush
  # legitimately leaves an older stamp, and the superset compare below is what fails a flip that
  # actually lost a write. A clobbered store is the newest-looking file, which is exactly why the
  # timestamp cannot be the verdict here either.
  local stamp
  stamp=$(printf '%s' "$bodytext" | python3 -c 'import json,sys
try: d=json.load(sys.stdin)
except Exception: print(""); raise SystemExit
v=d.get("file_mtime", d.get("mtime"))
print("" if v is None else v)' 2>/dev/null)
  if [ -n "${stamp:-}" ]; then
    if python3 -c "import sys; sys.exit(0 if float(sys.argv[1]) >= float(sys.argv[2]) - 2 else 1)" "$stamp" "$OLD_B_EXIT_EPOCH" 2>/dev/null; then
      # The test above allows the store stamp to be up to 2 seconds EARLIER than the exit, because a
      # flush and a clock read are not the same instant. The old sentence claimed "at or after" and
      # printed itself on a stamp 0.77s BEFORE the exit: a claim its own numbers refuted. Print the
      # comparison and the tolerance rather than an assertion the reader has to check by hand.
      say "reload read a store stamped ${stamp} against the old backend's exit ${OLD_B_EXIT_EPOCH}: $(python3 -c "import sys;a,b=float(sys.argv[1]),float(sys.argv[2]);print(('%.2fs AFTER the exit' % (a-b)) if a>=b else ('%.2fs BEFORE the exit, inside the 2s tolerance' % (b-a)))" "$stamp" "$OLD_B_EXIT_EPOCH" 2>/dev/null || echo 'comparison unavailable')"
    else
      say "WARN reload read a store stamped ${stamp}, BEFORE the old backend exited (${OLD_B_EXIT_EPOCH}); expected only if its flush was skipped, and the superset compare decides whether a write was lost"
    fi
  else
    say "WARN the reload route reported no file mtime; the superset compare is the only evidence about the flush"
  fi
  return 0
}

wait_new_backend(){ local i c; for i in $(seq 1 30); do
    c=$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${NB_PORT}/api/health" 2>/dev/null || echo 000)
    case "$c" in 200) echo $((i*2)); return 0 ;; esac
    sleep 2
  done; echo 0; return 1; }

restart_path(){
  say "restarting the NEW backend so it loads the store from disk (it booted before that flush)"
  local t0 t1 nb2
  t0=$(date +%s%3N)
  $PM2 restart "$NB_APP" >/dev/null 2>&1
  nb2=$(wait_new_backend)
  t1=$(date +%s%3N)
  GAP_MS=$((t1 - t0))
  STORE_PATH_USED="restart"
  # wait_new_backend echoes 0 when it gave up. Printing "answered after 0s" on that path is how
  # the 21:52 log came to say a backend that never answered had answered in zero seconds: the
  # counter was only set on success, so its default read as a measurement. Say which happened.
  if [ "${nb2:-0}" = "0" ]; then
    say "the new backend did NOT answer on $NB_PORT within 60s of the restart (${GAP_MS}ms spent); the after-reload idle check below decides what happens next"
    return 1
  fi
  say "new backend answered on $NB_PORT after ${nb2}s following the restart (API gap ${GAP_MS}ms, the old backend is already stopped)"
  return 0
}

reload_path(){
  local t0 t1
  t0=$(date +%s%3N)
  if reload_route; then
    t1=$(date +%s%3N); GAP_MS=$((t1 - t0)); STORE_PATH_USED="reload"
    # TWO DIFFERENT QUANTITIES, LABELLED APART ON PURPOSE. This is the round-trip of the POST to
    # /api/admin/store/reload on the NEW backend, which can only be issued once that backend already
    # answers on $NB_PORT - so the public gap has closed before this timer starts. It used to be
    # printed as "the API gap", and on every reload-path flip that understated the gap by an order of
    # magnitude: 1,074ms reported against 30,000ms real on 2026-12-24. The public API gap is measured
    # from OLD_B_EXIT_EPOCH to the first public 200 and printed after the Caddy move. Do not collapse
    # them back into one field: the restart path's GAP_MS really is stop-to-answer, which is how one
    # field came to mean two things.
    say "store path cost: ${GAP_MS}ms (reload route round-trip on $NB_PORT; NOT the public API gap)"
    say "store path t0_epoch=$((t0/1000)) t1_epoch=$((t1/1000)) (${t0}ms ${t1}ms)"
    return 0
  fi
  GAP_MS=0
  say "store reload route unavailable: $RELOAD_WHY"
  return 1
}

# Put the old colour back without moving Caddy, in the order that cannot lose data. The failing
# new colour is STOPPED FIRST and its PID awaited, so its shutdown flush lands while the old
# backend is not yet running; then the old backend starts and loads that store. Starting the old
# backend first - which this script used to do - lets the failing colour's flush land on a store
# the old backend has already read, which is the clobber one step later, with old code on new data.
# Returns 0 only when the old backend is answering again. Caddy is never touched on this path.
# restore_old_backend() moved to mv-flip-refusals.sh, sourced at the top: one implementation,
# called by this script on a real flip and by test_flip_refusals.sh in the gate.

case "$STORE_PATH" in
  restart) restart_path ;;
  reload)
    if ! reload_path; then
      say "MV_STORE_PATH=reload and the route did not work -> NOT moving Caddy, putting the old backend back"
      OLD_RESTORED="not attempted"
      restore_old_backend
      result "did_not_flip" "MV_STORE_PATH=reload but the reload route did not work (${RELOAD_WHY}); Caddy untouched; ${OLD_RESTORED}" "$seen"
      exit 1
    fi ;;
  auto)
    if ! reload_path; then
      say "falling back to the restart path; the API gap is the backend cold start, measured not assumed"
      restart_path
    fi ;;
  *)
    say "MV_STORE_PATH='$STORE_PATH' is not one of auto|reload|restart -> refusing to guess"
    result "did_not_flip" "MV_STORE_PATH='$STORE_PATH' is not auto, reload or restart; nothing started and Caddy untouched" "$seen"
    exit 1 ;;
esac
# <<< store-path block
if ! idle_checks after-reload; then
  say "the new colour failed its idle checks after the reload -> NOT moving Caddy, putting the old backend back"
  OLD_RESTORED="not attempted"
  restore_old_backend
  result "did_not_flip" "the new colour did not answer after reloading the store (store path $STORE_PATH_USED); Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
fi
# ---------------------------------------------------------------------------------------------

  say "new colour: build $seen, backend on $NB_PORT, caste hub 200 twice"

else
  say "new colour FAILED on $NF_PORT (saw '$seen' expected '$EXPECT') -> nothing flipped, old colour untouched"
  $PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO")" >/dev/null 2>&1
  $PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO")" >/dev/null 2>&1
  result "did_not_flip" "new colour never served $EXPECT on $NF_PORT (saw '$seen'); old colour left running, Caddy untouched" "$seen"
  exit 1
fi

# THE NEW COLOUR IS UP AND CADDY HAS NOT MOVED: this is the only moment its sockets can be seen.
if ! loopback_only "$NF_PORT" "the new front"; then
  say "LISTEN GATE REFUSED - the new front on $NF_PORT is not loopback-only; Caddy untouched"
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  result "did_not_flip" "the new front on $NF_PORT was not loopback-only before the Caddy move; new colour removed, old colour serving, Caddy untouched" ""
  exit 1
fi
if ! loopback_only "$NB_PORT" "the new backend"; then
  say "LISTEN GATE REFUSED - the new backend on $NB_PORT is not loopback-only; Caddy untouched"
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  result "did_not_flip" "the new backend on $NB_PORT was not loopback-only before the Caddy move; new colour removed, old colour serving, Caddy untouched" ""
  exit 1
fi
say "LISTEN GATE: new front and backend are loopback only"

BAK="/etc/caddy/Caddyfile.bak-$(date -u +%Y%m%dT%H%M%SZ)"
sudo cp /etc/caddy/Caddyfile "$BAK" || { result "did_not_flip" "could not back up Caddyfile" "$seen"; exit 1; }
say "caddy backup -> $BAK"
# ASSERT THE MOVE BEFORE THE LIVE FILE IS TOUCHED. The substitution only guarantees that the lines
# it matched changed; this proves it moved every reference to the old pair and nothing else, and it
# does it on the backup, so a refusal writes nothing at all. The file that is then installed is the
# very file that was asserted, and it is compared again after installation: a computed result and an
# installed result that cannot disagree, rather than two sides constructed separately.
CAND="$(mktemp /tmp/mv-caddy-candidate.XXXXXX)"
CREPORT="$(mktemp /tmp/mv-caddy-report.XXXXXX)"
if ! caddy_move_check "$BAK" "$OF_PORT" "$NF_PORT" "$OB_PORT" "$NB_PORT" > "$CAND" 2> "$CREPORT"; then
  say "CADDY MOVE REFUSED - the substitution would not move every reference to the old pair:"
  while IFS= read -r l; do say "$l"; done < "$CREPORT"
  rm -f "$CAND" "$CREPORT"
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  result "did_not_flip" "the Caddy move was refused before the live file was touched: the substitution would not move every reference to the old pair (the named lines are in the log); old colour serving, Caddy untouched" ""
  exit 1
fi
while IFS= read -r l; do say "$l"; done < "$CREPORT"
rm -f "$CREPORT"
if ! sudo cmp -s "$BAK" /etc/caddy/Caddyfile; then
  say "CADDY MOVE REFUSED - the live Caddyfile changed between the backup and the move"
  rm -f "$CAND"
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  result "did_not_flip" "the live Caddyfile changed between the backup and the move, so the asserted result was stale; nothing was written, old colour serving, Caddy untouched" ""
  exit 1
fi
sudo cp "$CAND" /etc/caddy/Caddyfile || { rm -f "$CAND"; result "did_not_flip" "could not write the asserted Caddyfile; nothing changed" "$seen"; exit 1; }
if ! sudo cmp -s "$CAND" /etc/caddy/Caddyfile; then
  say "CADDY MOVE: the installed file is not the file that was asserted -> restoring"
  rm -f "$CAND"
  sudo cp "$BAK" /etc/caddy/Caddyfile
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  result "did_not_flip" "the installed Caddyfile did not match the asserted one; restored from $BAK, old colour serving, Caddy untouched" "$seen"
  exit 1
fi
rm -f "$CAND"
say "caddy move applied: every reference to the old pair moved, and only the predicted lines changed"
if ! sudo caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1; then
  say "caddy validate FAILED -> restoring"
  sudo cp "$BAK" /etc/caddy/Caddyfile
  $PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO")" >/dev/null 2>&1
  $PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO")" >/dev/null 2>&1
  result "did_not_flip" "caddy validate failed; config restored; old colour untouched" "$seen"
  exit 1
fi
sudo systemctl reload caddy || sudo caddy reload --config /etc/caddy/Caddyfile
say "caddy reloaded onto $NF_PORT/$NB_PORT"
# The substitution above replaces two known ports by string match. A third upstream, or a
# handler written in another form, would keep serving the old colour and nothing else would say
# so. Check every upstream in the live file, and roll back rather than proceed.
if ! bash /home/ubuntu/bin/mv-postflip-checks.sh caddy-ports "$NF_PORT" "$NB_PORT"; then
  say "POST-FLIP CHECK FAILED: an upstream in the Caddyfile is not on the new pair -> restoring"
  sudo cp "$BAK" /etc/caddy/Caddyfile && sudo systemctl reload caddy
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  $PM2 save >/dev/null 2>&1
  result "rolled_back" "after the reload an upstream in the Caddyfile was not on $NF_PORT/$NB_PORT; Caddy restored from $BAK, new colour stopped, old colour left running" ""
  exit 1
fi

pub=""
for i in $(seq 1 12); do pub=$(pub_bid); [ "$pub" = "$EXPECT" ] && break; sleep 3; done
api_pub=""
if [ "$pub" = "$EXPECT" ]; then
  # Two attempts, three seconds apart, both logged with their exit code and body. One attempt in the
  # seconds around a Caddy reload measures the transition, not the steady state. And this probe used
  # to match the marker as a byte sequence, which made it a test of the serialiser's whitespace: the
  # dd05420d backend emits "service":"manavivaha-api" and 5ad8e574 emits "service": "manavivaha-api",
  # so a healthy API failed the gate on a space. Match the marker, not the spacing.
  api_probe(){ # $1 = attempt label; prints the marker when the API answers with it
    local body rc
    # API_HEALTH_URL is a TEST HOOK, like --provenance-only in build-release.sh: it lets the probe be
    # pointed at a stub so the red path can be proved without breaking the live site. Unset it is the
    # public route and nothing about the gate changes.
    body=$(curl -s -m 8 -w '\n__HTTP__%{http_code}' "${API_HEALTH_URL:-https://manavivaha.in/api/health}" 2>/dev/null); rc=$?
    # >&2 because this function's output is captured: a log line on stdout would become the probe's
    # answer, and a probe that returns a timestamp reads as success while proving nothing.
    say "api probe [$1]: curl exit $rc, body: $(printf '%s' "$body" | tr '\n' ' ' | cut -c1-240)" >&2
    # The service marker alone is not enough: an OLD backend still answering would satisfy it, and
    # "the flip did not take" is the one failure this gate exists to catch. Assert the release too,
    # from EXPECT, so the probe cannot pass on the colour we just replaced.
    printf '%s' "$body" | grep -Eq '"service"[[:space:]]*:[[:space:]]*"manavivaha-api"' || return 1
    if ! printf '%s' "$body" | grep -Eq "\"release\"[[:space:]]*:[[:space:]]*\"$EXPECT\""; then
      say "api probe [$1]: the API answers but its release is not $EXPECT" >&2
      return 1
    fi
    printf '%s' "$body" | grep -Eo '"service"[[:space:]]*:[[:space:]]*"manavivaha-api"' | head -1
  }
  api_pub=$(api_probe first)
  if [ -z "$api_pub" ]; then
    say "api probe [first] saw no marker; waiting 3s and probing once more before calling the colour dead"
    sleep 3
    api_pub=$(api_probe second)
  fi
  # STORE READ 2 OF 2, from the NEW backend, before this flip is called anything. Unreadable, or a
  # different number, is a refusal: restore Caddy from the backup and leave the old colour running.
  if [ -z "$NB_STORE" ] || ! priv "python3 /home/ubuntu/bin/mv-store-count.py --store '$NB_STORE' > '$STORE_POST' 2>/dev/null"; then
    say "STORE READ 2 FAILED: cannot read the store the new backend on $NB_PORT uses (file '${NB_STORE:-unknown}') -> restoring Caddy"
    sudo cp "$BAK" /etc/caddy/Caddyfile && sudo systemctl reload caddy
    # Same hold-mode hole as the post-flip gate branch: the old backend is down, so put it back.
    $PM2 start "$RB_ECO" >/dev/null 2>&1 || say "WARN could not restart the old backend from $RB_ECO"
    $PM2 save >/dev/null 2>&1
    result "rolled_back" "store read 2 failed: new backend on $NB_PORT has no readable TSAP_DB_FILE ('${NB_STORE:-none}'); Caddy restored from $BAK, old colour left running" "$pub"
    exit 1
  fi
  if [ -z "$(store_records "$STORE_POST")" ]; then
    say "STORE READ 2 EMPTY: $STORE_POST carries no records= line -> restoring Caddy"
    sudo cp "$BAK" /etc/caddy/Caddyfile && sudo systemctl reload caddy
    result "rolled_back" "store read 2 wrote no records= line to $STORE_POST; cannot prove the store survived; Caddy restored from $BAK, old colour left running" "$pub"
    exit 1
  fi
  if ! diff -q <(store_records "$STORE_PRE") <(store_records "$STORE_POST") >/dev/null 2>&1; then
    say "STORE COUNT CHANGED ACROSS THE FLIP -> restoring Caddy"
    say "  pre : $(store_records "$STORE_PRE")"
    say "  post: $(store_records "$STORE_POST")"
    sudo cp "$BAK" /etc/caddy/Caddyfile && sudo systemctl reload caddy
    result "rolled_back" "store count changed across the flip; Caddy restored from $BAK, old colour left running; pre/post in /var/lib/manavivaha/flip-${SHA:0:8}-store-{pre,post}.txt" "$pub"
    exit 1
  fi
  say "store read 2 (new backend $NB_PORT, ${NB_STORE}): $(store_records "$STORE_POST") - matches read 1"
  if ! bash /home/ubuntu/bin/mv-postflip-checks.sh store-compare "$PRE_JSON" "$NB_STORE"; then
    say "STORE COMPARE REFUSED (the check's own lines above carry the reason) -> restoring Caddy, restarting the old backend, removing the new colour"
    sudo cp "$BAK" /etc/caddy/Caddyfile && sudo systemctl reload caddy
    $PM2 start "$RB_ECO" >/dev/null 2>&1 || say "WARN could not restart the old backend from its eco"
    # A rollback that leaves the new colour running leaves four node processes on a 1GB box and
    # starves the live pair. Removing it is part of rolling back, not an optional tidy-up.
    $PM2 delete "$NF_APP" >/dev/null 2>&1; $PM2 delete "$NB_APP" >/dev/null 2>&1
    $PM2 save >/dev/null 2>&1
    result "rolled_back" "the post-flip store check refused; its own output above carries the reason (an unreadable snapshot and a lost record are different failures and this record does not guess which). Caddy restored from $BAK, old backend restarted from $RB_ECO, new colour removed. Pre-flip snapshot kept at $PRE_JSON" "$pub"
    exit 1
  fi
  say "public /healthz=$pub  public /api/health service marker='$api_pub'"
fi
printf '%s\n' "$BAK" > "/home/ubuntu/flip-caddy-backup-${SHA}.path"
if [ "${MV_HOLD_OLD:-0}" = "1" ] && [ "$pub" = "$EXPECT" ] && [ -n "$api_pub" ]; then
  say "HOLD: public gate passed; old FRONTEND still running on $OF_PORT, old BACKEND already stopped on $OB_PORT before the Caddy move. ROLLBACK FROM HERE = restore Caddy, then restart the old backend from $RB_ECO: a few seconds of API 502, and nothing lost."
  result "held_awaiting_gates" "public buildId $pub and public /api/health ok on $NF_PORT/$NB_PORT; old frontend still running on $OF_PORT; old backend already stopped before the Caddy move, so a rollback is restore Caddy plus restart $RB_ECO, a few seconds of API 502; store path $STORE_PATH_USED (store path cost ${GAP_MS}ms; public API gap ${PUBLIC_GAP_MS:-not measured}ms); caddy backup $BAK; finish with mv-flip-finish.sh" "$pub"
  exit 0
fi
if [ "$pub" = "$EXPECT" ] && [ -n "$api_pub" ]; then
  # THE PUBLIC API GAP is the number a visitor experiences: from the old backend's exit to the first
# answer through Caddy. It is NOT GAP_MS, which on the reload path is the store route's round-trip;
# see the note in reload_path. Both are printed, separately labelled, so a reader never has to know
# which branch ran to know what a number means.
PUBLIC_FIRST_EPOCH=$(date +%s)
PUBLIC_GAP_MS=$(( (PUBLIC_FIRST_EPOCH - OLD_B_EXIT_EPOCH) * 1000 ))
say "public API gap: ${PUBLIC_GAP_MS}ms from the old backend's exit (${OLD_B_EXIT_EPOCH}) to the first public answer (${PUBLIC_FIRST_EPOCH})"
say "public buildId and an API path both answer through Caddy -> stopping old colour"
  $PM2 delete "$OLD_F" >/dev/null 2>&1
  $PM2 delete "$OLD_B" >/dev/null 2>&1
  $PM2 save >/dev/null 2>&1
  drift_line
  result "completed" "public buildId $pub and public /api/health ok on $NF_PORT/$NB_PORT; old colour stopped; store path $STORE_PATH_USED (API gap ${GAP_MS}ms); caddy backup $BAK; $DRIFT_TEXT" "$pub"
  say "flip completed"; exit 0
fi
say "public buildId='$pub' api_marker='$api_pub' failed the post-flip gate -> rolling Caddy back to $OF_PORT/$OB_PORT (old colour still running)"
sudo cp "$BAK" /etc/caddy/Caddyfile
sudo systemctl reload caddy || sudo caddy reload --config /etc/caddy/Caddyfile
# In hold mode the old backend was stopped BEFORE the Caddy move, so restoring the Caddyfile alone
# leaves the site serving pages with no API. Restart it here: after Caddy points at it again, and
# before the new colour is removed. On 2026-12-22 this branch left /api dead for 90 seconds because
# it did the first half of the rollback and skipped the second.
say "rollback: restarting the old backend from $RB_ECO (hold mode stopped it before the Caddy move)"
$PM2 start "$RB_ECO" >/dev/null 2>&1 || say "WARN could not restart the old backend from $RB_ECO (it may already be online)"
$PM2 save >/dev/null 2>&1
back=$(pub_bid)
$PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NF_ECO")" >/dev/null 2>&1
$PM2 delete "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['apps'][0]['name'])" "$NB_ECO")" >/dev/null 2>&1
$PM2 save >/dev/null 2>&1
result "rolled_back" "public gate failed (buildId='$pub' api='$api_pub', expected $EXPECT); Caddy restored from $BAK; public now $back" "$pub"
exit 1

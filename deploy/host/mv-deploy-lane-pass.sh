#!/usr/bin/env bash
# mv-deploy-lane-pass.sh - one deploy-lane pass, printed for a human and for a reader.
#
# WHY THIS IS A FILE AND NOT A LINE IN A PROMPT
# The deploy lane's hourly pass used to exist only as a command in one agent's wake prompt: it was
# the only thing that dated every queue reading, and nobody could read it except by opening that
# prompt. On 2026-12-31 a flip ran a hand-written /tmp script for the same reason, the approved
# plan had no runnable file, and 44 seconds of public downtime came out of that gap. A procedure
# that lives in one agent's notes is not a procedure. This is that pass as a file: readable,
# diffable, and with a --selftest that runs with no box, no sudo and no network.
#
# ONE MACHINE LINE, ONE HUMAN BLOCK
# Two lanes share this output: this pass prints it, the backup lane reads it. Neither owns the
# shape, which is why it moved three times on 2027-01-01 and why the reader was repaired three
# times. Parsing prose at each other is the defect; it is removed here rather than patched.
#
#   THE MACHINE LINE, exactly one per pass, the last line of the queue section, self-contained:
#     QUEUE_JSON={"read_ok":true,"read_at":"2027-01-01T05:22:00Z","pending":2,"rows":[{"stamp":"...","unit":"...","path":"..."}]}
#     QUEUE_JSON={"read_ok":false,"read_at":"...","error":"no alert index at /tmp/x/index.log (the queue is unread, not empty)"}
#
#   A SELFTEST IS NOT A READING. --selftest prints no machine line at all: its assertions read the
#   queue section through a variable, so nothing reaches stdout that a reader could mistake for a
#   reading. A run against a scratch ALERT_DIR (a demonstration, a fixture) does print one, and it
#   carries "selftest":true so it cannot be believed. A real pass never carries that field. A
#   reader that finds a machine line without the field may trust it; one that finds the field must
#   ignore it, and one that finds no line at all has a failed read, not a clean queue.
#
#   THE HUMAN BLOCK IS A RENDERING OF THE SAME VALUES, NOT A SECOND OPINION. Both blocks are
#   printed from one parse and one decision inside queue_render, so they cannot disagree. Editing
#   one of those prints without the other breaks that guarantee, which is the whole reason the
#   machine line can be trusted alone.
#
#   THE READER'S RULE, one sentence, and it never changes: find the QUEUE_JSON line; if it is
#   absent, unparseable, or read_ok is false, that is a failed read; otherwise pending must equal
#   len(rows) and any disagreement is a failed read. No header detection, no vocabulary, and no
#   branch that turns an unrecognised English sentence into an alert row. Absence of the line is a
#   failed read, never a clean one, so a reader cannot conclude "clean" from something missing.
#
#   THE HUMAN BLOCK is kept and is what a person reads. It is no longer load-bearing. In it, and
#   only in it, the reading contract of 2027-01-01 10:49 IST still holds:
#     1. a stamp line first: READ_AT_UTC=<YYYY-MM-DDTHH:MM:SSZ>, UTC, trailing Z, the moment the
#        queue was read on the box's clock;
#     2. a status line last, exactly one of "no unacknowledged unit failures" or
#        "PENDING: <N> unacknowledged unit failure(s)", with N equal to the number of rows;
#     3. one row per unacknowledged alert between them: <STAMP>  <UNIT>  <REPORT_PATH>, every
#        alert, never summarised, never truncated.
#   A failed read prints neither status line. The queue section is the stamp line to the
#   QUEUE_JSON line; anything outside it carries no guarantee, so other sections may change.
#
# THE QUEUE SECTION IS NOT REIMPLEMENTED HERE. The rows and the status line come from the reader
# itself (/home/ubuntu/bin/mv-unit-alert-pending.sh). This file prints the stamp before the read,
# prints the reader's own lines unchanged, and then states in one JSON object what was read. When
# the reader cannot read it prints no status line and exits 3; this file then emits read_ok false
# and invents neither a count nor a status.
#
# USAGE
#   bash deploy/host/mv-deploy-lane-pass.sh --selftest
#       no box, no sudo, no network. Proves the queue section's shape and its machine line against
#       fixtures, including a reader that cannot read and a reader whose count disagrees with its
#       rows. This is the default way to prove the contract, not an option nobody runs.
#
#   sudo bash deploy/host/mv-deploy-lane-pass.sh --expect <full-40-char-buildid> [--public-url URL]
#       the real pass on the box: queue, pm2, the ten installed script hashes, the routes that
#       must answer 200, the served build id, and the archive set against the carry log.
#
# EXIT CODES
#   0  every read answered and nothing is outstanding
#   1  at least one exception (a route, a hash, a pm2 state, the served build id)
#   3  a read failed: the queue, pm2 or a route could not be read at all. A failed read is not a
#      clean pass, and the two must never look alike.
set -u

ALERT_SCRIPT="${ALERT_SCRIPT:-/home/ubuntu/bin/mv-unit-alert-pending.sh}"
ALERT_DIR_DEFAULT="${ALERT_DIR_DEFAULT:-}"
PUBLIC_URL="${PUBLIC_URL:-https://manavivaha.in}"
PM2_HOME_DIR="${PM2_HOME_DIR:-/home/manavivaha/.pm2}"
PM2_USER_NAME="${PM2_USER_NAME:-manavivaha}"
NODE_PATH_DIR="${NODE_PATH_DIR:-/opt/node22/bin:/usr/local/bin:/usr/bin:/bin}"
ARCHIVE_DIR="${ARCHIVE_DIR:-/home/ubuntu/backups}"
CARRY_LOG_NAME="${CARRY_LOG_NAME:-.offbox-carry.log}"
READER_LISTING="${READER_LISTING:-/home/ubuntu/.mv-lane/box-set.txt}"

EXC=0
FAILED_READ=0
exception(){ printf 'EXCEPTION: %s\n' "$*"; EXC=$((EXC+1)); }
readfail(){ printf 'READ FAILED: %s\n' "$*" >&2; FAILED_READ=1; }
stamp_now(){ date -u +%Y-%m-%dT%H:%M:%SZ; }

# ── THE QUEUE SECTION ───────────────────────────────────────────────────────────────────────
# ONE SET OF COMPUTED VALUES, RENDERED TWICE. The rows and the pending count are parsed and decided
# once, in queue_render, and both the human block and the machine line are printed from that one
# result. The human block is a rendering of the same values, not a second opinion: a disagreement
# between it and the machine line is impossible by construction, so "the machine line wins" is a
# tautology rather than a preference. Do not edit one of those prints without the other.
queue_section(){ # <alert-script> [alert-dir]
  local script="$1" dir="${2:-}" rc read_at out errf errtxt rendered
  read_at=$(stamp_now)
  if [ ! -x "$script" ]; then
    readfail "the alert reader $script is missing or not executable; the queue is unread, not empty"
    queue_render "$read_at" 3 "the alert reader $script is missing or not executable; the queue is unread, not empty" "live" </dev/null
    return 3
  fi
  errf=$(mktemp) || { readfail "cannot make a scratch file"; return 3; }
  if [ -n "$dir" ]; then out=$(ALERT_DIR="$dir" "$script" 2>"$errf"); rc=$?
  else out=$("$script" 2>"$errf"); rc=$?; fi
  # The reader's own reason for a failed read is carried into the machine line, so the other side
  # gets the cause and not only the exit code. First line only: one line in, one line out.
  errtxt=$(head -1 "$errf" 2>/dev/null | cut -c1-300)
  # A scratch alert directory, passed in or set in the environment, means this run is a
  # demonstration and not a reading. The reader honours ALERT_DIR too, so both are checked.
  local mode="live" eff="${dir:-${ALERT_DIR:-}}"
  if [ -n "$eff" ] && [ "$eff" != "/var/lib/manavivaha/alerts" ]; then mode="fixture"; fi
  rendered=$(printf '%s' "$out" | queue_render "$read_at" "$rc" "$errtxt" "$mode")
  printf '%s\n' "$rendered"
  # The reader's own stderr is echoed AFTER the section, so that a stream that carries both does
  # not show the reason before the stamp line that dates it. The machine line already carries the
  # reason, so nothing depends on this ordering; it is here so a human reading a combined stream
  # sees the reading first and the complaint second.
  [ -s "$errf" ] && cat "$errf" >&2
  rm -f "$errf"
  case "$rendered" in
    *'"read_ok":true'*) return 0 ;;
    *) readfail "$(printf '%s' "$rendered" | tail -1 | sed -n 's/.*"error":"\([^"]*\)".*/\1/p')"
       return 3 ;;
  esac
}

# queue_render <read_at> <reader-rc> <reader-stderr-first-line> ; the reader's output on stdin.
# Parses once, decides once, then renders the human block and the machine line from that decision.
# A failed read prints the stamp line and the machine line and NO status line, so a queue that
# could not be read cannot be mistaken for one that was read and was empty.
queue_render(){
  python3 -c '
import sys, json, re
read_at, rc = sys.argv[1], int(sys.argv[2])
errtxt = sys.argv[3] if len(sys.argv) > 3 else ""
mode = sys.argv[4] if len(sys.argv) > 4 else "live"
text = sys.stdin.read()
rows, status, bad = [], None, None
for line in text.splitlines():
    s = line.strip()
    if not s:
        continue
    if s == "no unacknowledged unit failures" or s.startswith("PENDING:"):
        if status is not None:
            bad = "the reader printed more than one status line"
        status = s
        continue
    parts = [p for p in re.split(r"\s{2,}", s) if p]
    if len(parts) >= 3:
        rows.append({"stamp": parts[0], "unit": parts[1], "path": parts[2]})
    elif len(parts) == 2:
        rows.append({"stamp": parts[0], "unit": parts[1], "path": ""})
    else:
        bad = "a line in the reader output is neither a row nor a status line: " + s[:80]

def machine(d):
    # A READING FROM A FIXTURE IS NOT A READING. A scratch ALERT_DIR means the queue section was
    # run as a demonstration, so the line says so and no reader can believe it by accident.
    if mode == "fixture":
        d = dict(d, selftest=True)
    print("QUEUE_JSON=" + json.dumps(d, separators=(",", ":"), ensure_ascii=False))

print("READ_AT_UTC=" + read_at)
if rc not in (0, 1):
    why = ("the alert reader exited %d: %s" % (rc, errtxt)) if errtxt else \
          ("the alert reader exited %d without a status line" % rc)
    machine({"read_ok": False, "read_at": read_at, "error": why}); sys.exit(0)
if bad:
    machine({"read_ok": False, "read_at": read_at, "error": bad}); sys.exit(0)
if status is None:
    machine({"read_ok": False, "read_at": read_at, "error": "the alert reader printed no status line"}); sys.exit(0)
m = re.match(r"PENDING:\s*(\d+)", status)
n = int(m.group(1)) if m else 0
if n != len(rows):
    # NEITHER COUNT IS REPORTED. Not the status line s number, not the row count: one of the two
    # sources is wrong and there is no way to tell which, so the pass says so and stops.
    machine({"read_ok": False, "read_at": read_at,
             "error": "the status line says %d pending but %d rows were printed" % (n, len(rows))})
    sys.exit(0)
pending = len(rows)
for r in rows:
    print("%s  %s  %s" % (r["stamp"], r["unit"], r["path"]))
print("no unacknowledged unit failures" if pending == 0
      else "PENDING: %d unacknowledged unit failure(s)" % pending)
machine({"read_ok": True, "read_at": read_at, "pending": pending, "rows": rows})
' "$1" "$2" "${3:-}" "${4:-live}"
}

# ── THE OTHER SECTIONS. Outside the contract; order and shape may change ─────────────────────
pm2_section(){
  local out
  if ! out=$(sudo -u "$PM2_USER_NAME" env PM2_HOME="$PM2_HOME_DIR" PATH="$NODE_PATH_DIR" pm2 jlist 2>/dev/null); then
    readfail "pm2 jlist did not answer"; return 3
  fi
  printf '%s' "$out" | python3 -c 'import sys, json
try:
    d = json.load(sys.stdin)
except Exception as e:
    sys.stderr.write("READ FAILED: pm2 jlist was not JSON: %s\n" % e); sys.exit(3)
for p in d:
    print("PM2 %s %s restarts=%s" % (p["name"], p["pm2_env"]["status"], p["pm2_env"].get("restart_time")))' || { readfail "pm2 jlist could not be parsed"; return 3; }
}

HASHES="\
/home/ubuntu/bin/mv-flip.sh 4d90e1c1
/home/ubuntu/bin/mv-flip-refusals.sh 47004ab8
/home/ubuntu/bin/mv-capture-routes.sh c3725e10
/home/ubuntu/build-release.sh 98c9856f
/home/ubuntu/env-permission-guard.sh 734be370
/home/ubuntu/release-port-guard.sh 8931529b
/home/ubuntu/bin/mv-migrate-apply.py f8d34ab1
/home/ubuntu/bin/test_deploy_parity.sh bef06be2
/home/ubuntu/front-tree-writable.sh a353c0d0
/home/ubuntu/bin/mv-flip-sameport.sh 52fc1b97"
# THE LAST ENTRY IS THE CUTOVER ITSELF, and it is on this list because until 2027-01-01 it was the
# one host script nobody watched for drift. It drifted into a state that cost a window and nearly
# rolled back a healthy build. The box copy and the repo copy (deploy/host/mv-flip-sameport.sh) are
# byte-identical at 52fc1b9700395313aecd8d7a39a9c6d6f86d942bf23f988c0302fcf81738c7bd, and this row
# is what keeps them so. A blank hash means the path is wrong, not that the file changed.

hashes_section(){
  local path want got n=0
  while read -r path want; do
    [ -n "${path:-}" ] || continue
    n=$((n+1))
    got=$(sha256sum "$path" 2>/dev/null | cut -c1-8)
    if [ -z "$got" ]; then
      exception "hash $n: $path is missing (a blank hash means the path is wrong, not that the file changed)"
    elif [ "$got" != "$want" ]; then
      exception "hash $n: $path is $got, expected $want"
    else
      printf 'HASH ok %s %s\n' "$got" "$path"
    fi
  done <<< "$HASHES"
}

ROUTES="/healthz /api/health /api/stats /account-closed /en/account-closed /support/new /en/support/new"

routes_section(){
  local r code cb
  cb=$(date +%s)
  for r in $ROUTES; do
    code=$(curl -sS -H 'Cache-Control: no-cache' -o /dev/null -m 15 -w '%{http_code}' "${PUBLIC_URL}${r}?cb=${cb}" 2>/dev/null) || code=000
    printf 'ROUTE %s %s\n' "$r" "$code"
    case "$code" in
      200) : ;;
      000) readfail "route $r did not answer" ;;
      *) exception "route $r answered $code" ;;
    esac
  done
}

build_section(){ # <expected build id>
  local want="$1" body seen
  body=$(curl -sS -H 'Cache-Control: no-cache' -m 15 "${PUBLIC_URL}/healthz?cb=$(date +%s)" 2>/dev/null) || body=""
  seen=$(printf '%s' "$body" | grep -o '"buildId":"[^"]*"' | cut -d'"' -f4)
  if [ -z "$seen" ]; then
    readfail "the public /healthz did not report a build id"
    return 3
  fi
  printf 'BUILDID %s\n' "$seen"
  [ "$seen" = "$want" ] || exception "the served build id is $seen, expected $want"
}

# ── THE ARCHIVE SET: what the box holds against what the carry log says was carried ──────────
# WHY THIS IS A SECTION IN A FILE AND NOT A LINE IN A WAKE PROMPT. On 2027-01-01 a display filter
# added to keep a prompt short made a 97-archive set read as 13 names for three consecutive passes,
# and the repair applied at 05:00 that morning was an edit to the wake prompt - which the next
# rewrite of that prompt erased. The lesson is in the shape: a set check that reads a filtered list
# cannot see a hole in the middle, so the listing goes to a file, the comparison runs on the files,
# and the reason lives next to the command instead of in the thing that calls it.
#
# LISTED_COUNT IS THE NUMBER OF LINES PRINTED, and BOX_COUNT is the number in the set file. They are
# two numbers on purpose: the failure this section exists for was a listing that showed fewer names
# than the set it declared, so a future edit that adds a head, a grep or a tail to the print makes
# the two disagree and the section says so. Two equal numbers is the check, not a coincidence.
#
# A MISSING ARCHIVE IS REPORTED, NOT AN EXCEPTION. Carrying is the backup lane's job and it runs on
# its own cadence; this section's job is to say what is outstanding, with the names, every pass.
# A LISTING THAT DISAGREES WITH ITS OWN SET IS A FAILED READ. Its own function so the self-test can
# drive it with numbers it chose; the historical failure was 13 names printed against a set of 97.
archive_reconcile(){ # <printed-count> <set-count>
  [ "$1" = "$2" ] && return 0
  readfail "the printed listing carries $1 name(s) but the set holds $2: a listing that disagrees with its own set cannot see a hole"
  return 3
}

archive_section(){
  local boxset logset log listing printed missing box_count
  if [ ! -d "$ARCHIVE_DIR" ]; then
    readfail "the archive directory $ARCHIVE_DIR is missing: the set is unread, not empty"; return 3
  fi
  boxset=$(mktemp) || { readfail "cannot make a scratch file for the box set"; return 3; }
  logset=$(mktemp) || { rm -f "$boxset"; readfail "cannot make a scratch file for the log set"; return 3; }
  log="$ARCHIVE_DIR/$CARRY_LOG_NAME"
  find "$ARCHIVE_DIR" -maxdepth 2 -name 'data-*.tar.gz.enc' -printf '%f\n' | sort > "$boxset"
  if [ -r "$log" ]; then
    awk '{print $2}' "$log" | sort -u > "$logset"
  else
    rm -f "$boxset" "$logset"
    readfail "the carry log $log is missing or unreadable: the carried set is unread, not empty"
    return 3
  fi
  listing=$(sed 's/^/ARCHIVE /' "$boxset")
  [ -n "$listing" ] && printf '%s\n' "$listing"
  printed=$(printf '%s\n' "$listing" | grep -c '^ARCHIVE ' || true)
  box_count=$(wc -l < "$boxset")
  missing=$(comm -23 "$boxset" "$logset")
  printf 'BOX_COUNT=%s\n' "$box_count"
  printf 'LISTED_COUNT=%s\n' "$printed"
  printf 'LOG_SET_COUNT=%s\n' "$(wc -l < "$logset")"
  printf 'MISSING_COUNT=%s\n' "$(printf '%s' "$missing" | grep -c . || true)"
  [ -n "$missing" ] && printf '%s\n' "$missing" | sed 's/^/MISSING /'
  printf 'NEWEST_BOX=%s\n' "$(tail -1 "$boxset")"
  printf 'NEWEST_LOG_LINE=%s\n' "$(tail -1 "$log")"
  printf 'CARRY_LOG_LINES=%s\n' "$(wc -l < "$log")"
  printf 'YEAR_COUNTS:\n'
  sed 's/^data-//' "$boxset" | cut -c1-4 | sort | uniq -c | sed 's/^ */  /'
  if [ -f "$READER_LISTING" ]; then printf 'READER_FILE=present\n'; else printf 'READER_FILE=absent\n'; fi
  rm -f "$boxset" "$logset"
  # THE RECONCILIATION, and it is the whole point of the section: the number in the set and the
  # number of names printed must be the same number. A listing shorter than the set it declares is
  # a FAILED READ, never a clean set with fewer names - that is exactly how a hole in the middle
  # stayed invisible for three passes on 2027-01-01.
  archive_reconcile "$printed" "$box_count" || return 3
  return 0
}

# ── SELFTEST: the queue section's shape and its machine line, with no box ───────────────────
selftest(){
  local tmp fail=0 out rc
  tmp=$(mktemp -d) || { echo "FAIL cannot make a scratch dir"; return 1; }
  trap 'rm -rf "$tmp"' RETURN
  pass(){ echo "PASS $1"; }
  failc(){ echo "FAIL $1"; fail=$((fail+1)); }
  jget(){ printf '%s\n' "$1" | sed -n 's/^QUEUE_JSON=//p' | python3 -c "import sys,json;d=json.load(sys.stdin);print($2)"; }

  fixture(){ # <path> <rows> <status or -> <rc>
    { echo '#!/usr/bin/env bash'
      [ "$2" -ge 1 ] && printf 'echo "2027-01-01T03:15:00Z  unit-1.service  /var/lib/manavivaha/alerts/r1.report"\n'
      [ "$2" -ge 2 ] && printf 'echo "2027-01-01T04:15:00Z  unit-2.service  /var/lib/manavivaha/alerts/r2.report"\n'
      [ "$3" = "-" ] || printf 'echo "%s"\n' "$3"
      printf 'exit %s\n' "$4"
    } > "$1"
    chmod +x "$1"
  }

  # 1. TWO PENDING ALERTS
  fixture "$tmp/two.sh" 2 "PENDING: 2 unacknowledged unit failure(s)" 1
  out=$(queue_section "$tmp/two.sh" "$tmp" 2>"$tmp/err"); rc=$?
  [ "$rc" = 0 ] && pass "two-rows: exit 0" || failc "two-rows: rc=$rc"
  printf '%s\n' "$out" | head -1 | grep -qE '^READ_AT_UTC=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$' \
    && pass "two-rows: stamp first, UTC with Z" || failc "two-rows: first line is not a UTC stamp"
  [ "$(printf '%s\n' "$out" | tail -1 | cut -c1-11)" = "QUEUE_JSON=" ] \
    && pass "two-rows: the machine line is last" || failc "two-rows: last line is not the machine line"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'd["read_ok"]')" = "True" ] \
    && pass "two-rows: read_ok true" || failc "two-rows: read_ok is not true"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'd["pending"]')" = "2" ] \
    && pass "two-rows: pending 2" || failc "two-rows: pending is not 2"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'len(d["rows"])')" = "2" ] \
    && pass "two-rows: two rows in the machine line" || failc "two-rows: rows do not match"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'd["rows"][1]["unit"]')" = "unit-2.service" ] \
    && pass "two-rows: row fields parsed" || failc "two-rows: row fields not parsed"

  # 2. NOTHING PENDING
  fixture "$tmp/clean.sh" 0 "no unacknowledged unit failures" 0
  out=$(queue_section "$tmp/clean.sh" "$tmp" 2>"$tmp/err"); rc=$?
  [ "$rc" = 0 ] && pass "clean: exit 0" || failc "clean: rc=$rc"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'd["read_ok"]')" = "True" ] \
    && pass "clean: read_ok true" || failc "clean: read_ok is not true"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'd["pending"]')" = "0" ] \
    && pass "clean: pending 0" || failc "clean: pending is not 0"

  # 3. THE READER CANNOT READ: no status line, exit 3, read_ok false with a reason
  fixture "$tmp/broken.sh" 0 - 3
  out=$(queue_section "$tmp/broken.sh" "$tmp" 2>"$tmp/err"); rc=$?
  [ "$rc" = 3 ] && pass "failed-read: exit 3" || failc "failed-read: rc=$rc"
  printf '%s\n' "$out" | grep -qE 'no unacknowledged unit failures|PENDING:' \
    && failc "failed-read: a status line was printed" || pass "failed-read: no status line printed"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'd["read_ok"]')" = "False" ] \
    && pass "failed-read: read_ok false" || failc "failed-read: read_ok is not false"

  # 4. THE COUNT AND THE ROWS DISAGREE: a failed read, and NEITHER count is reported. This is the
  #    case that proves the single-source rule: the human block carries no status line at all and
  #    the machine line carries no pending field, so there is no number to disagree about.
  fixture "$tmp/liar.sh" 2 "PENDING: 3 unacknowledged unit failure(s)" 1
  out=$(queue_section "$tmp/liar.sh" "$tmp" 2>"$tmp/err"); rc=$?
  [ "$rc" = 3 ] && pass "disagree: exit 3" || failc "disagree: rc=$rc"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'd["read_ok"]')" = "False" ] \
    && pass "disagree: read_ok false" || failc "disagree: read_ok is not false"
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" '"pending" in d')" = "False" ] \
    && pass "disagree: the machine line reports no count" || failc "disagree: a count was reported"
  printf '%s\n' "$out" | grep -qE 'PENDING:|no unacknowledged unit failures' \
    && failc "disagree: the human block printed a status line" || pass "disagree: the human block prints no status line"
  printf '%s\n' "$out" | grep -q 'PENDING: 3' \
    && failc "disagree: the reader's own count leaked into the human block" || pass "disagree: neither count is printed"

  # 4b. THE TWO RENDERINGS AGREE ON A GOOD READING, because they come from one computation.
  fixture "$tmp/three.sh" 2 "PENDING: 2 unacknowledged unit failure(s)" 1
  out=$(queue_section "$tmp/three.sh" "$tmp" 2>"$tmp/err")
  human=$(printf '%s\n' "$out" | sed -n '/^PENDING:/s/PENDING: \([0-9]*\).*/\1/p')
  machine=$(jget "$(printf '%s\n' "$out" | tail -1)" 'd["pending"]')
  [ -n "$human" ] && [ "$human" = "$machine" ] \
    && pass "single-source: the status line and the machine line carry the same count" \
    || failc "single-source: status line '$human' vs machine line '$machine'"

  # 4c. A FIXTURE RUN IS MARKED, so a demonstration can never be read as a reading.
  out=$(queue_section "$tmp/two.sh" "$tmp" 2>"$tmp/err")
  [ "$(jget "$(printf '%s\n' "$out" | tail -1)" 'd.get("selftest")')" = "True" ] \
    && pass "fixture: the machine line says selftest true" || failc "fixture: the machine line is not marked"

  # 4d. --selftest PRINTS NO MACHINE LINE AT ALL. Run this file as a subprocess, with a depth guard
  #     so the check does not recurse, and assert that nothing a reader keys on reaches stdout.
  if [ "${MV_SELFTEST_DEPTH:-0}" = "1" ]; then
    pass "selftest-output: skipped at depth 2 (the outer run already proves it)"
  else
    MV_SELFTEST_DEPTH=1 bash "$0" --selftest > "$tmp/selftest.out" 2>&1
    grep -q '^QUEUE_JSON=' "$tmp/selftest.out" \
      && failc "selftest-output: --selftest printed a machine line" \
      || pass "selftest-output: --selftest prints no machine line"
    grep -q '^READ_AT_UTC=' "$tmp/selftest.out" \
      && failc "selftest-output: --selftest printed a stamp line" \
      || pass "selftest-output: --selftest prints no stamp line"
  fi

  # 5. A MISSING READER IS A FAILED READ
  out=$(queue_section "$tmp/no-such-reader.sh" "$tmp" 2>"$tmp/err"); rc=$?
  [ "$rc" = 3 ] && pass "missing-reader: exit 3" || failc "missing-reader: rc=$rc"
  printf '%s\n' "$out" | grep -qE 'no unacknowledged unit failures|PENDING:' \
    && failc "missing-reader: a status line was printed" || pass "missing-reader: no status line printed"

  # 6. A READER THAT PRINTS A ROW THIS FILE CANNOT PARSE IS NOT A CLEAN QUEUE
  printf '#!/usr/bin/env bash\necho "some new sentence the reader invented"\nexit 0\n' > "$tmp/weird.sh"; chmod +x "$tmp/weird.sh"
  out=$(queue_section "$tmp/weird.sh" "$tmp" 2>"$tmp/err"); rc=$?
  [ "$rc" = 3 ] && pass "unparsed-line: exit 3" || failc "unparsed-line: rc=$rc"

  # 7. THE ARCHIVE SET: a readable set reconciles, and a listing that disagrees does not.
  mkdir -p "$tmp/arc/manavivaha-a" "$tmp/arc/manavivaha-b" "$tmp/arc/manavivaha-c"
  : > "$tmp/arc/manavivaha-a/data-20261231T231500Z.tar.gz.enc"
  : > "$tmp/arc/manavivaha-b/data-20270101T001500Z.tar.gz.enc"
  : > "$tmp/arc/manavivaha-c/data-20270101T010500Z.tar.gz.enc"
  printf '2026-12-31T23:20:00Z data-20261231T231500Z.tar.gz.enc\n2027-01-01T00:20:00Z data-20270101T001500Z.tar.gz.enc\n' > "$tmp/arc/.offbox-carry.log"
  out=$(ARCHIVE_DIR="$tmp/arc" READER_LISTING="$tmp/arc/box-set.txt" archive_section 2>"$tmp/err"); rc=$?
  [ "$rc" = 0 ] && pass "archive: a readable set exits 0" || failc "archive: rc=$rc"
  printf '%s\n' "$out" | grep -qx 'BOX_COUNT=3' && pass "archive: BOX_COUNT is 3" || failc "archive: BOX_COUNT is not 3"
  printf '%s\n' "$out" | grep -qx 'LISTED_COUNT=3' && pass "archive: LISTED_COUNT equals BOX_COUNT" || failc "archive: LISTED_COUNT is not 3"
  printf '%s\n' "$out" | grep -qx 'LOG_SET_COUNT=2' && pass "archive: the log's set is 2 names" || failc "archive: LOG_SET_COUNT is not 2"
  printf '%s\n' "$out" | grep -qx 'MISSING_COUNT=1' && pass "archive: one archive is not carried" || failc "archive: MISSING_COUNT is not 1"
  printf '%s\n' "$out" | grep -qx 'MISSING data-20270101T010500Z.tar.gz.enc' && pass "archive: the missing name is printed" || failc "archive: the missing name is not printed"
  [ "$(printf '%s\n' "$out" | grep -c '^ARCHIVE ')" = "3" ] && pass "archive: every name is printed, not a filtered count" || failc "archive: the listing is filtered"
  printf '%s\n' "$out" | grep -qx 'NEWEST_BOX=data-20270101T010500Z.tar.gz.enc' && pass "archive: NEWEST_BOX is the newest name" || failc "archive: NEWEST_BOX is wrong"
  printf '%s\n' "$out" | grep -q '^  2 2027$' && pass "archive: the year split counts the 2027 names" || failc "archive: the year split is wrong"
  printf '%s\n' "$out" | grep -qx 'READER_FILE=absent' && pass "archive: the reader's listing is reported absent" || failc "archive: READER_FILE is not absent"
  [ -f "$tmp/arc/box-set.txt" ] && failc "archive: the section created the reader's listing" || pass "archive: the section did not create the reader's listing"

  # A LISTING THAT DISAGREES WITH ITS SET IS A FAILED READ, driven with the real numbers from the day.
  archive_reconcile 3 3 2>/dev/null && pass "archive: equal counts reconcile" || failc "archive: equal counts did not reconcile"
  archive_reconcile 13 97 2>"$tmp/err" && failc "archive: a short listing reconciled" || pass "archive: a short listing fails the read"
  grep -q '13 name(s) but the set holds 97' "$tmp/err" && pass "archive: the disagreement names both numbers" || failc "archive: the disagreement is not named"

  # A MISSING DIRECTORY OR A MISSING LOG IS A FAILED READ, never an empty set.
  ARCHIVE_DIR="$tmp/no-such-dir" READER_LISTING="$tmp/arc/box-set.txt" archive_section >/dev/null 2>&1; rc=$?
  [ "$rc" = 3 ] && pass "archive: a missing archive directory is a failed read" || failc "archive: missing dir rc=$rc"
  rm -f "$tmp/arc/.offbox-carry.log"
  ARCHIVE_DIR="$tmp/arc" READER_LISTING="$tmp/arc/box-set.txt" archive_section >/dev/null 2>&1; rc=$?
  [ "$rc" = 3 ] && pass "archive: a missing carry log is a failed read" || failc "archive: missing log rc=$rc"

  echo
  if [ "$fail" = 0 ]; then echo "SELFTEST: all cases passed"; return 0; fi
  echo "SELFTEST: $fail case(s) failed"; return 1
}

main(){
  local mode="" expect=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --selftest) mode="selftest" ;;
      --expect) shift; expect="${1:-}" ;;
      --public-url) shift; PUBLIC_URL="${1:-}" ;;
      -h|--help) sed -n '2,60p' "$0"; exit 0 ;;
      *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
    shift
  done
  if [ "$mode" = "selftest" ]; then selftest; exit $?; fi
  [ -n "$expect" ] || { echo "usage: $0 --selftest | --expect <full-build-id>" >&2; exit 2; }

  echo "== QUEUE =="
  queue_section "$ALERT_SCRIPT" "$ALERT_DIR_DEFAULT"
  echo "== PM2 =="
  pm2_section
  echo "== HASHES =="
  hashes_section
  echo "== ROUTES =="
  routes_section
  echo "== BUILD =="
  build_section "$expect"
  echo "== ARCHIVE SET =="
  archive_section
  echo "== END =="
  if [ "$FAILED_READ" = 1 ]; then echo "VERDICT read failed (see READ FAILED above)"; exit 3; fi
  if [ "$EXC" -gt 0 ]; then echo "VERDICT $EXC exception(s)"; exit 1; fi
  echo "VERDICT clean"
  exit 0
}

main "$@"

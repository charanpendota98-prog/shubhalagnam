#!/usr/bin/env bash
# Route capture and compare, for the pages where an unintended change is a legal or trust
# problem rather than a design choice.
#
# A flip used to have no answer to "did /terms change?" except reading the changed-file list
# and hoping the page was not in it. This records the public text of a named set of routes
# before the flip and checks them after, so the answer is a measurement.
#
#   mv-capture-routes.sh capture <base-url> <build-id> [route...]
#   mv-capture-routes.sh compare <base-url> <build-id> [route...]
#   mv-capture-routes.sh prices  <base-url> [route...]
#   mv-capture-routes.sh --selftest
#
# WHAT IS COMPARED, and why it is not the bytes.
# The first real run of the byte-equality version failed 10 of 10 on a flip where nothing a
# reader sees had changed. Three things move on every rebuild and none of them is content:
#   1. the build id, 40 hex characters, on every page;
#   2. content-hashed asset names, on every page;
#   3. the RSC module table on /, /en, /safety and /en/privacy, where a new build registers one
#      extra client chunk and references it as $L2d, shifting the row table by 43 bytes net.
# A guard that fails on all of those teaches the operator to explain a red away, which is the
# habit it exists to prevent. So this compares:
#   - status, strictly;
#   - the VISIBLE TEXT: script, style and noscript blocks removed entirely (which removes the
#     RSC payload and the module table with it), tags stripped, entities decoded, the build id
#     and any hex hash of 12+ characters masked, whitespace collapsed.
# A page that changes a sentence changes the hash. A page that only changed its build id,
# its asset names or its module numbering does not.
#
# capture writes one line per route to $CAPTURE_DIR/route-text-<build-id>.txt:
#   <status>\t<bytes>\t<text-len>\t<text-sha256>\t<route>
# bytes are recorded for the operator's eye and are never compared.
# compare exits 1 naming every route whose status or normalised text changed, and drops both
# normalised texts in $CAPTURE_DIR/mismatch-<build-id>-<route>.txt for reading. A route that
# could not be fetched is a difference, not a pass.
#
# EXPECTED CHANGES, SO THE FLIP CAN TELL A DECISION FROM AN ACCIDENT.
# compare reads an expectations file when EXPECT_FILE is set: one route per line, tab separated,
# route then the reason it is allowed to change. A CHANGED route listed there prints EXPECTED and
# does NOT fail; a CHANGED route not listed fails closed. The file is keyed by the release being
# deployed ($CAPTURE_DIR/expectations-<new build>.txt, which mv-flip.sh passes), because the
# decision belongs to the release, not to the flip. A route listed with no reason is treated as
# undeclared: an exclusion nobody had to justify is the hole this guard would otherwise leave.
#
# PRICES MODE, FOR THE ONE PAGE WHOSE BYTES ARE NEVER STABLE. /pricing measured 130,567 bytes at
# capture and 130,390 ten minutes later on the SAME colour, because the plan block re-renders with
# live counts. Text comparison can never pass there, so /pricing is declared in the expectations
# file and this mode gives it a check of its own instead of a silent exclusion: every route must
# answer 200, carry visible text, and still carry a price marker. A page that lost its prices
# fails here even though it is excluded from the text comparison.
#
# --selftest builds a synthetic pair on two loopback ports and asserts all four outcomes: an
# unchanged page passes, a one-word same-length change fails and names the route, the same change
# declared in an expectations file passes as EXPECTED, and a page that lost its price marker fails
# the prices mode. It also asserts the harness can pass, so a broken compare cannot look like a
# guard that works.
#
# The flip calls capture before the old colour is touched (old colour serving) and compare after
# the page gate and before the old backend stops (new colour serving). If a release is meant to
# change a page, declare it in the expectations file with its reason.
set -u
CAPTURE_DIR="${CAPTURE_DIR:-/home/ubuntu/route-captures}"
DEFAULT_ROUTES="/ /en /terms /en/terms /privacy /en/privacy /safety /en/safety /pricing /en/pricing"
fail(){ echo "capture: $*" >&2; exit 2; }

# normalise: reads the html file $1 -> prints "<sha256>\t<text-len>"; writes the normalised
# text to $2 when given. The body is passed as a PATH, not on stdin, because the python program
# itself arrives on stdin.
normalise(){
  python3 -c '
import sys, re, hashlib, html as H
body_path = sys.argv[1]
out_path = sys.argv[2] if len(sys.argv) > 2 else ""
raw = open(body_path, encoding="utf-8", errors="replace").read()
s = re.sub(r"(?is)<script\b[^>]*>.*?</script>", " ", raw)
s = re.sub(r"(?is)<style\b[^>]*>.*?</style>", " ", s)
s = re.sub(r"(?is)<noscript\b[^>]*>.*?</noscript>", " ", s)
s = re.sub(r"(?s)<!--.*?-->", " ", s)
s = re.sub(r"(?s)<[^>]*>", " ", s)
s = H.unescape(s)
s = re.sub(r"\b[0-9a-fA-F]{40}\b", "BUILDID", s)
s = re.sub(r"\b[0-9a-fA-F]{12,}\b", "HASH", s)
s = re.sub(r"\s+", " ", s).strip()
if out_path:
    try:
        open(out_path, "w", encoding="utf-8").write(s)
    except OSError:
        pass
print(hashlib.sha256(s.encode("utf-8")).hexdigest(), len(s), sep="\t")
' "$1" "${2:-}"
}

fetch_body(){ # fetch_body <route> <body-out> -> "<status>\t<bytes>"
  local route="$1" body="$2" status bytes
  status=$(curl -s -m 20 -o "$body" -w '%{http_code}' "${BASE%/}${route}" 2>/dev/null) || status="000"
  bytes=$(wc -c < "$body" 2>/dev/null | tr -d ' ')
  printf '%s\t%s' "$status" "${bytes:-0}"
}

status_only(){ # status_only <route> -> the status, no body kept: all a non-200 route can tell you
  local route="$1" status
  status=$(curl -s -m 20 -o /dev/null -w '%{http_code}' "${BASE%/}${route}" 2>/dev/null) || status="000"
  printf '%s' "$status"
}

# ONE NORMALISER FOR THE WHOLE RUN. The normalise is ~0.5 ms a page; the process is the cost, and
# at 113 routes twice a flip the spawns measured 58.6 s on the box (0.52 s a route for the pair).
# The rules below are the SAME SIX rewrites, the same two masks and the same sha over the same
# string as normalise() above - the only change is that the interpreter is paid for once.
# stdin: "<route>\t<body path>\t<text out path, may be empty>"; stdout: "<route>\t<len>\t<sha>".
batch_normalise(){
  python3 -c '
import sys, re, hashlib, html as H
for line in sys.stdin:
    line = line.rstrip("\n")
    if not line:
        continue
    parts = line.split("\t")
    route = parts[0]
    body_path = parts[1] if len(parts) > 1 else ""
    out_path = parts[2] if len(parts) > 2 else ""
    try:
        raw = open(body_path, encoding="utf-8", errors="replace").read()
    except OSError:
        print("%s\t0\t" % route); continue
    s = re.sub(r"(?is)<script\b[^>]*>.*?</script>", " ", raw)
    s = re.sub(r"(?is)<style\b[^>]*>.*?</style>", " ", s)
    s = re.sub(r"(?is)<noscript\b[^>]*>.*?</noscript>", " ", s)
    s = re.sub(r"(?s)<!--.*?-->", " ", s)
    s = re.sub(r"(?s)<[^>]*>", " ", s)
    s = H.unescape(s)
    s = re.sub(r"\b[0-9a-fA-F]{40}\b", "BUILDID", s)
    s = re.sub(r"\b[0-9a-fA-F]{12,}\b", "HASH", s)
    s = re.sub(r"\s+", " ", s).strip()
    if out_path:
        try:
            open(out_path, "w", encoding="utf-8").write(s)
        except OSError:
            pass
    print("%s\t%d\t%s" % (route, len(s), hashlib.sha256(s.encode("utf-8")).hexdigest()))
'
}

# expectations: route -> reason, from EXPECT_FILE. Empty when unset or absent.
declare -A EXPECTED=()
load_expectations(){
  local e_route e_reason
  [ -n "${EXPECT_FILE:-}" ] || return 0
  [ -f "$EXPECT_FILE" ] || { echo "capture: EXPECT_FILE=$EXPECT_FILE does not exist; treating every change as undeclared"; return 0; }
  while IFS=$'\t' read -r e_route e_reason || [ -n "${e_route:-}" ]; do
    case "${e_route:-}" in ''|'#'*) continue ;; esac
    e_reason="${e_reason:-}"
    # strip a trailing CR, tolerate spaces instead of tabs, keep the reason text
    e_route=$(printf '%s' "$e_route" | tr -d '\r' | sed -e 's/[[:space:]]*$//')
    if [ -z "$e_reason" ]; then
      echo "capture: $e_route is listed in $EXPECT_FILE with no reason -> treated as UNDECLARED"
      continue
    fi
    EXPECTED["$e_route"]="$e_reason"
  done < "$EXPECT_FILE"
}

# STATUS DECLARATIONS: route -> the status it is allowed to answer, with a reason.
# A route that answers anything but 200 has no page body to compare. That is a fact about the route,
# not a pass: it is printed as NOT COMPARED on every run, and it FAILS unless it is declared here
# with a reason and the declared status still matches. Absent file means nothing is declared, which
# is the strict direction.
declare -A DECLARED_STATUS=()
load_status_declarations(){
  local s_route s_status s_reason
  [ -n "${STATUS_FILE:-}" ] || return 0
  [ -f "$STATUS_FILE" ] || { echo "capture: STATUS_FILE=$STATUS_FILE does not exist; every non-200 route will fail as undeclared"; return 0; }
  while IFS=$'\t' read -r s_route s_status s_reason || [ -n "${s_route:-}" ]; do
    case "${s_route:-}" in ''|'#'*) continue ;; esac
    s_route=$(printf '%s' "$s_route" | tr -d '\r')
    s_status=$(printf '%s' "${s_status:-}" | tr -d '\r' | tr -d ' ')
    s_reason=$(printf '%s' "${s_reason:-}" | tr -d '\r')
    if [ -z "$s_status" ] || [ -z "$s_reason" ]; then
      echo "capture: $s_route is listed in $STATUS_FILE without both a status and a reason -> treated as UNDECLARED"
      continue
    fi
    DECLARED_STATUS["$s_route"]="$s_status"
    DECLARED_REASON["$s_route"]="$s_reason"
  done < "$STATUS_FILE"
}
declare -A DECLARED_REASON=()

selftest(){
  local port_a port_b pid_a pid_b rc
  SELFTEST_TMP=$(mktemp -d) || fail "mktemp -d failed"
  tmp=$SELFTEST_TMP
  port_a=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
  port_b=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
  mkdir -p "$tmp/a" "$tmp/b" "$tmp/caps"
  cat > "$tmp/a/page.html" <<'HTML'
<html><head><title>Terms</title>
<script>self.__next_f.push([1,"build:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"])</script>
<link rel="stylesheet" href="/_next/static/css/0123456789abcdef.css"></head>
<body><h1>Terms of use</h1><p>We do not sell your data.</p><p>Plans from &#8377; 499 per month.</p></body></html>
HTML
  # SAME LENGTH one-word change (sell -> rent), a different build id and a different asset hash:
  # the change must be seen and the build id and asset hash must be masked away.
  sed -e 's/We do not sell your data/We do not rent your data/' \
      -e 's/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/' \
      -e 's/0123456789abcdef/fedcba9876543210/' "$tmp/a/page.html" > "$tmp/b/page.html"
  # a third page whose plan block is gone entirely: prices mode must catch it
  cat > "$tmp/b/noprice.html" <<'HTML2'
<html><head><title>Plans</title></head><body><h1>Plans</h1><p>Our plans are being updated and will appear here shortly.</p></body></html>
HTML2
  # a fourth page: the plan block is gone AND the marketing copy still says Free. This is the case
  # the old marker set passed, and it is here rather than described because a test that only names
  # the fix cannot show the hole existed.
  cat > "$tmp/b/freecopy.html" <<'HTML3'
<html><head><title>Plans</title></head><body><h1>Plans</h1><p>Free to join. Our plans are being updated and will appear here shortly.</p></body></html>
HTML3
  # A page with enough visible text to clear the thin floor, served identically by both colours:
  # the case that must PASS when the floor is on, so the floor cannot be a rule that fails everything.
  python3 - "$tmp/a/fat.html" "$tmp/b/fat.html" <<'FAT'
import sys
body = "<html><head><title>Safety</title></head><body><h1>Safety</h1><p>" + ("Keep your contact details private until you are ready. " * 8) + "</p></body></html>"
for path in sys.argv[1:]:
    open(path, "w").write(body)
FAT
  ( cd "$tmp/a" && exec python3 -m http.server "$port_a" --bind 127.0.0.1 >/dev/null 2>&1 ) & pid_a=$!
  ( cd "$tmp/b" && exec python3 -m http.server "$port_b" --bind 127.0.0.1 >/dev/null 2>&1 ) & pid_b=$!
  trap 'kill '"$pid_a"' '"$pid_b"' 2>/dev/null; rm -rf "${SELFTEST_TMP:-}"' EXIT
  local i=0
  while [ $i -lt 40 ]; do
    curl -s -m 2 -o /dev/null "http://127.0.0.1:$port_a/page.html" && break
    i=$((i+1)); sleep 0.1
  done
  local fails=0
  say(){ printf '%s\n' "$*"; }
  run_case(){ # name expected_rc actual_rc [must_contain]
    local name="$1" want="$2" got="$3" needle="${4:-}"
    if [ "$want" != "$got" ]; then
      say "SELFTEST FAIL: $name - expected exit $want, got $got"; fails=$((fails+1)); return 1
    fi
    if [ -n "$needle" ] && ! printf '%s' "$OUT" | grep -qF "$needle"; then
      say "SELFTEST FAIL: $name - exit $got was right but the output never named $needle"; fails=$((fails+1)); return 1
    fi
    say "SELFTEST OK: $name"
  }
  export CAPTURE_DIR="$tmp/caps"
  # THE FIXTURE PAGES ARE DELIBERATELY SHORT, so the thin floor is off for the cases that test text
  # comparison, and switched on for the two cases at the end that test the floor itself. A harness
  # that leaves it on here would be testing the floor in every case and the comparison in none.
  export MV_MIN_TEXT_ABS=0 MV_MIN_TEXT_RATIO=0

  OUT=$(BASE="http://127.0.0.1:$port_a" bash "$0" capture "http://127.0.0.1:$port_a" testbuild /page.html 2>&1); rc=$?
  run_case "capture writes a line for the route" 0 "$rc" "captured 1 routes"

  OUT=$(bash "$0" compare "http://127.0.0.1:$port_a" testbuild /page.html 2>&1); rc=$?
  run_case "an unchanged page passes (the harness can pass)" 0 "$rc" "compare OK"

  OUT=$(bash "$0" compare "http://127.0.0.1:$port_b" testbuild /page.html 2>&1); rc=$?
  run_case "a one-word same-length change FAILS and names the route" 1 "$rc" "CHANGED /page.html"

  printf '/page.html\tlegal wording approved for this release\n' > "$tmp/caps/expectations-testbuild.txt"
  OUT=$(EXPECT_FILE="$tmp/caps/expectations-testbuild.txt" bash "$0" compare "http://127.0.0.1:$port_b" testbuild /page.html 2>&1); rc=$?
  run_case "the same change DECLARED with a reason passes as EXPECTED" 0 "$rc" "EXPECTED /page.html"

  printf '/page.html\t\n' > "$tmp/caps/expectations-noreason.txt"
  OUT=$(EXPECT_FILE="$tmp/caps/expectations-noreason.txt" bash "$0" compare "http://127.0.0.1:$port_b" testbuild /page.html 2>&1); rc=$?
  run_case "a change listed with NO reason still fails closed" 1 "$rc" "UNDECLARED"

  OUT=$(bash "$0" prices "http://127.0.0.1:$port_a" /page.html 2>&1); rc=$?
  run_case "prices mode passes a page that still carries a price" 0 "$rc" "PRICES OK"

  OUT=$(bash "$0" prices "http://127.0.0.1:$port_b" /noprice.html 2>&1); rc=$?
  run_case "prices mode FAILS a page that lost its price marker" 1 "$rc" "PRICES FAIL"

  # The hole itself: no price anywhere, but the word Free still in the copy. Before the marker
  # required a digit this passed, which is the only reason the case exists.
  OUT=$(bash "$0" prices "http://127.0.0.1:$port_b" /freecopy.html 2>&1); rc=$?
  run_case "prices mode FAILS a page that lost its prices but still says Free" 1 "$rc" "PRICES FAIL"

  # THE FLOOR ITSELF. An unchanged page is exactly the case a two-colour comparison cannot see: if
  # both colours serve a 200 with almost no text, the hashes match and the old code printed OK. With
  # the floor on, that page fails, and a page with real text still passes.
  OUT=$(MV_MIN_TEXT_ABS=200 MV_MIN_TEXT_RATIO=0 bash "$0" compare "http://127.0.0.1:$port_a" testbuild /page.html 2>&1); rc=$?
  run_case "a thin 200 that is UNCHANGED still FAILS (an empty shell compares equal)" 1 "$rc" "THIN /page.html"

  OUT=$(BASE="http://127.0.0.1:$port_a" bash "$0" capture "http://127.0.0.1:$port_a" fatbuild /fat.html 2>&1); rc=$?
  OUT=$(MV_MIN_TEXT_ABS=200 MV_MIN_TEXT_RATIO=60 bash "$0" compare "http://127.0.0.1:$port_a" fatbuild /fat.html 2>&1); rc=$?
  run_case "a page with real text passes with the floor on" 0 "$rc" "compare OK"

  if [ "$fails" -eq 0 ]; then
    say "SELFTEST PASS: 10 of 10 cases"
    return 0
  fi
  say "SELFTEST FAIL: $fails case(s) failed"
  return 1
}

if [ "${1:-}" = "--selftest" ]; then
  selftest
  exit $?
fi

MODE="${1:-}"; shift || true
BASE=""; BUILD=""
case "$MODE" in
  capture|compare) BASE="${1:-}"; BUILD="${2:-}"; shift 2 2>/dev/null || shift $# ;;
  statuses)        BUILD="${1:-}"; shift 2>/dev/null || true ;;
  prices)          BASE="${1:-}"; shift || true ;;
  *) fail "usage: mv-capture-routes.sh capture|compare <base-url> <build-id> [route...] | prices <base-url> [route...] | --selftest" ;;
esac
case "$MODE" in prices|statuses) ;; *) [ -n "$BASE" ] || fail "no base url" ;; esac
if [ "$MODE" != "prices" ]; then
  [ -n "$BUILD" ] || fail "no build id"
fi
ROUTES="${*:-$DEFAULT_ROUTES}"
FILE="$CAPTURE_DIR/route-text-$BUILD.txt"
mkdir -p "$CAPTURE_DIR" 2>/dev/null || fail "cannot create $CAPTURE_DIR"
command -v python3 >/dev/null || fail "python3 is required for the normaliser"

if [ "$MODE" = capture ]; then
  work=$(mktemp -d) || fail "mktemp -d failed"
  trap 'rm -rf "$work"' EXIT
  STATUS_FILE="${STATUS_FILE:-$CAPTURE_DIR/status-$BUILD.txt}"
  load_status_declarations
  cap_bad=0; n=0
  : > "$work/order"
  for r in $ROUTES; do
    n=$((n+1))
    declared="${DECLARED_STATUS[$r]:-}"
    if [ -n "$declared" ]; then
      # A DECLARED NON-200 ROUTE HAS NO BODY TO KEEP. Its status is the whole measurement, and
      # fetching the redirect body only to normalise it is the cost this pass exists to remove.
      st=$(status_only "$r")
      if [ "$st" = "000" ]; then
        echo "capture: could not fetch $r from $BASE (curl failed or timed out); refusing to write a baseline that does not contain it" >&2
        cap_bad=$((cap_bad+1)); continue
      fi
      printf '%s\t0\t-\t%s\n' "$st" "$r" >> "$work/order"
      continue
    fi
    body="$work/b$n"
    read -r st by < <(fetch_body "$r" "$body")
    case "$st" in
      000|'')
        # A CAPTURE THAT DID NOT READ THE OLD COLOUR CANNOT BE COMPARED AGAINST, and a "000" line
        # compares equal to a "000" line at compare time - the same unfetchable route on both
        # colours would read as unchanged. Refuse here, before the flip touches anything.
        echo "capture: could not fetch $r from $BASE (curl failed or timed out); refusing to write a baseline that does not contain it" >&2
        cap_bad=$((cap_bad+1)); continue ;;
    esac
    printf '%s\t%s\t%s\t%s\n' "$st" "$by" "$body" "$r" >> "$work/order"
  done
  if [ "$cap_bad" -gt 0 ]; then
    fail "$cap_bad route(s) could not be captured; no baseline written"
  fi
  # one interpreter for every page in the run
  awk -F'\t' '$3 != "-" {printf "%s\t%s\t\n", $4, $3}' "$work/order" | batch_normalise > "$work/text"
  declare -A CAP_T=() CAP_H=()
  while IFS=$'\t' read -r r tl th; do CAP_T["$r"]="$tl"; CAP_H["$r"]="$th"; done < "$work/text"
  : > "$FILE.tmp"
  while IFS=$'\t' read -r st by body r; do
    if [ "$body" = "-" ]; then
      printf '%s\t%s\t0\t-\t%s\n' "$st" "$by" "$r" >> "$FILE.tmp"
    else
      printf '%s\t%s\t%s\t%s\t%s\n' "$st" "$by" "${CAP_T[$r]}" "${CAP_H[$r]}" "$r" >> "$FILE.tmp"
    fi
  done < "$work/order"
  mv "$FILE.tmp" "$FILE"
  echo "captured $(wc -l < "$FILE") routes for $BUILD -> $FILE (status, bytes, visible-text length, visible-text sha256)"
  exit 0
fi

if [ "$MODE" = prices ]; then
  # A MARKER MUST NOT MATCH WITHOUT A NUMBER. This default used to be
  #   ₹|Rs\.|Rs |INR|Free
  # and the bare word Free is the hole: a /pricing page whose plan block vanished entirely still
  # passes the marker test if "Free" appears anywhere in its visible text, which ordinary marketing
  # copy ("Free to join") supplies. The 40-character floor does not save it - the marketing copy is
  # what keeps the page over that floor. /pricing is the one route whose bytes never hold still, so
  # this check is the only thing standing in for it, and it was the one place where the guard would
  # silently not guard.
  # So the default is a currency token ADJACENT TO A DIGIT, in either order, which a price has and
  # marketing copy does not. A longer word list would not fix it; the shape is the fix.
  # THE COST, named rather than discovered: a page that lists only a free plan now fails this check,
  # because "Free" on its own cannot be told from marketing copy. If /pricing ever becomes a
  # free-only page, name that case here instead of widening the marker back.
  # AND WHAT THE FAILURE LOOKS LIKE FROM THE OPERATOR'S SIDE, so this comment is read before the
  # page is debugged: a real plan priced as a bare number with no currency token ("499", not
  # "₹499") also fails, with "PRICES FAIL <route>: no price marker in the visible text (looked for:
  # ...)". THAT IS A MARKER PROBLEM, NOT A PRICING PROBLEM. Before treating it as a broken page,
  # read the captured text and check whether the plan block is present and the price is simply
  # bare; if it is, the marker needs that shape added, which is a one-line change to the default,
  # not a reason to widen it back to a word.
  MARKERS="${MV_PRICE_MARKERS:-(₹|Rs\.?|INR)[[:space:]]*[0-9]|[0-9][[:space:]]*(₹|Rs\.?|INR)}"
  MIN_TEXT="${MV_PRICE_MIN_TEXT:-40}"
  pfails=0; ptotal=0
  for r in $ROUTES; do
    ptotal=$((ptotal+1))
    body=$(mktemp) || fail "mktemp failed"
    text=$(mktemp) || fail "mktemp failed"
    status=$(curl -s -m 20 -o "$body" -w '%{http_code}' "${BASE%/}${r}" 2>/dev/null) || status="000"
    normalise "$body" "$text" >/dev/null
    tlen=$(wc -c < "$text" | tr -d ' ')
    if [ "$status" != "200" ]; then
      echo "PRICES FAIL $r: status $status, expected 200"; pfails=$((pfails+1))
    elif [ "$tlen" -lt "$MIN_TEXT" ]; then
      echo "PRICES FAIL $r: only $tlen characters of visible text, the plan block is not there"; pfails=$((pfails+1))
    elif ! grep -Eq "$MARKERS" "$text"; then
      echo "PRICES FAIL $r: no price marker in the visible text (looked for: $MARKERS)"; pfails=$((pfails+1))
    else
      echo "PRICES OK $r: 200, $tlen chars of visible text, a price marker is present"
    fi
    rm -f "$body" "$text"
  done
  if [ "$pfails" -gt 0 ]; then
    echo "PRICES FAILED: $pfails of $ptotal routes"
    exit 1
  fi
  echo "PRICES OK: $ptotal route(s) still render with prices"
  exit 0
fi

# statuses: print the declarations a capture needs, one per route that is not a 200 page.
# The declarations are a review artefact, not a formality: this prints every non-200 route with the
# status it answered and an empty reason, and the flip refuses until each line carries a reason and
# the status still matches. A route that is missing from the printed list is a route that will be
# compared as a page.
if [ "$MODE" = statuses ]; then
  [ -f "$FILE" ] || fail "no capture for $BUILD at $FILE; capture first"
  n=0
  while IFS=$'\t' read -r s_status _b _t _h s_route; do
    [ "$s_status" = "200" ] && continue
    printf '%s\t%s\t\n' "$s_route" "$s_status"
    n=$((n+1))
  done < "$FILE"
  echo "# $n route(s) answered something other than 200; fill the third column with why, save as $CAPTURE_DIR/status-$BUILD.txt, and the flip will compare the rest" >&2
  exit 0
fi

# compare
[ -f "$FILE" ] || fail "no capture for $BUILD at $FILE; capture before the flip, not after"
load_expectations
STATUS_FILE="${STATUS_FILE:-$CAPTURE_DIR/status-$BUILD.txt}"
load_status_declarations
work=$(mktemp -d) || fail "mktemp -d failed"
trap 'rm -rf "$work"' EXIT
diff_count=0
total=0
notcomp=0

# A ROUTE THE CAPTURE DOES NOT HOLD IS NOT A ROUTE THAT PASSED. The decision loop below walks the
# capture file, so a route missing from it used to be invisible rather than failed.
captured_routes=$(cut -f5 "$FILE")
for r in $ROUTES; do
  if ! printf '%s\n' "$captured_routes" | grep -qxF -- "$r"; then
    printf 'UNCOMPARED %s: no capture line for it, so nothing was compared\n' "$r"
    diff_count=$((diff_count+1)); total=$((total+1))
  fi
done

# PHASE 1, fetch the new colour once per route. Declared non-200 routes get a status-only request:
# they have no body to compare, and their status is the whole measurement.
declare -A NST=() NT=() NH=() NOUT=()
: > "$work/manifest"
n=0
while IFS=$'\t' read -r c_status _c_bytes _c_tlen _c_thash c_route; do
  declared="${DECLARED_STATUS[$c_route]:-}"
  if [ -n "$declared" ] && [ "$declared" = "$c_status" ]; then
    NST["$c_route"]=$(status_only "$c_route")
    continue
  fi
  n=$((n+1))
  body="$work/n$n"
  read -r st _by < <(fetch_body "$c_route" "$body")
  NST["$c_route"]="$st"; NOUT["$c_route"]="$work/t$n"
  printf '%s\t%s\t%s\n' "$c_route" "$body" "$work/t$n" >> "$work/manifest"
done < "$FILE"

# PHASE 2, one interpreter for every page that was fetched.
batch_normalise < "$work/manifest" > "$work/text"
while IFS=$'\t' read -r r tl th; do NT["$r"]="$tl"; NH["$r"]="$th"; done < "$work/text"

# PHASE 3, the decisions, in capture order.
while IFS=$'\t' read -r c_status c_bytes c_tlen c_thash c_route; do
  total=$((total+1))
  safe=$(printf '%s' "$c_route" | tr '/' '_')
  mismatch="$CAPTURE_DIR/mismatch-$BUILD-$safe.now.txt"
  n_status="${NST[$c_route]:-000}"
  declared="${DECLARED_STATUS[$c_route]:-}"

  if [ -n "$declared" ] && [ "$declared" = "$c_status" ]; then
    if [ "$n_status" != "$c_status" ]; then
      if [ -n "${EXPECTED[$c_route]:-}" ]; then
        printf 'EXPECTED %s: status %s -> %s, declared in %s - %s\n' \
          "$c_route" "$c_status" "$n_status" "${EXPECT_FILE:-the expectations file}" "${EXPECTED[$c_route]}"
      else
        printf 'CHANGED %s: status %s -> %s on a route declared non-200 in %s\n' \
          "$c_route" "$c_status" "$n_status" "$STATUS_FILE"
        diff_count=$((diff_count+1))
      fi
      continue
    fi
    notcomp=$((notcomp+1))
    printf 'NOT COMPARED %s: both colours answer %s, declared in %s - %s\n' \
      "$c_route" "$c_status" "$STATUS_FILE" "${DECLARED_REASON[$c_route]}"
    continue
  fi

  if [ "$n_status" = "000" ]; then
    printf 'UNCOMPARED %s: could not fetch the new colour (curl failed or timed out)\n' "$c_route"
    diff_count=$((diff_count+1)); continue
  fi
  n_tlen="${NT[$c_route]:-0}"; n_thash="${NH[$c_route]:-}"

  if [ "$n_status" = "$c_status" ] && [ "$c_status" != "200" ]; then
    notcomp=$((notcomp+1))
    printf 'NOT COMPARED %s: both colours answer %s, so there is no page body to compare, and %s does not declare it\n' \
      "$c_route" "$c_status" "$STATUS_FILE"
    diff_count=$((diff_count+1))
    continue
  fi

  # A 200 THAT SERVES NOTHING IS NOT A PAGE THAT PASSED. Comparing two colours catches CHANGE and
  # never EMPTINESS: a route that bakes an empty shell on both colours compares equal and reads
  # green. The floor is absolute plus a share of what the old colour served, and a release that
  # really means to shrink a page declares it in the expectations file like any other change.
  # WHAT IT DOES NOT CATCH: a page that keeps its navigation and footer and loses only its body
  # while staying above both floors. On the prerendered set the page gate's per-route byte floor is
  # the check for that class; on the visitor-copy routes outside it, nothing is.
  if [ "$n_status" = "200" ]; then
    thin_abs="${MV_MIN_TEXT_ABS:-200}"
    thin_ratio="${MV_MIN_TEXT_RATIO:-60}"
    thin_floor=$(( c_tlen * thin_ratio / 100 ))
    [ "$thin_abs" -gt "$thin_floor" ] && thin_floor=$thin_abs
    if [ "$n_tlen" -lt "$thin_floor" ]; then
      if [ -n "${EXPECTED[$c_route]:-}" ]; then
        printf 'THIN %s: %s characters of visible text, floor %s (old colour served %s), declared in %s - %s\n' \
          "$c_route" "$n_tlen" "$thin_floor" "$c_tlen" "${EXPECT_FILE:-the expectations file}" "${EXPECTED[$c_route]}"
      else
        printf 'THIN %s: %s characters of visible text, floor %s (old colour served %s); a 200 that serves an empty or stripped body is not a page that passed\n' \
          "$c_route" "$n_tlen" "$thin_floor" "$c_tlen"
        diff_count=$((diff_count+1)); continue
      fi
    fi
  fi

  if [ "$n_status" != "$c_status" ] || [ "$n_thash" != "$c_thash" ]; then
    if [ -n "${EXPECTED[$c_route]:-}" ]; then
      printf 'EXPECTED %s: changed and declared in %s - %s\n' \
        "$c_route" "${EXPECT_FILE:-the expectations file}" "${EXPECTED[$c_route]}"
      printf '        status %s -> %s, visible text %s -> %s chars\n' "$c_status" "$n_status" "$c_tlen" "$n_tlen"
      [ -n "${NOUT[$c_route]:-}" ] && cp -f "${NOUT[$c_route]}" "$mismatch" 2>/dev/null
      continue
    fi
    diff_count=$((diff_count+1))
    if [ "$n_status" != "$c_status" ]; then
      printf 'CHANGED %s: status %s -> %s (visible text %s -> %s chars)\n' \
        "$c_route" "$c_status" "$n_status" "$c_tlen" "$n_tlen"
    else
      printf 'CHANGED %s: status %s, visible text %s -> %s chars, sha %s -> %s\n' \
        "$c_route" "$c_status" "$c_tlen" "$n_tlen" "${c_thash:0:12}" "${n_thash:0:12}"
    fi
    if [ -n "${NOUT[$c_route]:-}" ]; then
      cp -f "${NOUT[$c_route]}" "$mismatch" 2>/dev/null && printf '        text written to %s\n' "$mismatch"
    fi
  else
    rm -f "$mismatch"
  fi
done < "$FILE"

if [ "$diff_count" -gt 0 ]; then
  echo "COMPARE FAILED: $diff_count of $total route(s) changed, served an empty or stripped body, could not be fetched, or answered a non-200 status nobody declared"
  exit 1
fi
echo "compare OK: $total routes compared ($notcomp of them declared non-200, no page body to compare)"

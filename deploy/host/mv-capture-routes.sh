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

fetch(){ # fetch <route> [outfile] -> "<status>\t<bytes>\t<textlen>\t<texthash>"
  local route="$1" out="${2:-}" body status bytes norm tlen thash
  body=$(mktemp) || fail "mktemp failed"
  status=$(curl -s -m 20 -o "$body" -w '%{http_code}' "${BASE%/}${route}" 2>/dev/null) || status="000"
  bytes=$(wc -c < "$body" | tr -d ' ')
  if [ -n "$out" ]; then
    norm=$(normalise "$body" "$out")
  else
    norm=$(normalise "$body" "")
  fi
  thash=$(printf '%s' "$norm" | cut -f1); tlen=$(printf '%s' "$norm" | cut -f2)
  rm -f "$body"
  printf '%s\t%s\t%s\t%s' "$status" "$bytes" "$tlen" "$thash"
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

  # THE STALE DECLARATION: the same expectations file that passed above, compared against a page
  # that did NOT change. Nothing is wrong with the page; the LIST is wrong, and it must fail rather
  # than pass quietly, because a list that declares changes nobody made is a list nobody reads.
  OUT=$(EXPECT_FILE="$tmp/caps/expectations-testbuild.txt" bash "$0" compare "http://127.0.0.1:$port_a" testbuild /page.html 2>&1); rc=$?
  run_case "a declared change that did NOT happen fails as STALE" 1 "$rc" "STALE /page.html"

  OUT=$(bash "$0" prices "http://127.0.0.1:$port_a" /page.html 2>&1); rc=$?
  run_case "prices mode passes a page that still carries a price" 0 "$rc" "PRICES OK"

  OUT=$(bash "$0" prices "http://127.0.0.1:$port_b" /noprice.html 2>&1); rc=$?
  run_case "prices mode FAILS a page that lost its price marker" 1 "$rc" "PRICES FAIL"

  # The hole itself: no price anywhere, but the word Free still in the copy. Before the marker
  # required a digit this passed, which is the only reason the case exists.
  OUT=$(bash "$0" prices "http://127.0.0.1:$port_b" /freecopy.html 2>&1); rc=$?
  run_case "prices mode FAILS a page that lost its prices but still says Free" 1 "$rc" "PRICES FAIL"

  if [ "$fails" -eq 0 ]; then
    say "SELFTEST PASS: 9 of 9 cases"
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
  prices)          BASE="${1:-}"; shift || true ;;
  *) fail "usage: mv-capture-routes.sh capture|compare <base-url> <build-id> [route...] | prices <base-url> [route...] | --selftest" ;;
esac
[ -n "$BASE" ] || fail "no base url"
if [ "$MODE" != "prices" ]; then
  [ -n "$BUILD" ] || fail "no build id"
fi
ROUTES="${*:-$DEFAULT_ROUTES}"
FILE="$CAPTURE_DIR/route-text-$BUILD.txt"
mkdir -p "$CAPTURE_DIR" 2>/dev/null || fail "cannot create $CAPTURE_DIR"
command -v python3 >/dev/null || fail "python3 is required for the normaliser"

if [ "$MODE" = capture ]; then
  : > "$FILE.tmp"
  for r in $ROUTES; do
    printf '%s\t%s\n' "$(fetch "$r")" "$r" >> "$FILE.tmp"
  done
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

# compare
[ -f "$FILE" ] || fail "no capture for $BUILD at $FILE; capture before the flip, not after"
load_expectations
diff_count=0
total=0
# Which declarations actually happened. A declared route that turns out NOT to have changed is a
# stale declaration - somebody maintained the list without looking at the diff - and it fails in
# the same way, and for the same reason, as an undeclared change. Tracked here, judged after the
# loop, because only then is it known which declarations were used.
declare -A DECLARED_HIT=()
while IFS=$'\t' read -r c_status c_bytes c_tlen c_thash c_route; do
  total=$((total+1))
  safe=$(printf '%s' "$c_route" | tr '/' '_')
  now=$(fetch "$c_route" "$CAPTURE_DIR/mismatch-$BUILD-$safe.now.txt")
  n_status=$(printf '%s' "$now" | cut -f1); n_bytes=$(printf '%s' "$now" | cut -f2)
  n_tlen=$(printf '%s' "$now" | cut -f3); n_thash=$(printf '%s' "$now" | cut -f4)
  if [ "$n_status" != "$c_status" ] || [ "$n_thash" != "$c_thash" ]; then
    if [ -n "${EXPECTED[$c_route]:-}" ]; then
      printf 'EXPECTED %s: changed and declared in %s - %s\n' \
        "$c_route" "${EXPECT_FILE:-the expectations file}" "${EXPECTED[$c_route]}"
      printf '        status %s -> %s, visible text %s -> %s chars; text written to %s\n' \
        "$c_status" "$n_status" "$c_tlen" "$n_tlen" "$CAPTURE_DIR/mismatch-$BUILD-$safe.now.txt"
      DECLARED_HIT[$c_route]=1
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
    printf '        text written to %s\n' "$CAPTURE_DIR/mismatch-$BUILD-$safe.now.txt"
  else
    rm -f "$CAPTURE_DIR/mismatch-$BUILD-$safe.now.txt"
  fi
done < "$FILE"
# A DECLARATION THAT DID NOT HAPPEN IS ALSO A FAILURE, and for the same reason as an undeclared
# change: it means the list was maintained without reading the diff. It also covers a route declared
# in the file but not captured at all, which is a claim nobody measured.
stale_count=0
for r in "${!EXPECTED[@]}"; do
  [ -n "${DECLARED_HIT[$r]:-}" ] && continue
  stale_count=$((stale_count+1))
  printf 'STALE %s: declared in %s (%s) but nothing changed on it\n' \
    "$r" "${EXPECT_FILE:-the expectations file}" "${EXPECTED[$r]}"
done
if [ "$stale_count" -gt 0 ]; then
  echo "COMPARE FAILED: $stale_count declared change(s) did not happen; a declaration that did not happen is a stale list, not a safe one"
  exit 1
fi
if [ "$diff_count" -gt 0 ]; then
  echo "COMPARE FAILED: $diff_count of $total routes changed in what a reader sees"
  exit 1
fi
echo "compare OK: all $total routes unchanged in status and visible text"

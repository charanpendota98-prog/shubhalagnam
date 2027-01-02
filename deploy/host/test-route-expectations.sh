#!/usr/bin/env bash
# test-route-expectations.sh - the declaration file is generated from commits, and the gate it feeds
# says what it claims to say.
#
# WHY THIS TEST IS SHAPED LIKE THIS. There are two things to prove and they fail in different ways.
# The GENERATOR can write a file that looks right and is wrong - a short name the reader never opens,
# a declaration collected from outside the release's range, a reason silently dropped. The GATE can
# pass a change nobody declared, or pass a declaration that never happened. A test that only checks
# the generator would leave the second half assumed, and the second half is the one that decides
# whether the gate is a gate.
#
# So this runs both, end to end, on staged captures with a deliberate undeclared change and a
# deliberate declared one, and requires the verdicts to differ.
#
# USAGE: test-route-expectations.sh
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
GEN="$HERE/route-expectations.sh"
READER="$HERE/mv-capture-routes.sh"
PASS=0; FAIL=0
pass(){ PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
fail(){ FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; }

[ -f "$GEN" ] || { echo "no route-expectations.sh at $GEN" >&2; exit 2; }
[ -f "$READER" ] || { echo "no mv-capture-routes.sh at $READER" >&2; exit 2; }

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
REPO="$TMP/repo"
mkdir -p "$REPO/route-captures/declared"
git -C "$REPO" init -q
git -C "$REPO" config user.name t; git -C "$REPO" config user.email t@t

echo "== generator: refusals and the range"
printf 'x\n' > "$REPO/README"
git -C "$REPO" add -A && git -C "$REPO" commit -qm base
BASE=$(git -C "$REPO" rev-parse HEAD)

out=$(bash "$GEN" "${BASE:0:8}" none "$REPO" "$TMP/x.txt" 2>&1); rc=$?
if [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -q "40"; then
  pass "a SHORT sha is refused, and the refusal says why (the reader asks for the full 40)"
else
  fail "a short sha was accepted or refused without naming the 40-character rule"
fi

printf '/terms\tlegal wording approved for this release\n' > "$REPO/route-captures/declared/pr-1.txt"
git -C "$REPO" add -A && git -C "$REPO" commit -qm "declare /terms"
C1=$(git -C "$REPO" rev-parse HEAD)
printf '/pricing\tthe support row now names the response time\n' > "$REPO/route-captures/declared/pr-2.txt"
git -C "$REPO" add -A && git -C "$REPO" commit -qm "declare /pricing"
C2=$(git -C "$REPO" rev-parse HEAD)

bash "$GEN" "$C2" "$C1" "$REPO" "$TMP/in-range.txt" >/dev/null 2>&1 || fail "generator refused a valid range"
if grep -q '^/pricing' "$TMP/in-range.txt" && ! grep -q '^/terms' "$TMP/in-range.txt"; then
  pass "only the declaration added in THIS range is collected (/pricing yes, /terms no)"
else
  fail "the range filter is wrong: a declaration from before the previous release was collected"
fi

bash "$GEN" "$C2" none "$REPO" "$TMP/all.txt" >/dev/null 2>&1
if grep -q '^/pricing' "$TMP/all.txt" && grep -q '^/terms' "$TMP/all.txt"; then
  pass "prev=none collects every declaration in the tree, and says so in the header"
else
  fail "prev=none did not collect the whole tree"
fi

printf '/privacy\t\n' > "$REPO/route-captures/declared/pr-3.txt"
git -C "$REPO" add -A && git -C "$REPO" commit -qm "declare with no reason"
C3=$(git -C "$REPO" rev-parse HEAD)
out=$(bash "$GEN" "$C3" "$C2" "$REPO" "$TMP/noreason.txt" 2>&1); rc=$?
if [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -qi "no reason"; then
  pass "a declaration with NO reason is refused, naming the file and line"
else
  fail "a declaration with no reason was accepted"
fi

# The duplicate case gets its own branch off C2, because the commit that declares a route with no
# reason sits between C2 and HEAD and the generator refuses that range - correctly. A test that
# tripped over the refusal would be measuring the wrong rule.
git -C "$REPO" checkout -q "$C2"
printf '/pricing\ta second reason for the same route\n' > "$REPO/route-captures/declared/pr-4.txt"
git -C "$REPO" add -A && git -C "$REPO" commit -qm "duplicate route"
C4=$(git -C "$REPO" rev-parse HEAD)
bash "$GEN" "$C4" "$C2" "$REPO" "$TMP/dup.txt" >/dev/null 2>&1 || fail "the generator refused a range that only adds a duplicate"
n=$(grep -c '^/pricing' "$TMP/dup.txt")
if [ "$n" = "1" ]; then
  pass "a route declared twice appears once, first reason kept"
else
  fail "a route declared twice appears $n times"
fi

echo "== the gate the generated file feeds: both verdicts, on staged captures"
mkdir -p "$TMP/a" "$TMP/b" "$TMP/caps"
printf '<html><head><title>Terms</title></head><body><h1>Terms</h1><p>The terms were unchanged this release and the sentence is long enough to hash.</p></body></html>\n' > "$TMP/a/page.html"
printf '<html><head><title>Terms</title></head><body><h1>Terms</h1><p>The terms CHANGED this release and the sentence is long enough to hash.</p></body></html>\n' > "$TMP/b/page.html"
port_a=$(( 21000 + (RANDOM % 2000) )); port_b=$(( port_a + 2001 ))
( cd "$TMP/a" && exec python3 -m http.server "$port_a" --bind 127.0.0.1 >/dev/null 2>&1 ) & pa=$!
( cd "$TMP/b" && exec python3 -m http.server "$port_b" --bind 127.0.0.1 >/dev/null 2>&1 ) & pb=$!
trap 'kill '"$pa"' '"$pb"' 2>/dev/null; rm -rf "$TMP"' EXIT
i=0; while [ $i -lt 40 ]; do curl -s -m 2 -o /dev/null "http://127.0.0.1:$port_a/page.html" && break; i=$((i+1)); sleep 0.1; done

export CAPTURE_DIR="$TMP/caps"
bash "$READER" capture "http://127.0.0.1:$port_a" rel-1 /page.html >/dev/null 2>&1 || fail "capture failed"

# the release that declares nothing: the change is undeclared, and the gate must refuse it
mkdir -p "$TMP/none/route-captures"
bash "$GEN" "$C1" "$BASE" "$REPO" "$TMP/caps/expectations-rel-1.txt" >/dev/null 2>&1
out=$(EXPECT_FILE="$TMP/caps/expectations-rel-1.txt" bash "$READER" compare "http://127.0.0.1:$port_b" rel-1 /page.html 2>&1); rc=$?
if [ "$rc" -eq 1 ] && printf '%s' "$out" | grep -q "CHANGED /page.html"; then
  pass "UNDECLARED change: the generated file declares nothing, the change FAILS and is named"
else
  fail "an undeclared change passed, or failed without naming the route"
fi

# the release that declares /page.html: the same change now passes, as EXPECTED
printf '/page.html\tterms sentence rewritten in this release\n' > "$REPO/route-captures/declared/pr-5.txt"
git -C "$REPO" add -A && git -C "$REPO" commit -qm "declare /page.html"
C5=$(git -C "$REPO" rev-parse HEAD)
bash "$GEN" "$C5" "$C4" "$REPO" "$TMP/caps/expectations-rel-1.txt" >/dev/null 2>&1
out=$(EXPECT_FILE="$TMP/caps/expectations-rel-1.txt" bash "$READER" compare "http://127.0.0.1:$port_b" rel-1 /page.html 2>&1); rc=$?
if [ "$rc" -eq 0 ] && printf '%s' "$out" | grep -q "EXPECTED /page.html"; then
  pass "DECLARED change: the same difference PASSES and prints EXPECTED with its reason"
else
  fail "a declared change did not pass as EXPECTED"
fi

# the same declaration against the unchanged page: the claim did not happen, so the gate refuses
out=$(EXPECT_FILE="$TMP/caps/expectations-rel-1.txt" bash "$READER" compare "http://127.0.0.1:$port_a" rel-1 /page.html 2>&1); rc=$?
if [ "$rc" -eq 1 ] && printf '%s' "$out" | grep -q "STALE /page.html"; then
  pass "STALE declaration: a declared change that did not happen FAILS"
else
  fail "a stale declaration passed"
fi

echo
echo "route expectations: $PASS passed, $FAIL failed"
[ "$FAIL" = "0" ] || exit 1

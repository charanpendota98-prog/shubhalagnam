#!/usr/bin/env bash
# test-premove-caddy-assertion.sh - the flip refuses BEFORE it edits Caddy when the live file is not
# exactly the old pair.
#
# WHAT THIS CAN AND CANNOT PROVE. It cannot run the flip: the flip stops and starts colours on a live
# box, and no test belongs anywhere near that. It proves the two halves that can be proved here.
#
#   1. BEHAVIOUR. The exact command line the flip runs - mv-postflip-checks.sh caddy-ports with the
#      OLD pair and CADDYFILE pointing at the live file - refuses a file carrying a third upstream
#      and accepts the old pair. Cases run against real files with the real instrument, not fakes.
#
#   2. ORDER. In mv-flip.sh the assertion appears before the sed that substitutes ports, and it is
#      given the OLD pair rather than the new one. Proved against the real file AND against a mutant
#      built from it with the assertion removed: an ordering check that passes against a file with no
#      assertion in it is decoration, and this one is required to fail on the mutant.
#
# USAGE: test-premove-caddy-assertion.sh
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
FLIP="$HERE/mv-flip.sh"
CHECKS="$HERE/mv-postflip-checks.sh"
PASS=0; FAIL=0
pass(){ PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
fail(){ FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; }

[ -f "$FLIP" ] || { echo "no mv-flip.sh at $FLIP" >&2; exit 2; }
[ -f "$CHECKS" ] || { echo "no mv-postflip-checks.sh at $CHECKS" >&2; exit 2; }

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

OF=3048; OB=8038; NF=3046; NB=8036

printf ':80 {\n  reverse_proxy localhost:%s\n  reverse_proxy localhost:%s\n}\n' "$OF" "$OB" > "$TMP/good.caddy"
printf ':80 {\n  reverse_proxy localhost:%s\n  reverse_proxy localhost:%s\n}\n:81 {\n  reverse_proxy localhost:3050\n}\n' "$OF" "$OB" > "$TMP/third.caddy"
printf ':80 {\n  reverse_proxy localhost:%s\n  reverse_proxy localhost:%s\n}\n' "$NF" "$NB" > "$TMP/moved.caddy"

echo "== behaviour: the flip's own command line, run against real files"
if CADDYFILE="$TMP/good.caddy" bash "$CHECKS" caddy-ports "$OF" "$OB" >/dev/null 2>&1; then
  pass "old pair only is accepted"
else
  fail "old pair only was refused - the assertion would block every ordinary flip"
fi

if CADDYFILE="$TMP/third.caddy" bash "$CHECKS" caddy-ports "$OF" "$OB" >"$TMP/third.out" 2>&1; then
  fail "a third upstream (3050) was ACCEPTED - this is the case the assertion exists for"
else
  pass "a third upstream is refused"
fi
if grep -q "3050" "$TMP/third.out"; then
  pass "the refusal names the offending port (3050)"
else
  fail "the refusal does not name 3050, so the operator learns nothing from it"
fi

if CADDYFILE="$TMP/moved.caddy" bash "$CHECKS" caddy-ports "$OF" "$OB" >/dev/null 2>&1; then
  fail "a file already on the NEW pair was accepted as if it were the old pair"
else
  pass "a file already on the new pair is refused (the old pair is required, not merely allowed)"
fi

order_ok(){
  local f="$1" a s
  a=$(grep -n 'mv-postflip-checks.sh caddy-ports "\$OF_PORT" "\$OB_PORT"' "$f" | head -1 | cut -d: -f1)
  s=$(grep -n 'sudo sed -i "s|reverse_proxy localhost:${OB_PORT}' "$f" | head -1 | cut -d: -f1)
  [ -n "$a" ] && [ -n "$s" ] && [ "$a" -lt "$s" ]
}

echo "== order: the assertion precedes the substitution, and is given the OLD pair"
if order_ok "$FLIP"; then
  pass "in mv-flip.sh the pre-move assertion is before the sed that substitutes ports"
else
  fail "in mv-flip.sh the pre-move assertion is missing or does not precede the substitution"
fi

echo "== the same check against a mutant built from the real file, which it must fail"
sed '/mv-postflip-checks.sh caddy-ports "\$OF_PORT" "\$OB_PORT"/d' "$FLIP" > "$TMP/mutant.sh"
if cmp -s "$FLIP" "$TMP/mutant.sh"; then
  fail "could not build the mutant - the line was not found, so nothing was proved"
elif order_ok "$TMP/mutant.sh"; then
  fail "the ordering check PASSED on a file with the assertion deleted: it is decoration"
else
  pass "the ordering check fails on the mutant, so it is reading the real line"
fi

echo
echo "pre-move caddy assertion: $PASS passed, $FAIL failed"
[ "$FAIL" = "0" ] || exit 1

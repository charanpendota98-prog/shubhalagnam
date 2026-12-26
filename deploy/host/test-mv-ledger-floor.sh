#!/usr/bin/env bash
# Proves the ledger floor in both directions, because a checker that refuses everything passes a
# test that only proves the refusal.
#
#   1. ledger has lines, target cannot replay   -> REFUSES, and the message names the count, the
#                                                  target and both options
#   2. the SAME target, ledger empty            -> PASSES (the fresh-install case)
#   3. the SAME target, ledger file absent      -> PASSES
#   4. ledger has lines, target CAN replay      -> PASSES
#   5. ledger has lines, target has no main.py  -> REFUSES (it cannot be shown to replay)
#
# Run: bash deploy/host/test-mv-ledger-floor.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/mv-ledger-floor.sh"

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
PASS=0
FAIL=0
ok()  { PASS=$((PASS+1)); echo "  OK   $1"; }
bad() { FAIL=$((FAIL+1)); echo "  FAIL $1"; [ -n "${2:-}" ] && echo "       $2"; }

OLD_BUILD="$WORK/back-old"
NEW_BUILD="$WORK/back-new"
mkdir -p "$OLD_BUILD" "$NEW_BUILD"
printf 'def boot():\n    pass\n' > "$OLD_BUILD/main.py"
printf 'def boot():\n    ERASURE_LEDGER.replay(DB_USERS, _erase_account_now)\n' > "$NEW_BUILD/main.py"

STATE="$WORK/state"
mkdir -p "$STATE/erasure"
LEDGER="$STATE/erasure/ledger.jsonl"
printf '{"tsap_id":"MV-ONE","erased_at":"2026-12-24T00:00:00"}\n' > "$LEDGER"

echo "1. a ledger with lines and a build that cannot replay"
if out=$(ledger_floor_check "$OLD_BUILD" "$STATE" "shipping deadbeef" "deadbeef" 2>&1); then
  bad "it refused" "$out"
else
  ok "it refused"
  case "$out" in
    *"1 line(s)"*) ok "the refusal names the ledger's line count" ;;
    *) bad "the refusal names the ledger's line count" "$out" ;;
  esac
  case "$out" in
    *deadbeef*) ok "the refusal names the target" ;;
    *) bad "the refusal names the target" "$out" ;;
  esac
  case "$out" in
    *"bfd735e6"*) ok "the refusal names the first build that can replay" ;;
    *) bad "the refusal names the first build that can replay" "$out" ;;
  esac
  case "$out" in
    *"data-protection decision"*) ok "the refusal says discarding is a data-protection decision" ;;
    *) bad "the refusal says discarding is a data-protection decision" "$out" ;;
  esac
fi

echo "2. the same build, ledger empty"
: > "$LEDGER"
if out=$(ledger_floor_check "$OLD_BUILD" "$STATE" "shipping deadbeef" "deadbeef" 2>&1); then
  ok "an empty ledger lets the same build through"
  case "$out" in
    *empty*) ok "and says why" ;;
    *) bad "and says why" "$out" ;;
  esac
else
  bad "an empty ledger lets the same build through" "$out"
fi

echo "3. the same build, no ledger file at all"
rm -f "$LEDGER"
if ledger_floor_check "$OLD_BUILD" "$STATE" "shipping deadbeef" "deadbeef" >/dev/null 2>&1; then
  ok "an absent ledger lets the same build through"
else
  bad "an absent ledger lets the same build through"
fi

echo "4. a ledger with lines and a build that can replay"
printf '{"tsap_id":"MV-TWO","erased_at":"2026-12-24T00:00:00"}\n' > "$LEDGER"
if out=$(ledger_floor_check "$NEW_BUILD" "$STATE" "shipping cafe1234" "cafe1234" 2>&1); then
  ok "a replaying build is let through"
  case "$out" in
    *replays*) ok "and says it replays them" ;;
    *) bad "and says it replays them" "$out" ;;
  esac
else
  bad "a replaying build is let through" "$out"
fi

echo "5. a ledger with lines and a target with no main.py"
mkdir -p "$WORK/empty-build"
if ledger_floor_check "$WORK/empty-build" "$STATE" "shipping 0000" "0000" >/dev/null 2>&1; then
  bad "a build with no main.py is refused"
else
  ok "a build with no main.py is refused"
fi

echo "6. both deploy paths call the floor, and call it before they act"
for pair in "../build/build-release.sh:# 7. swap the trees into place" "./mv-flip.sh:write_marker starting false"; do
  script="${pair%%:*}"; marker="${pair#*:}"
  if [ ! -f "$HERE/$script" ]; then
    bad "$script exists"
    continue
  fi
  call_line=$(grep -n 'ledger_floor_check' "$HERE/$script" | head -1 | cut -d: -f1)
  marker_line=$(grep -n "$marker" "$HERE/$script" | head -1 | cut -d: -f1)
  if [ -n "$call_line" ]; then
    ok "$(basename "$script") calls the floor"
  else
    bad "$(basename "$script") calls the floor"
  fi
  if [ -n "$call_line" ] && [ -n "$marker_line" ] && [ "$call_line" -lt "$marker_line" ]; then
    ok "$(basename "$script") asks before it acts"
  else
    bad "$(basename "$script") asks before it acts" "floor at ${call_line:-none}, action at ${marker_line:-none}"
  fi
done

echo
echo "$PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ] || exit 1

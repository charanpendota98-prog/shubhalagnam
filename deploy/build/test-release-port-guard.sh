#!/usr/bin/env bash
# test-release-port-guard.sh - the cases that decide the backend port.
#
# The one that matters is case 2: a previous release on 8038 must carry 8038 forward. The old
# script wrote 8027 for it, and every health signal said that had worked.
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# The guard is RUN by something the gate executes, and `source deploy/build/release-port-guard.sh`
# is the line gate-parity counts - a repo-relative path in command position, not a variable. The
# fallback covers running this file from anywhere else.
if [ -f deploy/build/release-port-guard.sh ]; then
  source deploy/build/release-port-guard.sh
else
  . "$HERE/release-port-guard.sh"
fi

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
pass=0; fail=0

env_with(){ printf 'export name=manavivaha-backend-%s\nexport PORT=%s\nexport RELEASE_ID=abc\n' "$1" "$2" > "$TMP/run-api.env"; }

check(){ # <label> <expected-rc> <expected-port-or-empty> <prev-env> [explicit] [eco]
  local label="$1" want_rc="$2" want="$3" got rc
  resolve_back_port "$4" "${5:-}" "${6:-}"; rc=$?; got="$resolved_port"
  if [ "$rc" = "$want_rc" ] && [ "$got" = "$want" ]; then
    pass=$((pass+1)); printf 'ok   %s\n' "$label"
  else
    fail=$((fail+1)); printf 'FAIL %s (rc %s want %s, port "%s" want "%s") reason: %s\n' \
      "$label" "$rc" "$want_rc" "$got" "$want" "$port_reason"
  fi
}

env_with 6be6cd4a 8036
check "a previous release on 8036 carries 8036 forward"        0 8036 "$TMP/run-api.env"

env_with 7ae5462a 8038
check "a previous release on 8038 carries 8038, not 8027"      0 8038 "$TMP/run-api.env"
check "the old default 8027 is refused, not written"           1 ""   "$TMP/run-api.env" 8027
check "an explicit BACK_PORT equal to the running one is fine" 0 8038 "$TMP/run-api.env" 8038

printf 'export name=manavivaha-backend-x\nexport RELEASE_ID=abc\n' > "$TMP/noport.env"
check "an env with no PORT line is refused, never defaulted"   1 ""   "$TMP/noport.env"
check "an env with no PORT line is refused even with BACK_PORT" 1 ""  "$TMP/noport.env" 8036

check "a missing run-api.env is refused"                       1 ""   "$TMP/absent.env"

env_with 6be6cd4a 8036
check "a declared port move with the eco agreeing is accepted" 0 8040 "$TMP/run-api.env" 8040 8040
check "a declared move the eco contradicts is refused"         1 ""   "$TMP/run-api.env" 8040 8036
check "a move with no eco statement is refused"                1 ""   "$TMP/run-api.env" 8040

printf 'export PORT=0\n' > "$TMP/zero.env"
check "PORT=0 is not a port"                                   1 ""   "$TMP/zero.env"
printf 'export PORT=99999\n' > "$TMP/high.env"
check "PORT=99999 is not a port"                               1 ""   "$TMP/high.env"
printf 'export PORT= 8036\n' > "$TMP/space.env"
check "a PORT line with a leading space is not read as a port" 1 ""   "$TMP/space.env"

env_with 6be6cd4a 8036
check "a non-numeric BACK_PORT is refused"                     1 ""   "$TMP/run-api.env" http

# the reason must name the two numbers, so the operator does not have to go and find them
env_with 7ae5462a 8038
resolve_back_port "$TMP/run-api.env" 8027 >/dev/null 2>&1
case "$port_reason" in
  *8027*8038*) pass=$((pass+1)); printf 'ok   the refusal names both ports (8027 and 8038)\n' ;;
  *) fail=$((fail+1)); printf 'FAIL the refusal does not name both ports: %s\n' "$port_reason" ;;
esac

printf '\ncases: %s  failed: %s\n' "$((pass+fail))" "$fail"
[ "$fail" = "0" ]

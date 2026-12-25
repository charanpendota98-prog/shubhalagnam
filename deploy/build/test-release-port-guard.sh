#!/usr/bin/env bash
# test-release-port-guard.sh - the cases that decide the backend port.
#
# The two that matter: a build with BACK_PORT unset must refuse rather than write 8027 (the 24 Dec
# 14:05 refusal), and an explicit BACK_PORT that disagrees with the new colour's eco must refuse
# naming both numbers. The previous release's env is deliberately NOT a source: it holds the
# SERVING colour's port, and a flip puts the new colour on the other one.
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

eco(){ # <file> <port-json-fragment>
  printf '{"apps":[{"name":"manavivaha-backend-x","env":{"PORT":%s,"BACKEND_URL":"http://127.0.0.1:3038"}}]}\n' "$2" > "$1"
}

check(){ # <label> <want-rc> <want-port> [explicit] [eco-path]
  local label="$1" want_rc="$2" want="$3" rc
  resolve_back_port "${4:-}" "${5:-}"; rc=$?
  if [ "$rc" = "$want_rc" ] && [ "$resolved_port" = "$want" ]; then
    pass=$((pass+1)); printf 'ok   %s\n' "$label"
  else
    fail=$((fail+1)); printf 'FAIL %s (rc %s want %s, port "%s" want "%s") reason: %s\n' \
      "$label" "$rc" "$want_rc" "$resolved_port" "$want" "$port_reason"
  fi
}

eco "$TMP/eco-8038.json" 8038
check "BACK_PORT unset and an eco on 8038 gives 8038"          0 8038 "" "$TMP/eco-8038.json"
check "an explicit BACK_PORT matching the eco is accepted"     0 8038 8038 "$TMP/eco-8038.json"
check "an explicit BACK_PORT the eco contradicts is refused"   1 ""   8036 "$TMP/eco-8038.json"
check "the old default 8027 is refused against a real eco"     1 ""   8027 "$TMP/eco-8038.json"

eco "$TMP/eco-8036.json" 8036
check "a colour on 8036 derives 8036, not the serving port"    0 8036 "" "$TMP/eco-8036.json"

eco "$TMP/eco-str.json" '"8038"'
check "a PORT written as a JSON string is read as a number"    0 8038 "" "$TMP/eco-str.json"

check "BACK_PORT unset with no eco at all refuses"             1 ""   "" ""
check "BACK_PORT unset with an eco path that is missing refuses" 1 "" "" "$TMP/absent.json"
check "an explicit BACK_PORT with no eco is accepted"          0 8036 8036 ""
check "an explicit BACK_PORT with a missing eco is accepted"   0 8036 8036 "$TMP/absent.json"

printf 'not json at all\n' > "$TMP/junk.json"
check "a malformed eco is treated as absent, explicit still wins" 0 8036 8036 "$TMP/junk.json"
check "a malformed eco with BACK_PORT unset refuses"           1 ""   "" "$TMP/junk.json"

printf '{"apps":[{"name":"x","env":{"BACKEND_URL":"http://127.0.0.1:3038"}}]}\n' > "$TMP/noport.json"
check "an eco with no PORT with BACK_PORT unset refuses"        1 ""   "" "$TMP/noport.json"

eco "$TMP/zero.json" 0
check "an eco saying PORT=0 is refused"                        1 ""   "" "$TMP/zero.json"
eco "$TMP/high.json" 99999
check "an eco saying PORT=99999 is refused"                    1 ""   "" "$TMP/high.json"
eco "$TMP/str-bad.json" '"http"'
check "an eco saying PORT=\"http\" is refused"                 1 ""   "" "$TMP/str-bad.json"

check "a non-numeric BACK_PORT is refused"                     1 ""   http "$TMP/eco-8038.json"
check "BACK_PORT=0 is refused"                                 1 ""   0 "$TMP/eco-8038.json"

printf '{"apps":[{"env":{"PORT":8036}},{"env":{"PORT":8038}}]}\n' > "$TMP/two.json"
check "the first app in the eco is the backend"                0 8036 "" "$TMP/two.json"

# the refusal has to name both numbers, or the operator has to go and find them
resolve_back_port 8027 "$TMP/eco-8038.json" >/dev/null 2>&1
case "$port_reason" in
  *8027*8038*) pass=$((pass+1)); printf 'ok   the disagreement names both ports (8027 and 8038)\n' ;;
  *) fail=$((fail+1)); printf 'FAIL the refusal does not name both ports: %s\n' "$port_reason" ;;
esac
# and the unset case has to name what to do about it
resolve_back_port "" "" >/dev/null 2>&1
case "$port_reason" in
  *BACK_PORT*eco*) pass=$((pass+1)); printf 'ok   the unset refusal names the eco and the variable\n' ;;
  *) fail=$((fail+1)); printf 'FAIL the unset refusal is not actionable: %s\n' "$port_reason" ;;
esac

printf '\ncases: %s  failed: %s\n' "$((pass+fail))" "$fail"
[ "$fail" = "0" ]

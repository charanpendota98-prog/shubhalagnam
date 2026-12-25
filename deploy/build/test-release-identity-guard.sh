#!/usr/bin/env bash
# test-release-identity-guard.sh - the app pm2 starts must be the app the release wrote.
#
# The case that matters is the third: the eco names one app and the release writes another, and the
# build must stop rather than ship a colour running under a name the flip does not manage.
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# `source deploy/build/release-identity-guard.sh` in command position is the line gate-parity counts.
if [ -f deploy/build/release-identity-guard.sh ]; then
  source deploy/build/release-identity-guard.sh
else
  . "$HERE/release-identity-guard.sh"
fi

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
pass=0; fail=0

env_named(){ printf 'export name=%s\nexport PORT=8038\nexport RELEASE_ID=%s\n' "$1" "${2:-baade1d2}" > "$TMP/run-api.env"; }
eco_named(){ printf '{"apps":[{"name":"%s","env":{"PORT":8038}}]}\n' "$1" > "$TMP/eco.json"; }

check(){ # <label> <want-rc> <want-name> [env] [eco] [expected]
  local label="$1" want_rc="$2" want="$3" rc
  resolve_app_name "${4:-}" "${5:-}" "${6:-}"; rc=$?
  if [ "$rc" = "$want_rc" ] && [ "$resolved_name" = "$want" ]; then
    pass=$((pass+1)); printf 'ok   %s\n' "$label"
  else
    fail=$((fail+1)); printf 'FAIL %s (rc %s want %s, name "%s" want "%s") reason: %s\n' \
      "$label" "$rc" "$want_rc" "$resolved_name" "$want" "$name_reason"
  fi
}

env_named manavivaha-backend-baade1d2
eco_named  manavivaha-backend-baade1d2
check "the eco and the release name the same app"               0 manavivaha-backend-baade1d2 "$TMP/run-api.env" "$TMP/eco.json" manavivaha-backend-baade1d2
check "and with no expected name given"                        0 manavivaha-backend-baade1d2 "$TMP/run-api.env" "$TMP/eco.json"

eco_named manavivaha-backend-7ae5462a
check "an eco naming another release's app is refused"         1 "" "$TMP/run-api.env" "$TMP/eco.json"
case "$name_reason" in
  *baade1d2*) a=yes ;; *) a=no ;;
esac
case "$name_reason" in
  *7ae5462a*) b=yes ;; *) b=no ;;
esac
if [ "$a" = yes ] && [ "$b" = yes ]; then
  pass=$((pass+1)); printf 'ok   the refusal carries both app names\n'
else
  fail=$((fail+1)); printf 'FAIL the refusal does not name both apps: %s\n' "$name_reason"
fi

eco_named manavivaha-backend-baade1d2
check "no eco at all still accepts the written name"           0 manavivaha-backend-baade1d2 "$TMP/run-api.env" "$TMP/absent.json"
check "no eco path given at all still accepts it"              0 manavivaha-backend-baade1d2 "$TMP/run-api.env"

printf 'not json\n' > "$TMP/junk.json"
check "a malformed eco does not invent a disagreement"         0 manavivaha-backend-baade1d2 "$TMP/run-api.env" "$TMP/junk.json"
printf '{"apps":[{"env":{"PORT":8038}}]}\n' > "$TMP/noname.json"
check "an eco with no name is noted, not treated as a clash"   0 manavivaha-backend-baade1d2 "$TMP/run-api.env" "$TMP/noname.json"

printf 'export PORT=8038\n' > "$TMP/noname.env"
check "an env with no name line is refused"                    1 "" "$TMP/noname.env"
check "a missing run-api.env is refused"                       1 "" "$TMP/absent.env"

env_named manavivaha-backend-baade1d2
check "an env naming a different release is refused"           1 "" "$TMP/run-api.env" "" manavivaha-backend-00000000

env_named ""
check "an empty name is refused"                               1 "" "$TMP/run-api.env"

printf '{"apps":[{"name":"manavivaha-backend-a"},{"name":"manavivaha-backend-b"}]}\n' > "$TMP/two.json"
env_named manavivaha-backend-a
check "the first app in the eco is the one pm2 starts"         0 manavivaha-backend-a "$TMP/run-api.env" "$TMP/two.json"

printf '\ncases: %s  failed: %s\n' "$((pass+fail))" "$fail"
[ "$fail" = "0" ]

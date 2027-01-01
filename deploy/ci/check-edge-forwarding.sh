#!/usr/bin/env bash
# THE EDGE MUST KEEP TELLING THE APPLICATION WHO THE VISITOR IS.
#
# backend/hardening.py classifies a request as our own server when the peer is loopback
# AND no X-Forwarded-For arrived; that class gets a 600-a-minute tripwire allowance
# instead of a visitor's 20. Caddy adds X-Forwarded-For to everything it forwards by
# default, so the application is safe only while nothing in the edge config removes it.
#
# If a candidate ever stops adding it, every visitor classifies as server and the
# anonymous allowance silently becomes 600 a minute: no error, no log line, a public
# limit that no longer binds. The person editing the Caddyfile will not be reading
# hardening.py, so the rule lives here, where the edit happens.
#
# usage: bash deploy/ci/check-edge-forwarding.sh [candidate ...]   (default: deploy/caddy/Caddyfile*)
set -uo pipefail

if [ "$#" -gt 0 ]; then
  files=("$@")
else
  shopt -s nullglob
  files=(deploy/caddy/Caddyfile*)
fi
[ "${#files[@]}" -gt 0 ] || { echo "FAIL: no Caddyfile candidate found to check"; exit 1; }

fail=0
for f in "${files[@]}"; do
  case "$f" in *.md) continue ;; esac

  # 1. trusted_proxies changes which peer addresses Caddy believes, and with it what it
  #    writes into X-Forwarded-For. The application's own allow-list is the one that
  #    decides trust; the edge must not add a second opinion.
  if grep -qE "^[[:space:]]*trusted_proxies([[:space:]]|$)" "$f"; then
    echo "FAIL $f: trusted_proxies is set - it changes the forwarding chain the application reads"
    fail=1
  fi
  if grep -qE "^[[:space:]]*servers[[:space:]]*\{" "$f" && grep -qE "trusted_proxies" "$f"; then
    echo "FAIL $f: a servers block sets trusted_proxies"
    fail=1
  fi

  # 2. A header_up that removes the header, or overwrites it with something that is not
  #    the client address, breaks the same dependency.
  if grep -qE "header_up[[:space:]]+-X-Forwarded-For" "$f"; then
    echo "FAIL $f: header_up removes X-Forwarded-For"
    fail=1
  fi
  if grep -qiE "header_up[[:space:]]+X-Forwarded-For[[:space:]]+(\\{remote\\}|\\{http\\.)" "$f"; then
    echo "FAIL $f: header_up overwrites X-Forwarded-For with the proxy's own address"
    fail=1
  fi

  # 3. The /api handle has to exist and has to come before the catch-all: the built
  #    frontend's /api rewrite names the CI runner's port, so this handle is the only
  #    route from a visitor to the backend.
  api_line=$(grep -nE "^[[:space:]]*handle[[:space:]]+/api(/\\*)?[[:space:]]*\\{" "$f" | head -1 | cut -d: -f1)
  catchall_line=$(grep -nE "^[[:space:]]*handle[[:space:]]*\\{" "$f" | head -1 | cut -d: -f1)
  if [ -z "$api_line" ]; then
    echo "FAIL $f: no handle for /api"
    fail=1
  elif [ -n "$catchall_line" ] && [ "$api_line" -gt "$catchall_line" ]; then
    echo "FAIL $f: the /api handle is below the catch-all (line $api_line vs $catchall_line)"
    fail=1
  fi

  [ "$fail" = 0 ] && echo "ok   $f: forwards the client address, terminates /api before the catch-all"
done

[ "$fail" = 0 ] || { echo; echo "The application's server rate class depends on X-Forwarded-For arriving (backend/hardening.py, server_side_request)."; exit 1; }

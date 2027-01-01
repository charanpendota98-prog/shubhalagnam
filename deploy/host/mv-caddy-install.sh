#!/usr/bin/env bash
# Install a Caddy config, but only one that names the colour that is actually live.
#
# The repo copy of Caddyfile.production hardcodes the ports of whichever colour it was
# written against. Copied blindly at a cutover after a blue/green flip it names stopped
# ports, which is a total outage rather than a partial one. So: every reverse_proxy port
# in the candidate must belong to an ONLINE pm2 app AND be listening right now, or this
# refuses before touching /etc/caddy.
#
# usage: mv-caddy-install.sh <candidate> [--dry-run]
set -uo pipefail
CAND="${1:?usage: mv-caddy-install.sh <candidate> [--dry-run]}"
DRY=0; [ "${2:-}" = "--dry-run" ] && DRY=1
say(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
die(){ echo "REFUSED: $*" >&2; exit 1; }
[ -f "$CAND" ] || die "no such candidate: $CAND"

ports=$(grep -oE "reverse_proxy[[:space:]]+localhost:[0-9]+" "$CAND" | grep -oE "[0-9]+$" | sort -u)
[ -n "$ports" ] || die "candidate has no reverse_proxy targets"

live=$(PM2_HOME=/home/ubuntu/.pm2 pm2 jlist | python3 -c "
import json,sys
for a in json.load(sys.stdin):
    e=a.get(\"pm2_env\",{})
    if e.get(\"status\")==\"online\":
        p=str(e.get(\"env\",{}).get(\"PORT\") or \"\")
        if p: print(p)
")
say "candidate ports: $(echo $ports | tr "\n" " ")| live pm2 ports: $(echo $live | tr "\n" " ")"
for p in $ports; do
  echo "$live" | grep -qx "$p" || die "port $p is named in the candidate but no ONLINE pm2 app reports it as its PORT"
  ss -ltn 2>/dev/null | grep -qE "[:.]$p[[:space:]]" || die "port $p is named in the candidate but nothing is listening on it"
done
say "every candidate port is an online app and listening"

# THE API HANDLE IS A DEPENDENCY, NOT A CONVENIENCE.
# The frontend's built /api rewrite names the CI runner's own port (8018), not
# this box's backend, so the only path from a visitor to the API is the handle
# that terminates /api here. A candidate without it installs cleanly and then
# answers every API call from a dead port while the pages still render. Refuse.
grep -qE "^[[:space:]]*handle[[:space:]]+/api(/\*)?[[:space:]]*\{" "$CAND" \
  || die "candidate has no handle for /api - the built frontend's /api rewrite points at the CI runner's port (8018), so this handle is the only route to the backend"
api_port=$(awk '/^[[:space:]]*handle[[:space:]]+\/api(\/\*)?[[:space:]]*\{/{f=1} f&&/reverse_proxy[[:space:]]+localhost:[0-9]+/{print; exit}' "$CAND" | grep -oE "localhost:[0-9]+" | cut -d: -f2)
[ -n "$api_port" ] || die "candidate has an /api handle with no reverse_proxy target"
say "candidate terminates /api -> localhost:$api_port"

# Order matters as much as presence: Caddy matches handle blocks top to bottom,
# so an /api handle sitting below the catch-all handle is never reached and the
# dependency above is unmet even though the text is there.
api_line=$(grep -nE "^[[:space:]]*handle[[:space:]]+/api(/\*)?[[:space:]]*\{" "$CAND" | head -1 | cut -d: -f1)
catchall_line=$(grep -nE "^[[:space:]]*handle[[:space:]]*\{" "$CAND" | head -1 | cut -d: -f1)
if [ -n "$catchall_line" ] && [ -n "$api_line" ] && [ "$api_line" -gt "$catchall_line" ]; then
  die "the /api handle is below the catch-all handle (line $api_line vs $catchall_line) - Caddy matches top to bottom, so /api would never reach the backend"
fi
say "the /api handle precedes the catch-all (line ${api_line:-none} vs ${catchall_line:-none})"

# The verifier runs batched crawler passes against the public host. A reload landing inside
# one turns a clean measurement into a mystery, so a sweep in progress blocks the install
# unless the operator says otherwise.
if [ "${MV_ALLOW_SWEEP:-0}" != "1" ]; then
  recent=$(sudo tail -300 /var/log/caddy/manavivaha-access.log 2>/dev/null | grep -cE "Googlebot|Twitterbot" || true)
  if [ "${recent:-0}" -gt 5 ]; then
    die "${recent} crawler requests in the last 300 access-log lines - a verifier sweep looks to be running; re-run when it is quiet or set MV_ALLOW_SWEEP=1"
  fi
  say "no verifier sweep in progress (${recent:-0} crawler requests in the last 300 lines)"
fi

sudo caddy validate --config "$CAND" >/tmp/caddy-validate.out 2>&1 || { cat /tmp/caddy-validate.out; die "caddy validate failed"; }
tail -1 /tmp/caddy-validate.out | sed "s/^/validate: /"

# WHAT WILL ACTUALLY RUN, not what the file says. The Caddyfile's own prose has already
# disagreed with the adapted config once (a comment says /metrics is reverse_proxied to
# the backend; caddy adapt says it resolves to a static_response). So the dependency is
# asserted against the adapted document: a reverse_proxy serving /api, no trusted_proxies
# anywhere, and no handler deleting or overwriting X-Forwarded-For.
ADAPTED=$(mktemp)
if sudo caddy adapt --config "$CAND" >"$ADAPTED" 2>/tmp/caddy-adapt.err; then
  if ! python3 deploy/ci/assert-adapted-edge.py "$ADAPTED"; then
    rm -f "$ADAPTED"
    die "the adapted config does not forward the visitor address or does not terminate /api (see above)"
  fi
  say "adapted config: /api terminated, no trusted_proxies, X-Forwarded-For untouched"
else
  cat /tmp/caddy-adapt.err >&2
  rm -f "$ADAPTED"
  die "caddy adapt failed - refusing to install a config that cannot be adapted"
fi
rm -f "$ADAPTED"

say "diff of candidate against the LIVE /etc/caddy/Caddyfile:"
diff /etc/caddy/Caddyfile "$CAND" | sed "s/^/  /" || true

[ "$DRY" = 1 ] && { say "dry run: nothing installed"; exit 0; }

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BAK="/etc/caddy/Caddyfile.before-$STAMP"
sudo cp /etc/caddy/Caddyfile "$BAK" || die "could not back up the live Caddyfile"
say "backup: $BAK"
say "ROLLBACK, one command: sudo cp $BAK /etc/caddy/Caddyfile && sudo systemctl reload caddy"
sudo cp "$CAND" /etc/caddy/Caddyfile || die "could not install the candidate"
sudo systemctl reload caddy || { say "reload FAILED -> restoring"; sudo cp "$BAK" /etc/caddy/Caddyfile; sudo systemctl reload caddy; die "reload failed; restored from $BAK"; }
say "reloaded"
ok=0
for i in $(seq 1 30); do
  h=$(curl -s -m 3 -o /dev/null -w "%{http_code}" https://manavivaha.in/healthz || echo 000)
  r=$(curl -s -m 5 -o /dev/null -w "%{http_code}" https://manavivaha.in/ || echo 000)
  [ "$h" = 200 ] && [ "$r" = 200 ] && { ok=1; break; }
  sleep 1
done
if [ "$ok" = 1 ]; then say "post-reload: /healthz 200 and / 200 within ${i}s"; exit 0; fi
say "post-reload FAILED (healthz=$h page=$r) -> restoring $BAK"
sudo cp "$BAK" /etc/caddy/Caddyfile
sudo systemctl reload caddy
say "restored; public now $(curl -s -m 5 -o /dev/null -w "%{http_code}" https://manavivaha.in/healthz)"
exit 1

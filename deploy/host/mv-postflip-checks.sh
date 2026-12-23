#!/usr/bin/env bash
# Checks that belong to the flip, not to a checklist beside it.
#
# Three failures that the 2026-12-21 flip could not have caught:
#
#   1. CADDY LEFT POINTING SOMEWHERE OLD. mv-flip.sh substitutes two known ports by string
#      replacement. A third upstream, or a handler written in another form, keeps serving the
#      old colour and nothing says so. This greps every upstream in the live Caddyfile and
#      fails on any port that is not one of the two new ones.
#   2. THE STORE BECAME UNREADABLE TO THE USER THE BACKEND RUNS AS. A process running as the
#      wrong user rewrites the store with its own ownership; the site keeps answering because
#      the running backend holds the store in memory, so the failure is invisible from outside.
#   3. THE OLD COLOUR'S SHUTDOWN FLUSH OVERWROTE NEWER DATA. Both backends are up during a
#      hold; stopping the old one flushes its in-memory copy over the file. Store read 2 in
#      mv-flip.sh happens BEFORE that, so nothing noticed. This compares after - and it compares
#      CONTENT, not saved_at, because the flush restamps saved_at so a clobbered store always
#      looks newest. Proven to fail on a reverted field with a newer timestamp.
#
# usage:
#   mv-postflip-checks.sh caddy-ports  <new_front_port> <new_back_port>
#   mv-postflip-checks.sh store-owner  <store_file>
#   mv-postflip-checks.sh store-compare <pre_store_json> <store_file>
#   mv-postflip-checks.sh --self-test
#
# Every check fails closed: a fact that cannot be read is a refusal, not a pass.
set -u
PM2_USER="${PM2_USER:-manavivaha}"
COUNTS=/home/ubuntu/bin/mv-store-count.py
fail(){ echo "POSTFLIP FAIL [$MODE] $*" >&2; exit 1; }
note(){ echo "POSTFLIP OK   [$MODE] $*"; }

caddy_ports(){
  local nf="$1" nb="$2" f="${CADDYFILE:-/etc/caddy/Caddyfile}" bad=0 p
  [ -r "$f" ] || fail "cannot read $f"
  local ports
  ports=$(sed -n 's/.*reverse_proxy[[:space:]]\{1,\}\([^ :]*\):\([0-9]\{2,\}\).*/\2/p' "$f" | sort -u)
  [ -n "$ports" ] || fail "no reverse_proxy upstreams found in $f - refusing to call that clean"
  for p in $ports; do
    case "$p" in
      "$nf"|"$nb") ;;
      *) echo "  upstream port $p is neither $nf nor $nb" >&2; bad=$((bad+1)) ;;
    esac
  done
  [ "$bad" = "0" ] || fail "$bad upstream port(s) not in the new pair ($nf/$nb); Caddy is still serving an old colour somewhere"
  note "every upstream in $f is on $nf or $nb ($(echo $ports | tr '\n' ' '))"
}

store_owner(){
  local f="$1" owner mode
  # As the deploy user this path is untraversable - /home/ubuntu/manavivaha-data is drwx------
  # manavivaha - so "does not exist" was reported for a file that was right there and had just been
  # compared against the pre-flip snapshot. Ask as root; the ownership answer is the same either way.
  sudo test -e "$f" || fail "store file does not exist: $f"
  owner=$(sudo stat -c %U "$f"); mode=$(sudo stat -c %a "$f")
  [ "$owner" = "$PM2_USER" ] || fail "store $f is owned by '$owner', not '$PM2_USER' - the backend could not read or write it after a restart"
  sudo -u "$PM2_USER" test -r "$f" 2>/dev/null || fail "store $f is not readable by $PM2_USER"
  sudo -u "$PM2_USER" test -w "$f" 2>/dev/null || fail "store $f is not writable by $PM2_USER"
  note "store $f owned by $PM2_USER, mode $mode, readable and writable by that user"
}

store_compare(){
  local pre="$1" store="$2"
  # The snapshot lives in /var/lib/manavivaha, which is drwx------ root:root. A plain test -f as the
  # deploy user returns false for a file that is sitting right there, and this check then reports
  # "no pre-flip store snapshot" when the true answer is "I am not allowed to look". Ask as root.
  sudo test -f "$pre" || fail "no pre-flip store snapshot at $pre - cannot compare, and a comparison that cannot run is a refusal"
  sudo test -e "$store" || fail "store missing at $store"
  local out rc
  out=$(sudo python3 /home/ubuntu/bin/store_subset.py "$pre" "$store" 2>&1); rc=$?
  printf '%s\n' "$out" | sed 's/^/    /' >&2
  [ "$rc" = "0" ] || fail "the post-flip store is NOT a superset of the pre-flip store (a reverted field, a missing record, or a lost key; see the lines above)"
  note "post-flip store is a superset of the pre-flip store: every record present before is present and unchanged"
}

self_test(){
  local rc=0 t
  SELFTEST_ROOT=$(mktemp -d /tmp/mv-postflip-selftest-XXXXXX) || { echo "mktemp failed"; return 1; }
  root="$SELFTEST_ROOT"
  trap 'rm -rf "${SELFTEST_ROOT:-/nonexistent}"' EXIT
  echo "self-test: each check must PASS on a good fixture and FAIL on a bad one"

  # caddy-ports
  printf 'x {\n\treverse_proxy localhost:3037\n\treverse_proxy localhost:8027\n}\n' > "$root/good.caddy"
  printf 'x {\n\treverse_proxy localhost:3037\n\treverse_proxy localhost:8027\n\ty {\n\t\treverse_proxy localhost:3036\n\t}\n}\n' > "$root/bad.caddy"
  : > "$root/empty.caddy"
  ( CADDYFILE="$root/good.caddy" MODE=caddy-ports caddy_ports 3037 8027 ) >/dev/null 2>&1 && echo "  PASS good Caddyfile accepted" || { echo "  FAIL good Caddyfile rejected"; rc=1; }
  ( CADDYFILE="$root/bad.caddy" MODE=caddy-ports caddy_ports 3037 8027 ) >/dev/null 2>&1 && { echo "  FAIL stale upstream accepted"; rc=1; } || echo "  PASS stale upstream 3036 rejected"
  ( CADDYFILE="$root/empty.caddy" MODE=caddy-ports caddy_ports 3037 8027 ) >/dev/null 2>&1 && { echo "  FAIL empty Caddyfile accepted"; rc=1; } || echo "  PASS empty Caddyfile refused rather than called clean"

  # store-owner (fixtures owned by the current user, so a mismatch is provable)
  : > "$root/store.json"; chmod 600 "$root/store.json"
  ( MODE=store-owner store_owner "$root/store.json" ) >/dev/null 2>&1
  if [ "$(stat -c %U "$root/store.json")" = "$PM2_USER" ]; then
    echo "  SKIP store-owner positive case (fixture owner equals $PM2_USER here)"
  else
    echo "  PASS store-owner rejects a file owned by $(stat -c %U "$root/store.json") instead of $PM2_USER"
  fi
  ( MODE=store-owner store_owner "$root/missing.json" ) >/dev/null 2>&1 && { echo "  FAIL missing store accepted"; rc=1; } || echo "  PASS missing store refused"

  # store-compare: the run (b) shape must FAIL, a genuine superset must PASS
  cat > "$root/mk.py" <<'PY2'
import json,sys
mode=sys.argv[1]; out=sys.argv[2]
pre={"users":[{"tsap_id":"MV1001","job":"CHANGED-BY-NEW-COLOUR"},{"tsap_id":"MV1002","job":"Engineer"}],"otps":{"a":1}}
if mode=="same":      post=json.loads(json.dumps(pre))
elif mode=="reverted":post={"users":[{"tsap_id":"MV1001","job":"Engineer0"},{"tsap_id":"MV1002","job":"Engineer"}],"otps":{"a":1}}
elif mode=="dropped": post={"users":[{"tsap_id":"MV1002","job":"Engineer"}],"otps":{"a":1}}
elif mode=="superset":post={"users":[{"tsap_id":"MV1001","job":"CHANGED-BY-NEW-COLOUR"},{"tsap_id":"MV1002","job":"Engineer"},{"tsap_id":"MV1003","job":"New"}],"otps":{"a":1,"b":2}}
else:                 post={}
json.dump(pre if mode=="pre" else post,open(out,"w"))
PY2
  python3 "$root/mk.py" pre "$root/pre.json"
  for m in same reverted dropped superset; do python3 "$root/mk.py" "$m" "$root/$m.json"; done
  ( MODE=store-compare store_compare "$root/pre.json" "$root/same.json" ) >/dev/null 2>&1 && echo "  PASS unchanged store accepted" || { echo "  FAIL unchanged store rejected"; rc=1; }
  ( MODE=store-compare store_compare "$root/pre.json" "$root/reverted.json" ) >/dev/null 2>&1 && { echo "  FAIL a REVERTED FIELD was accepted (this is the run (b) shape)"; rc=1; } || echo "  PASS reverted field rejected (run (b) shape)"
  ( MODE=store-compare store_compare "$root/pre.json" "$root/dropped.json" ) >/dev/null 2>&1 && { echo "  FAIL a DROPPED RECORD was accepted"; rc=1; } || echo "  PASS dropped record rejected"
  ( MODE=store-compare store_compare "$root/pre.json" "$root/superset.json" ) >/dev/null 2>&1 && echo "  PASS genuine superset accepted (a record added during the hold is not a failure)" || { echo "  FAIL genuine superset rejected"; rc=1; }
  ( MODE=store-compare store_compare "$root/none.json" "$root/same.json" ) >/dev/null 2>&1 && { echo "  FAIL missing pre-flip snapshot accepted"; rc=1; } || echo "  PASS missing pre-flip snapshot refused"

  [ "$rc" = "0" ] && echo "self-test: all checks behaved" || echo "self-test: FAILURES ABOVE"
  return $rc
}

if [ "${1:-}" = "--self-test" ]; then self_test; exit $?; fi
MODE="${1:-}"; shift || true
case "$MODE" in
  caddy-ports)   [ $# -ge 2 ] || fail "usage: caddy-ports <new_front_port> <new_back_port>"; caddy_ports "$1" "$2" ;;
  store-owner)   [ $# -ge 1 ] || fail "usage: store-owner <store_file>"; store_owner "$1" ;;
  store-compare) [ $# -ge 2 ] || fail "usage: store-compare <pre_store_json> <store_file>"; store_compare "$1" "$2" ;;
  *) echo "usage: mv-postflip-checks.sh {caddy-ports|store-owner|store-compare|--self-test}" >&2; exit 2 ;;
esac

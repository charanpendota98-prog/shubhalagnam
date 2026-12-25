#!/usr/bin/env bash
#
# A NEW COLOUR MUST LISTEN ON LOOPBACK AND NOWHERE ELSE.
#
# A release that binds 0.0.0.0 is reachable without Caddy: no TLS, no headers, no /api routing,
# and every rule the proxy enforces is bypassed by hitting the port directly. It happened on
# 2026-12-20, when a front came up on 0.0.0.0 because its eco carried no HOSTNAME.
#
# The tree's preflight checks loopback for releases that are NOT the current colour - stale
# leftovers - by reading addresses that are already listening. It does not check the NEW colour
# after it starts, which is the moment the defect above actually happens. The box's preflight
# did, in check_loopback(), and that function existed only on the box: installing the tree's
# file over it deleted the check and nothing announced it.
#
# RED FIRST: on the tree this was written against there is no `loopback` phase at all, so every
# case below dies at the usage line.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFLIGHT="$HERE/mv-preflight-flip.sh"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/bin"

# A fake ss that reports exactly the address the case is about, and honours the sport filter the
# guard passes, so the guard's own parsing is what is under test.
cat > "$work/bin/ss" <<'FAKE'
#!/usr/bin/env bash
# No bind means nothing is listening: printing an empty address column would look like a
# wildcard bind and make the "not listening" case pass for the wrong reason.
[ -n "${FAKE_BIND:-}" ] || exit 0
printf 'LISTEN 0 511 %s 0.0.0.0:*\n' "$FAKE_BIND"
FAKE
chmod +x "$work/bin/ss"

fail=0
run_case() { # <name> <bind address or empty> <accept|refuse> <needle>
  local name="$1" bind="$2" expect="$3" needle="$4" out rc
  out=$(PATH="$work/bin:$PATH" FAKE_BIND="$bind" bash "$PREFLIGHT" loopback 3048 "new front" 2>&1); rc=$?
  if [ "$expect" = refuse ]; then
    if [ "$rc" -eq 0 ]; then printf 'FAIL %s: accepted a bind on "%s"\n' "$name" "$bind"; fail=1; return; fi
  else
    if [ "$rc" -ne 0 ]; then printf 'FAIL %s: refused a loopback bind (%s)\n--- output ---\n%s\n' "$name" "$bind" "$out"; fail=1; return; fi
  fi
  case "$out" in
    *"$needle"*) printf 'ok   %s\n' "$name" ;;
    *) printf 'FAIL %s: did not say "%s"\n--- output ---\n%s\n' "$name" "$needle" "$out"; fail=1 ;;
  esac
}

run_case "wildcard bind is refused"        "0.0.0.0:3048"  refuse "reachable without Caddy"
run_case "a public address is refused"     "10.0.0.5:3048" refuse "reachable without Caddy"
run_case "loopback is accepted"            "127.0.0.1:3048" accept "listens on loopback only"
run_case "IPv6 loopback is accepted"       "[::1]:3048"    accept "listens on loopback only"
run_case "nothing listening is refused"    ""              refuse "not listening at all"

if [ "$fail" != 0 ]; then echo "loopback guard: FAILED" >&2; exit 1; fi
echo "loopback guard: 5 cases pass"

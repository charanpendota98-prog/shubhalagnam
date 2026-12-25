#!/usr/bin/env bash
#
# A NEW COLOUR MUST LISTEN ON LOOPBACK AND NOWHERE ELSE.
#
# A release that binds 0.0.0.0 is reachable without Caddy: no TLS, no headers, no /api routing,
# and every rule the proxy enforces is bypassed by hitting the port directly. It happened on
# 2026-12-20, when a front came up on 0.0.0.0 because its eco carried no HOSTNAME - and the
# static phase could not see it, because the static phase only inspects the OLD colour.
#
# THIS EXISTED ONLY ON THE BOX. check_loopback() was in /home/ubuntu/bin/mv-preflight-flip.sh and
# in no tree; installing the tree's 138-line file over the box's 179-line one on 2026-12-25
# deleted it silently. It is here as its own file so it can be tested on its own, the way
# mv-flip-refusals.sh and env-permission-guard.sh are, and so the preflight and the test call the
# same bytes.
#
# FAIL/ NOTE come from the caller when they exist (the preflight's exit-with-a-reason pair), and
# fall back to printing, so this file is usable from a test with no preflight around it.
_lb_fail(){ if declare -F fail >/dev/null 2>&1; then fail "$*"; else echo "LOOPBACK REFUSED: $*" >&2; exit 1; fi; }
_lb_note(){ if declare -F note >/dev/null 2>&1; then note "$*"; else echo "LOOPBACK OK: $*"; fi; }

check_loopback(){ # check_loopback <port> <what>
  local port="$1" what="$2" addrs a
  [ -n "$port" ] || { _lb_fail "no port given for ${what:-a service}"; return 1; }
  # The sport filter is the precise form; a bare listing is the fallback for an ss that ignores it.
  addrs=$(ss -ltnH "sport = :$port" 2>/dev/null | awk '{print $4}')
  [ -n "$addrs" ] || addrs=$(ss -ltn 2>/dev/null | awk -v p=":$port\$" '$4 ~ p {print $4}')
  if [ -z "$addrs" ]; then
    _lb_fail "$what on $port is not listening at all"
    return 1
  fi
  for a in $addrs; do
    case "$a" in
      127.0.0.1:*|\[::1\]:*) ;;
      *) _lb_fail "$what on $port listens on $a, not loopback - it would be reachable without Caddy (the HOSTNAME defect of 2026-12-20)"
         return 1 ;;
    esac
  done
  _lb_note "$what on $port listens on loopback only ($(printf '%s ' $addrs | sed 's/ $//'))"
  return 0
}

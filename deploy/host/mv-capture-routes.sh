#!/usr/bin/env bash
# Route capture and compare, for the pages where an unintended change is a legal or trust
# problem rather than a design choice.
#
# A flip used to have no answer to "did /terms change?" except reading the changed-file list
# and hoping the page was not in it. This records the public bytes of a named set of routes
# before the flip and checks them after, so the answer is a measurement.
#
#   mv-capture-routes.sh capture <base-url> <build-id> [route...]
#   mv-capture-routes.sh compare <base-url> <build-id> [route...]
#
# capture writes one line per route to $CAPTURE_DIR/route-hashes-<build-id>.txt:
#   <status>\t<bytes>\t<sha256>\t<route>
# compare re-fetches and exits 1 on any difference - status, size, or bytes. A route that
# could not be fetched is a difference, not a pass.
#
# The flip calls capture before it touches Caddy (old colour serving) and compare after the
# public gate (new colour serving). A difference is meant to stop the operator and be read,
# not to be explained away: if a release is supposed to change /pricing, delete that route
# from the capture file deliberately and say why in the release notes.
set -u
MODE="${1:-}"; BASE="${2:-}"; BUILD="${3:-}"
shift 3 2>/dev/null || true
CAPTURE_DIR="${CAPTURE_DIR:-/home/ubuntu/route-captures}"
DEFAULT_ROUTES="/ /en /terms /en/terms /privacy /en/privacy /safety /en/safety /pricing /en/pricing"
fail(){ echo "capture: $*" >&2; exit 2; }
case "$MODE" in capture|compare) ;; *) fail "usage: mv-capture-routes.sh capture|compare <base-url> <build-id> [route...]";; esac
[ -n "$BASE" ] || fail "no base url"
[ -n "$BUILD" ] || fail "no build id"
ROUTES="${*:-$DEFAULT_ROUTES}"
FILE="$CAPTURE_DIR/route-hashes-$BUILD.txt"
mkdir -p "$CAPTURE_DIR" 2>/dev/null || fail "cannot create $CAPTURE_DIR"

fetch(){ # fetch <route> -> "<status>\t<bytes>\t<sha256>"
  local route="$1" body status bytes
  body=$(mktemp) || fail "mktemp failed"
  status=$(curl -s -m 20 -o "$body" -w '%{http_code}' "${BASE%/}${route}" 2>/dev/null) || status="000"
  bytes=$(wc -c < "$body" | tr -d ' ')
  local hash; hash=$(sha256sum "$body" | awk '{print $1}')
  rm -f "$body"
  printf '%s\t%s\t%s' "$status" "$bytes" "$hash"
}

if [ "$MODE" = capture ]; then
  : > "$FILE.tmp"
  for r in $ROUTES; do
    printf '%s\t%s\n' "$(fetch "$r")" "$r" >> "$FILE.tmp"
  done
  mv "$FILE.tmp" "$FILE"
  echo "captured $(wc -l < "$FILE") routes for $BUILD -> $FILE"
  exit 0
fi

[ -f "$FILE" ] || fail "no capture for $BUILD at $FILE; capture before the flip, not after"
diff_count=0
while IFS=$'\t' read -r c_status c_bytes c_hash c_route; do
  now=$(fetch "$c_route")
  n_status=$(printf '%s' "$now" | cut -f1); n_bytes=$(printf '%s' "$now" | cut -f2); n_hash=$(printf '%s' "$now" | cut -f3)
  if [ "$n_status" != "$c_status" ] || [ "$n_bytes" != "$c_bytes" ] || [ "$n_hash" != "$c_hash" ]; then
    diff_count=$((diff_count+1))
    printf 'CHANGED %s: status %s->%s bytes %s->%s sha %s->%s\n' \
      "$c_route" "$c_status" "$n_status" "$c_bytes" "$n_bytes" "${c_hash:0:12}" "${n_hash:0:12}"
  fi
done < "$FILE"
if [ "$diff_count" -gt 0 ]; then
  echo "COMPARE FAILED: $diff_count of $(wc -l < "$FILE") routes changed"
  exit 1
fi
echo "compare OK: all $(wc -l < "$FILE") routes identical"

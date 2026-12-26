#!/usr/bin/env bash
# test-release-env-example.sh - the example must be a complete list and must carry no values.
#
# Two properties, both cheap to check and both easy to lose by editing a file by hand:
#
#   1. NO VALUES. Every non-comment line is `NAME=`, with nothing after the `=`. A template
#      that grows a real value becomes a secret in the repository, and nobody notices because
#      the file looks like documentation.
#   2. COMPLETE, when a live env is given. Every name exported by a running release is either
#      declared here or listed in the dropped-session-noise line, and every name declared here
#      exists in the live env. Without an argument the completeness half is skipped and said so,
#      because a check that cannot run must not report a pass.
#
# USAGE
#   test-release-env-example.sh                       structure only
#   test-release-env-example.sh /path/to/run-api.env   structure + completeness against it
#
# The second form reads only NAMES out of the env file; it never prints or compares a value.
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
EXAMPLE="$HERE/release.env.example"
PASS=0
FAIL=0
fail() { FAIL=$((FAIL + 1)); printf '  FAIL %s\n' "$1"; }
pass() { PASS=$((PASS + 1)); printf '  ok   %s\n' "$1"; }

# ---------------------------------------------------------------------------------------------
# SELF-TEST - the unreadable-env refusal, exercised rather than assumed.
#
# WHY THIS EXISTS. The refusal further down was added on 2026-12-26 after a run as a user without
# read access to a mode-600 run-api.env printed "every one of the 0 names is declared" in green
# next to a wall of false "extra" failures. The fix is right and nothing exercised it, so the
# fallback was read as covered - the same defect one level up. This mode proves the refusal on a
# file the process genuinely cannot read, and proves the vacuous green is gone.
#
# USAGE: test-release-env-example.sh --self-test
if [ "${1:-}" = "--self-test" ]; then
  SELF=$(mktemp -d)
  trap 'chmod -R u+rwX "$SELF" 2>/dev/null; rm -rf "$SELF"' EXIT
  UNREADABLE="$SELF/run-api.env"
  printf 'export ADMIN_KEY=placeholder\nexport TSAP_AUTH_SECRET=placeholder\n' > "$UNREADABLE"
  chmod 000 "$UNREADABLE"
  if [ -r "$UNREADABLE" ]; then
    echo "  SKIP [self-test] this user can read a mode-000 file (root?), so the path cannot be reached."
    echo "       UNTESTED IN THIS ENVIRONMENT: that an unreadable env file is refused rather than passed."
    exit 0
  fi
  # WHICH ASSERTIONS CARRY THE WEIGHT. Red-proved on 2026-12-26 by restoring the old shape,
  # deleting the refusal so a zero-name read falls through to the two comm passes: two of the
  # four below failed and two passed. The two that failed are the ones doing the work -
  # "the refusal names the reason" and "no completeness pass was printed at all". The exit-code
  # assertion is the weakest: in that reverted run the checker still exited 1, from a wall of
  # false "extra" failures, which is exactly the symptom that made this look like a template
  # mismatch. It is kept because a refusal that exits 0 would be worse, but it is not evidence
  # on its own. The "0 names" line assertion is a tripwire for one wording, not for the property.
  OUT=$(bash "$HERE/$(basename "$0")" "$UNREADABLE" 2>&1); RC=$?
  ST_PASS=0; ST_FAIL=0
  st() { if [ "$2" -eq 0 ]; then echo "  ok   [self-test] $3"; ST_PASS=$((ST_PASS+1)); else echo "  FAIL [self-test] $3"; ST_FAIL=$((ST_FAIL+1)); fi; }
  [ "$RC" -ne 0 ];                                                       st x $? "an unreadable env file makes the checker exit non-zero (rc=$RC)"
  grep -q 'no names could be read' <<<"$OUT";                            st x $? "the refusal names the reason"
  ! grep -q 'every one of the 0 names' <<<"$OUT";                        st x $? "the vacuous green over zero names is gone"
  ! grep -q 'every one of the .* names the live env exports' <<<"$OUT";  st x $? "no completeness pass was printed at all"
  echo
  if [ "$ST_FAIL" -eq 0 ]; then echo "self-test: $ST_PASS passed, 0 failed"; exit 0; fi
  echo "self-test: $ST_PASS passed, $ST_FAIL failed"; exit 1
fi

[ -f "$EXAMPLE" ] || { echo "no example at $EXAMPLE" >&2; exit 2; }

echo "== structure: $EXAMPLE"

# 1. it has to parse as shell at all
if bash -n "$EXAMPLE" 2>/dev/null; then pass "parses as shell (bash -n)"; else fail "does not parse as shell"; fi

# 2. every non-comment, non-blank line is a bare NAME=
bad_value=""
bad_shape=""
while IFS= read -r line; do
  case "$line" in
    ''|'#'*) continue ;;
  esac
  if printf '%s' "$line" | grep -qE '^[A-Z][A-Z0-9_]*=$'; then
    continue
  fi
  if printf '%s' "$line" | grep -qE '^[A-Z][A-Z0-9_]*='; then
    bad_value="$bad_value $(printf '%s' "$line" | sed 's/=.*//')"
  else
    bad_shape="$bad_shape |$line"
  fi
done < "$EXAMPLE"

if [ -z "$bad_value" ]; then pass "no declared variable carries a value"; else fail "these carry a value:$bad_value"; fi
if [ -z "$bad_shape" ]; then pass "every non-comment line is a declaration"; else fail "unexpected lines:$bad_shape"; fi

# 3. the declared set, and the dropped set, parsed the same way a reader would read them
declared=$(sed -n 's/^\([A-Z][A-Z0-9_]*\)=$/\1/p' "$EXAMPLE" | sort -u)
dropped=$(sed -n 's/^# dropped-session-noise: //p' "$EXAMPLE" | tr ' ' '\n' | sed '/^$/d' | sort -u)
[ -n "$declared" ] || fail "no declarations found at all"
[ -n "$dropped" ] || fail "no dropped-session-noise line found"

# 4. a dropped name must NOT also be declared - that is the contradiction worth catching
both=$(comm -12 <(printf '%s\n' "$declared") <(printf '%s\n' "$dropped"))
if [ -z "$both" ]; then pass "no name is both declared and dropped"; else fail "both declared and dropped: $(echo "$both" | tr '\n' ' ')"; fi

echo "  declared: $(printf '%s\n' "$declared" | wc -l)   dropped: $(printf '%s\n' "$dropped" | wc -l)"

# 5. completeness, only when a live env is given
if [ $# -ge 1 ]; then
  LIVE="$1"
  [ -f "$LIVE" ] || { echo "no env file at $LIVE" >&2; exit 2; }
  echo "== completeness against $LIVE"
  live=$(sed -n 's/^export \([A-Z][A-Z0-9_]*\)=.*/\1/p' "$LIVE" 2>/dev/null | sort -u)
  # A file that cannot be read yields no names, and no names makes both halves below pass
  # vacuously: "every one of the 0 names is declared" is true and means nothing. Found on
  # 2026-12-26 running this as a user without read access to a mode-600 run-api.env, which
  # reported a spurious PASS next to a wall of false "extra" failures. A check that cannot run
  # must not report a pass, so it refuses here instead.
  if [ -z "$live" ]; then
    fail "no names could be read from $LIVE (unreadable, or not an exported env). The completeness half cannot run, so it is not a pass."
    echo
    echo "release env example: $PASS passed, $FAIL failed"
    exit 1
  fi
  live_count=$(printf '%s\n' "$live" | wc -l)
  missing=$(comm -23 <(printf '%s\n' "$live") <(printf '%s\n%s\n' "$declared" "$dropped" | sed '/^$/d' | sort -u))
  extra=$(comm -13 <(printf '%s\n' "$live") <(printf '%s\n%s\n' "$declared" "$dropped" | sed '/^$/d' | sort -u))
  if [ -z "$missing" ]; then
    pass "every one of the $live_count names the live env exports is declared or deliberately dropped"
  else
    fail "in the live env but not in the example: $(echo "$missing" | tr '\n' ' ')"
  fi
  if [ -z "$extra" ]; then
    pass "every name in the example exists in the live env"
  else
    fail "in the example but not in the live env: $(echo "$extra" | tr '\n' ' ')"
  fi
else
  echo "== completeness SKIPPED: no live env given, so this run proves structure only"
fi

echo
echo "release env example: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

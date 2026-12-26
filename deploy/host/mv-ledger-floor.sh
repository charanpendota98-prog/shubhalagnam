#!/usr/bin/env bash
# THE ERASURE-LEDGER FLOOR, for the two paths that can serve an old commit.
#
# The boot guard refuses to start a build that cannot replay a non-empty erasure ledger. That is
# the last line of defence and it is the right one - but at boot the old colour has already been
# stopped, so the refusal is an outage. The same question asked BEFORE anything is stopped costs
# a deploy instead, and leaves the operator with options.
#
# A build either calls ERASURE_LEDGER.replay in its own backend/main.py or it does not. The
# ledger first appears on main at bfd735e6, so every build before that replays nothing.
#
# An absent or empty ledger is SAFE, whatever the build: a fresh install has no deletions to
# honour, and a check that refuses there is worse than the problem it solves.
#
# Usage from a deploy script:
#   . "$(dirname "$0")/mv-ledger-floor.sh"
#   ledger_floor_check <backend_dir> <state_dir> <label> [<sha>]
#
# Returns 0 when the build may be served, 1 when it may not, and prints why either way. The
# refusal goes to stderr so a script that logs stdout still shows it.

ledger_floor_path() {
  # The ledger's own rule, mirrored: a subdirectory of the state root, never the root.
  local state_dir="$1"
  if [ -n "${ERASURE_LEDGER_PATH:-}" ]; then
    printf '%s' "$ERASURE_LEDGER_PATH"
    return 0
  fi
  printf '%s/erasure/ledger.jsonl' "${state_dir%/}"
}

ledger_floor_check() {
  local backend_dir="$1" state_dir="$2" label="$3" sha="${4:-}"
  local ledger main_py lines calls
  ledger=$(ledger_floor_path "$state_dir")
  main_py="$backend_dir/main.py"

  lines=0
  if [ -f "$ledger" ]; then
    # Non-empty lines only: a ledger file that exists and holds nothing is the fresh-install
    # case, and it must not read as one deletion.
    lines=$(grep -cve '^[[:space:]]*$' "$ledger" 2>/dev/null)
    case "$lines" in ''|*[!0-9]*) lines=0 ;; esac
  fi
  if [ "$lines" -eq 0 ]; then
    echo "ledger floor: $ledger is empty, so any build may be served ($label)"
    return 0
  fi

  calls=0
  if [ -f "$main_py" ]; then
    calls=$(grep -c 'ERASURE_LEDGER\.replay' "$main_py" 2>/dev/null)
    case "$calls" in ''|*[!0-9]*) calls=0 ;; esac
  fi
  if [ "$calls" -gt 0 ]; then
    echo "ledger floor: $ledger has $lines line(s) and this build replays them ($calls call(s) in $main_py) - $label"
    return 0
  fi

  {
    echo "REFUSING: $label would serve a build that cannot replay the erasure ledger."
    echo "  ledger: $ledger"
    echo "          $lines line(s) - deletions this site has promised to honour"
    echo "  target: ${sha:-this build}"
    echo "          $main_py has no call to ERASURE_LEDGER.replay"
    echo ""
    echo "Serving it would bring back every member erased since the ledger existed, and the boot"
    echo "guard on that build would refuse to start instead - an outage after the old colour has"
    echo "already been stopped."
    echo ""
    echo "Two options, and the second is not a deploy workaround:"
    echo "  1. pick a build that can replay the ledger - any commit from bfd735e6 onward; or"
    echo "  2. discard the deletions deliberately. That is a data-protection decision: those"
    echo "     members stay erased only while this file exists, and removing it also removes the"
    echo "     record a restore needs in order to re-erase them."
  } >&2
  return 1
}

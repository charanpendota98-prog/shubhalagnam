#!/usr/bin/env bash
# mv-merge-check.sh - the merge gate that decides, rather than prints.
#
# Every merge before this file was preceded by two reads done by hand: a behind count
# (`git rev-list --count HEAD..origin/main`) and a deletion list
# (`git diff --diff-filter=D --name-only origin/main HEAD`). Both were right, and both
# were only prints. The lane that pushed 7578e85c with three deletions had run the same
# read a minute earlier. A read whose output a person has to remember to act on is not a
# check: it is a number in a scrollback, and scrollback is where the defect lived.
#
# This script turns both reads into exit codes, and gives the override one shape only:
# a written reason, appended to a ledger a later reader can find, so an override is a
# decision on the record instead of a decision nobody can see.
#
# With --require-runs it also asks GitHub whether a gate actually ran for the head, because
# "behind 0, deletes 0" on a pull request that NOTHING has ever tested is the one case where
# clean is the most dangerous answer: the checks box is empty, which reads like a clean one.
# A missing run and a red run are different refusals, because a person has to do different
# things about them.
#
# Usage:
#   deploy/host/mv-merge-check.sh <head-ref> [--base origin/main] [--reason "why"]
#                                  [--ledger PATH] [--no-fetch] [--repo PATH] [--require-runs]
#
# Exit codes:
#   0  clean: behind 0, nothing deleted, and (with --require-runs) a gate that passed
#   1  the head is behind the base
#   2  the head deletes files the base has
#   3  both
#   4  override misuse: no reason, a reason too short to be one, or an unwritable ledger
#   5  usage, or a ref that does not resolve
#   6  no gate run exists for the head at all - nothing has tested it
#   7  a gate run exists but has not concluded success
#   8  the run check could not be made (no slug, no token, or the API did not answer)
#
# The numbers are printed in every case, including the clean one. The gate is the exit
# code; the print is the evidence for the report.
set -u -o pipefail

BASE="origin/main"
REASON=""
LEDGER=""
FETCH=1
REQUIRE_RUNS=0
HEAD_REF=""

usage() { sed -n '2,30p' "$0"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --base) BASE="${2:-}"; [ -n "$BASE" ] || { echo "mv-merge-check: --base needs a ref" >&2; exit 5; }; shift 2 ;;
    --reason) REASON="${2:-}"; shift 2 ;;
    --ledger) LEDGER="${2:-}"; [ -n "$LEDGER" ] || { echo "mv-merge-check: --ledger needs a path" >&2; exit 5; }; shift 2 ;;
    --repo) cd "${2:-}" || exit 5; shift 2 ;;
    --no-fetch) FETCH=0; shift ;;
    --require-runs) REQUIRE_RUNS=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "mv-merge-check: unknown option $1" >&2; exit 5 ;;
    *) if [ -n "$HEAD_REF" ]; then echo "mv-merge-check: one head ref only" >&2; exit 5; fi; HEAD_REF="$1"; shift ;;
  esac
done

[ -n "$HEAD_REF" ] || { echo "mv-merge-check: give a head ref" >&2; usage >&2; exit 5; }

ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "mv-merge-check: not in a git repo" >&2; exit 5; }
[ -n "$LEDGER" ] || LEDGER="$ROOT/deploy/host/merge-overrides.log"

if [ "$FETCH" = 1 ] && [ "$BASE" = "origin/main" ]; then
  git fetch -q origin main || { echo "mv-merge-check: could not fetch origin main" >&2; exit 5; }
fi

git rev-parse --verify --quiet "$HEAD_REF" >/dev/null || { echo "mv-merge-check: $HEAD_REF does not resolve" >&2; exit 5; }
git rev-parse --verify --quiet "$BASE" >/dev/null || { echo "mv-merge-check: $BASE does not resolve" >&2; exit 5; }

HEAD_SHA=$(git rev-parse "$HEAD_REF")
BASE_SHA=$(git rev-parse "$BASE")
BEHIND=$(git rev-list --count "$HEAD_REF..$BASE")
DELETED=$(git diff --diff-filter=D --name-only "$BASE" "$HEAD_REF")
DEL_COUNT=$(printf '%s' "$DELETED" | grep -c . || true)

echo "head    $HEAD_REF $HEAD_SHA"
echo "base    $BASE $BASE_SHA"
echo "behind  $BEHIND"
echo "deletes $DEL_COUNT"
if [ "$DEL_COUNT" -gt 0 ]; then printf '%s\n' "$DELETED" | sed 's/^/  - /'; fi

RC=0
[ "$BEHIND" -gt 0 ] && RC=$((RC + 1))
[ "$DEL_COUNT" -gt 0 ] && RC=$((RC + 2))

# THE RUN CHECK. Everything above this line is about the tree; this is about whether anything
# ever looked at it. A pull request with zero check runs is not a red and not a pending - it is
# silence, and silence in a checks box reads exactly like a pass to anyone skimming it.
if [ "$RC" -eq 0 ] && [ "$REQUIRE_RUNS" = 1 ]; then
  SLUG=$(git remote get-url origin 2>/dev/null | sed -nE 's#.*github\.com[:/]+([^/]+/[^/.]+)(\.git)?$#\1#p')
  # A repository slug from the environment is what lets the selftest exercise every branch of this
  # check against fixtures instead of leaving three exit codes to be proved by hand once.
  [ -n "$SLUG" ] || SLUG="${GITHUB_REPOSITORY:-}"
  TOKEN=$(git remote get-url origin 2>/dev/null | sed -nE 's#https://x-access-token:([^@]+)@.*#\1#p')
  [ -n "$TOKEN" ] || TOKEN="${GITHUB_TOKEN:-}"
  if [ -z "$SLUG" ] || [ -z "$TOKEN" ]; then
    echo "verdict REFUSED: cannot verify that a gate ran for $HEAD_SHA (no repository slug or no token available)"
    exit 8
  fi
  # The URL is overridable for the same reason the slug is: file:// fixtures let the selftest prove
  # the "no run at all" and "run not successful" refusals, which are the two that matter most and
  # the two a live test can only catch by luck.
  RUNS_URL="${GITHUB_RUNS_URL:-https://api.github.com/repos/$SLUG/actions/runs?head_sha=$HEAD_SHA&per_page=50}"
  RUNS_JSON=$(curl -sf -H "Authorization: token $TOKEN" -H "Accept: application/vnd.github+json" \
      "$RUNS_URL") || {
    echo "verdict REFUSED: the GitHub API did not answer, so whether a gate ran for $HEAD_SHA is unknown"
    exit 8
  }
  VERDICT=$(printf '%s' "$RUNS_JSON" | python3 -c '
import json,sys
try:
    runs=json.load(sys.stdin).get("workflow_runs",[])
except Exception:
    print("unreadable unreadable"); raise SystemExit
gates=[r for r in runs if r.get("name")=="quality-gates"]
if not gates:
    print("none none"); raise SystemExit
latest=sorted(gates,key=lambda r:r.get("created_at") or "")[-1]
print(str(latest.get("status")), str(latest.get("conclusion")), str(latest.get("id")))
')
  R_STATUS=$(printf '%s' "$VERDICT" | cut -d" " -f1)
  R_CONCL=$(printf '%s' "$VERDICT" | cut -d" " -f2)
  R_ID=$(printf '%s' "$VERDICT" | cut -d" " -f3)
  if [ "$R_STATUS" = "none" ]; then
    echo "verdict REFUSED: no quality-gates run exists for $HEAD_SHA - nothing has tested this head, and an empty checks box is not a pass"
    exit 6
  fi
  if [ "$R_STATUS" != "completed" ] || [ "$R_CONCL" != "success" ]; then
    echo "verdict REFUSED: quality-gates run $R_ID for $HEAD_SHA is $R_STATUS/${R_CONCL} - a merge needs a gate that passed on this head"
    exit 7
  fi
  echo "gate    run $R_ID completed/success for $HEAD_SHA"
fi

if [ "$RC" -eq 0 ]; then
  if [ "$REQUIRE_RUNS" != 1 ]; then
    echo "note    gate runs NOT CHECKED (pass --require-runs to refuse a head nothing has tested)"
  fi
  echo "verdict clean: nothing to refuse"
  exit 0
fi

WHY=""
[ "$RC" -eq 1 ] && WHY="the head is $BEHIND commit(s) behind $BASE, so a green it earned was earned on a tree this does not contain"
[ "$RC" -eq 2 ] && WHY="the head deletes $DEL_COUNT file(s) that $BASE has"
[ "$RC" -eq 3 ] && WHY="the head is $BEHIND commit(s) behind $BASE and deletes $DEL_COUNT file(s) it has"

if [ -z "$REASON" ]; then
  echo "verdict REFUSED: $WHY"
  echo "an override needs --reason \"<why this is safe anyway>\"; it is written to $LEDGER"
  exit "$RC"
fi

# A reason short enough to be a shrug is not a reason. Twenty characters is not a
# quality bar, it is a bar against "ok", "fine", "x" and a bare tick.
TRIMMED=$(printf '%s' "$REASON" | tr -s '[:space:]' ' ' | sed 's/^ //; s/ $//')
if [ "${#TRIMMED}" -lt 20 ]; then
  echo "verdict REFUSED: the override reason is ${#TRIMMED} characters; it has to say what makes this safe, not just that someone decided it" >&2
  exit 4
fi

mkdir -p "$(dirname "$LEDGER")" 2>/dev/null
if ! ( printf '' >> "$LEDGER" ) 2>/dev/null; then
  echo "verdict REFUSED: the ledger $LEDGER cannot be written, so the override would be silent" >&2
  exit 4
fi

{
  printf '\n[%s] OVERRIDE behind=%s deletes=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$BEHIND" "$DEL_COUNT"
  printf '  head: %s %s\n' "$HEAD_REF" "$HEAD_SHA"
  printf '  base: %s %s\n' "$BASE" "$BASE_SHA"
  if [ "$DEL_COUNT" -gt 0 ]; then printf '%s\n' "$DELETED" | sed 's/^/  deleted: /'; fi
  printf '  reason: %s\n' "$TRIMMED"
} >> "$LEDGER"

echo "verdict OVERRIDE RECORDED: $WHY"
echo "  reason: $TRIMMED"
echo "  ledger: $LEDGER"
echo "  the override is on the record; say so in the merge report, with the reason"
exit 0

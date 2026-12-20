#!/usr/bin/env bash
# Claude Code PostToolUse hook: after an edit, run the one check that costs nothing and
# catches the mistake this repository pays for most often.
#
# What it runs: frontend/scripts/gate-parity.mjs, and nothing else. 0.09s measured. It
# fails when a guard or a browser spec exists that no gate executes, which is the defect
# that let three static guards and thirty-three specs sit unrun for weeks
# (docs/agent-procedures/026).
#
# What it deliberately does not run: npm run test:static, tsc, or the build. Those belong
# to the pre-push hook and to CI. A PostToolUse hook that runs lint after every edit takes
# longer than the edits themselves and is the first thing a person turns off, and a guard
# that gets turned off protects nothing.
#
# Exit 0 always, except a real parity failure (exit 2, so Claude Code shows the message).
set -u

INPUT="$(cat 2>/dev/null || true)"
FILE="$(printf '%s' "$INPUT" | python3 -c 'import sys,json
try:
    print(json.load(sys.stdin).get("tool_input",{}).get("file_path","") or "")
except Exception:
    print("")' 2>/dev/null || true)"

# Only an edit that can change what parity sees is worth the run.
case "$FILE" in
  *frontend/scripts/*|*frontend/tests/*|*frontend/package.json|*scripts/*) ;;
  *) exit 0 ;;
esac

ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$ROOT" || exit 0
[ -f frontend/scripts/gate-parity.mjs ] || exit 0
command -v node >/dev/null 2>&1 || exit 0

OUT=$(node frontend/scripts/gate-parity.mjs 2>&1)
if [ $? -ne 0 ]; then
  printf 'gate-parity failed after that edit. A guard or spec exists that no gate runs:\n%s\n' "$OUT" >&2
  printf 'Fix the wiring (or list it in frontend/scripts/gate-parity.json with a reason) before continuing.\n' >&2
  exit 2
fi
exit 0

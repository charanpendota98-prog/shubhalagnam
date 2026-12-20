#!/usr/bin/env bash
# Install the repository's git hooks into this clone.
#
#   bash scripts/install-git-hooks.sh            install
#   bash scripts/install-git-hooks.sh --check    report whether they are installed
#   bash scripts/install-git-hooks.sh --self-test prove all three paths in a throwaway repo
#
# The hooks live in scripts/hooks/ and are wired by core.hooksPath, so there is one
# command and one place to read. A hook copied into .git/hooks is invisible to review
# and dies on the next fresh clone; this does not.
#
# core.hooksPath is a per-clone setting: running this protects THIS checkout. Nothing in
# the repository can install a hook for anyone else, and .claude/agents/README.md says so.
set -euo pipefail

# From the script's own location, not the caller's cwd: running this from outside the
# clone must not set core.hooksPath on whatever repository happens to be above you.
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
WANT="scripts/hooks"
CURRENT=$(git -C "$ROOT" config --local --get core.hooksPath || true)

# The gate runs this: `npm run test:hooks` inside test:static. It exercises install,
# --check and the hook's own skip path in a throwaway repository, so a change to either
# file fails the merge gate instead of being discovered on someone's first push.
if [ "${1:-}" = "--self-test" ]; then
  TMP=$(mktemp -d)
  trap 'rm -rf "$TMP"' EXIT
  selftest_fail() { echo "self-test: $*" >&2; exit 1; }

  git -C "$TMP" init -q .
  mkdir -p "$TMP/scripts/hooks"
  cp "$ROOT/scripts/install-git-hooks.sh" "$TMP/scripts/"
  cp "$ROOT/scripts/hooks/pre-push" "$TMP/scripts/hooks/"

  # 1. not installed yet, and --check says so
  if bash "$TMP/scripts/install-git-hooks.sh" --check >/dev/null 2>&1; then
    selftest_fail "--check passed in a clone where nothing is installed"
  fi

  # 2. install, and the clone now carries the setting
  bash "$TMP/scripts/install-git-hooks.sh" >/dev/null 2>&1 || selftest_fail "install exited non-zero"
  [ "$(git -C "$TMP" config --local --get core.hooksPath)" = "scripts/hooks" ] || selftest_fail "core.hooksPath was not set to scripts/hooks"
  [ -x "$TMP/scripts/hooks/pre-push" ] || selftest_fail "pre-push is not executable after install"
  bash "$TMP/scripts/install-git-hooks.sh" --check >/dev/null 2>&1 || selftest_fail "--check failed after a successful install"

  # 3. the hook runs, and skips what it cannot check instead of refusing
  hook_out=$(cd "$TMP" && env -u MV_PREPUSH_DEPTH bash scripts/hooks/pre-push 2>&1) || selftest_fail "pre-push exited non-zero on an empty repository: ${hook_out}"
  case "$hook_out" in
    *"SKIP  frontend checks"*) ;;
    *) selftest_fail "pre-push did not report the frontend skip: ${hook_out}" ;;
  esac

  echo "self-test: install, --check and the hook's skip path all behave"
  exit 0
fi

if [ "${1:-}" = "--check" ]; then
  if [ "$CURRENT" = "$WANT" ] && [ -x "$ROOT/$WANT/pre-push" ]; then
    echo "hooks installed: core.hooksPath=$WANT (pre-push executable)"
    exit 0
  fi
  echo "hooks NOT installed: core.hooksPath=${CURRENT:-<unset>}, want $WANT"
  exit 1
fi

if [ -n "$CURRENT" ] && [ "$CURRENT" != "$WANT" ]; then
  # Do not silently drop hooks someone else set up.
  echo "replacing core.hooksPath=$CURRENT with $WANT" >&2
  echo "if that path held hooks you rely on, move them into $WANT/ first" >&2
fi

chmod +x "$ROOT/scripts/hooks/pre-push"
git -C "$ROOT" config core.hooksPath "$WANT"
echo "installed: core.hooksPath=$WANT"
echo "the hook runs on git push; to skip it once, git push --no-verify (say why in the PR)"

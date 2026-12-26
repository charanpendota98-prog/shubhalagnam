#!/usr/bin/env bash
# Run both signed-in harness probes against a named commit.
#
#   ./run.sh                      # the commit live is serving today (see README)
#   ./run.sh <sha>                # any commit on main
#
# Everything is rebuilt if missing: the checkout, the 3.11 venv and its dependencies.
set -euo pipefail

SHA="${1:-d0dce131d0498d4af17b9eb541508a30a841d71f}"
REPO="${REPO:-/workspace/shubhalagnam}"
VENV="${VENV:-/workspace/venv311}"
HARNESS="$(cd "$(dirname "$0")" && pwd)"

if [ ! -d "$REPO/.git" ]; then
  echo "cloning $REPO"
  git clone --quiet --depth 200 https://github.com/charanpendota98-prog/shubhalagnam.git "$REPO"
fi

git -C "$REPO" fetch --quiet origin "$SHA" 2>/dev/null || echo "note: fetch of $SHA skipped; using what the clone has"
git -C "$REPO" checkout --quiet "$SHA"
TREE="$(git -C "$REPO" rev-parse HEAD)"
echo "tree under test: $TREE"

if [ ! -x "$VENV/bin/python" ]; then
  echo "building $VENV (python 3.11)"
  command -v uv >/dev/null || { echo "uv is required to build the venv"; exit 1; }
  uv python install 3.11
  uv venv --python 3.11 "$VENV"
  VIRTUAL_ENV="$VENV" uv pip install -q -r "$REPO/backend/requirements.txt" -r "$REPO/backend/requirements-test.txt"
fi

set +e
HARNESS_TREE="$TREE" "$VENV/bin/python" "$HARNESS/probe_sweep.py"
sweep=$?
HARNESS_TREE="$TREE" "$VENV/bin/python" "$HARNESS/probe_restore.py"
restore=$?
set -e

echo
echo "sweep exit:   $sweep   (0 clean, 2 not clean)"
echo "restore exit: $restore (0 the closed credential got 200, 2 it did not)"
echo "reports: $HARNESS/sweep-report.json  $HARNESS/restore-report.json"

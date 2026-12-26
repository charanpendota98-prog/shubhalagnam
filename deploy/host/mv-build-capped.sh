#!/bin/bash
# Run a build inside mvbuild.slice so it cannot starve the live site.
# Usage: mv-build-capped.sh <workdir> <command...>
# systemd-run's --working-directory did not take effect on this box (pwd came back as
# /home/ubuntu), so the cd is done explicitly inside the scope instead.
set -e
WD=$1; shift
exec sudo systemd-run --scope --quiet --slice=mvbuild.slice \
  --uid=ubuntu --gid=ubuntu \
  -- bash -c 'cd "$1" || exit 1; shift; exec "$@"' _ "$WD" "$@"

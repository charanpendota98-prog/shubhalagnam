#!/bin/sh
# POINTER, NOT A COPY. The restore script lives at ops/restore/mv-restore.sh and this file only runs it.
#
# Why this exists: this path used to hold its own copy, and the copy drifted 54 lines behind the real
# script - it did not refuse a destination that already existed (a failed restore deletes the
# destination, so a directory that was already there got destroyed), it did not assert the payments,
# orders, interests, views, vendors and registrations counts, and it hashed the filename named in the
# sidecar instead of the archive it was actually given. The box runs the ops/restore version; the risk
# was never the stale file, it was that nothing stopped the next person installing it.
#
# A checked copy would not fix that either: it can pass a byte comparison on the day it is written and
# drift the next time someone edits one of the two. So this file holds no restore logic at all. It runs
# the canonical script when it can find it, and REFUSES, loudly, when it cannot - which is exactly the
# case where someone has copied this file somewhere on its own.
set -u
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 64
canon="$here/../../ops/restore/mv-restore.sh"
if [ ! -f "$canon" ]; then
  echo "REFUSING: deploy/host/mv-restore.sh is a pointer to ops/restore/mv-restore.sh, and that file is not at $canon." >&2
  echo "This file contains no restore logic on purpose, so it cannot drift into a second, older restore script." >&2
  echo "Run the canonical script directly: bash <repo>/ops/restore/mv-restore.sh --archive <file> --key <keyfile> --dest <new-dir>" >&2
  echo "On the box it is /home/ubuntu/shubhalagnam/ops/restore/mv-restore.sh (see deploy/host/REBUILD-A-DEAD-BOX.md)." >&2
  exit 64
fi
exec "$canon" "$@"

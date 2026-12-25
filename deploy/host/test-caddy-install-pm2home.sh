#!/usr/bin/env bash
#
# THE CADDY INSTALLER MUST READ THE PM2 DAEMON THAT MANAGES THE APPS.
#
# This box runs two: /home/manavivaha/.pm2 parents both live apps, and /home/ubuntu/.pm2 is an
# empty second daemon that manages nothing. Reading the empty one makes the installer see no live
# app at all - the same defect that has cost this box twice.
#
# THIS IS A STRING ASSERTION, deliberately, and it is the whole of what can be proved without a
# daemon: the defect IS a hard-coded path. It does not prove the jlist call works, and it does not
# claim to.
#
# RED FIRST: on the tree this was written against the line reads PM2_HOME=/home/ubuntu/.pm2, so
# the first assertion fails.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
F="$HERE/mv-caddy-install.sh"
fail=0

if grep -q 'PM2_HOME=/home/ubuntu/\.pm2' "$F"; then
  echo "FAIL the installer reads the empty ubuntu daemon"; fail=1
else
  echo "ok   the installer does not read the empty ubuntu daemon"
fi

if grep -q 'PM2_HOME="${PM2_HOME:-/home/manavivaha/\.pm2}"' "$F"; then
  echo "ok   it reads the daemon that manages the apps, and honours an override"
else
  echo "FAIL the installer does not read /home/manavivaha/.pm2"; fail=1
fi

if [ "$fail" != 0 ]; then echo "caddy-install pm2home: FAILED" >&2; exit 1; fi
echo "caddy-install pm2home: 2 cases pass"

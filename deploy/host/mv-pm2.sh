#!/bin/bash
# The app runs as the unprivileged manavivaha user. A deploy must never call pm2 directly:
# as ubuntu that talks to the ubuntu daemon, which is empty since the move, so the command
# would report success while nothing restarted. One wrapper, so no deploy script can get it wrong.
set -euo pipefail
exec sudo -u manavivaha env PM2_HOME="${PM2_HOME:-/home/manavivaha/.pm2}" pm2 "$@"

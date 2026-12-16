# Reverse proxy

`Caddyfile.production` is the configuration serving manavivaha.in (Caddy 2.11.4,
`/etc/caddy/Caddyfile`), kept here so a change to it is reviewable. It is not
applied by any pipeline: copy it to `/etc/caddy/Caddyfile`, then

    sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
    sudo systemctl reload caddy

and confirm `/api/health` through the public host afterwards. Keep the previous
file; `caddy reload` is graceful and `systemctl reload` rolls back by restoring
the file and reloading again.

The `lb_try_duration` on the four backend prefixes exists because a backend
restart is a stop-then-start: uvicorn binds 8003 only after its startup work
finishes, so without a retry Caddy answers 502 for the whole boot. A backend
restart measured 9.1 s of 502 on 2026-12-16 before this change.

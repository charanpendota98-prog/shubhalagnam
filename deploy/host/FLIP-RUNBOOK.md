# Flip runbook: the window, the order, and the guards

Written after the 2026-12-20 flip to `ba9a4b5e`. Every rule here has a failure behind it, and
the failure is named so the rule cannot be deleted as noise.

## The backfill window has one more step than we wrote down

The sequence we used was: `backfill --apply`, flip, stop the old colour. Each step is safe on its
own. Together they are destructive, because **the old colour flushes its in-memory copy of the
store on shutdown**.

The worked example, from the box's own timestamps:

| time (UTC) | what happened |
| --- | --- |
| 07:03:12 | `backfill --apply` wrote the store: 20 rows given `status=pending`, `review_state=draft` |
| 07:04:10 | the new backend started and loaded the backfilled store |
| 07:09:52 | the store was rewritten |
| 07:09:54 | the old colour stopped; its log says `DB shutdown flush: saved` |

The old backend had held the pre-backfill store in memory since 05:22. Its shutdown flush wrote
that stale copy over the backfilled file. Two seconds was all it took, and nothing reported it:
the flip was green, the site was serving the backfilled state from the new process's memory, and
the file on disk had silently reverted.

**Correct order:**

1. Stop the old colour, or apply the backfill after it is gone.
2. Apply the backfill.
3. Restart the backend that will serve it, so it loads the file.
4. `--verify-live`.

The store is loaded **once at boot** and flushed on change or on shutdown. A process older than
the write it is supposed to serve will overwrite that write. There is no lock and no check in the
app for this.

## The guards

- **Order guard, in the backfill script.** After any write, compare the serving backend's start
  time with the file's mtime. If the process started before the write, refuse to call it done and
  say which process holds the stale copy. This is the same comparison `--verify-live` makes; on
  the real data at 12:51 IST it printed `backend pid 543125 started 343s BEFORE the store was
  written`, so the check is known to bite rather than merely to exist.
- **Port guard.** The backfill script used to glob `/proc/*/cmdline` for the literal string
  `port 8027`. When the backend moved to 8029 in the flip, the check refused to run at all and
  looked like a broken backend. It now reads the port from the process serving `backend.main:app`.
- **Loopback guard, in the post-start preflight.** Every new listener must be on `127.0.0.1`.
  A front bound to `0.0.0.0` is reachable without Caddy: no TLS, no headers, no `/api` routing.
  On 2026-12-20 a front came up on `0.0.0.0:3029` because its eco carried no `HOSTNAME` - Next
  binds every interface by default - and the static phase could not see it, because the static
  phase only ever inspects the OLD colour. The assertion now runs in the post-start phase,
  against the NEW colour, and `mv-preflight-flip.sh loopback <port> <name>` exists to demonstrate
  that it fails: a throwaway `0.0.0.0:3999` is refused, the same listener on `127.0.0.1:3999` passes.
- **Eco rule.** Always set `HOSTNAME=127.0.0.1` in the front's eco. This is the defect the
  loopback guard catches; the eco rule is how it never gets that far.

## pm2 must be called through the wrapper

The apps run as user `manavivaha`. A bare `pm2` call from `ubuntu` or from `root` talks to that
user's own empty daemon and reports success while nothing starts. On 2026-12-20 the flip script
had sixteen bare `pm2` calls; every flip it ran started the colour under the wrong identity and
the backend never bound. Use `/home/ubuntu/bin/mv-pm2.sh`, which is `sudo -u manavivaha pm2 "$@"`.

## The backend boots slower than the front

The front serves within about 12 seconds; the backend needs several more to load the store,
hardening and the queues. A post-start preflight that runs immediately after the front is up will
read the backend's port as `000` and refuse - correctly, but for a reason that is a race rather
than a fault. Wait for the backend's own port, bounded, then let the preflight judge what it says.
The wait changes *when* the question is asked, never *what* counts as an answer.

## A flip does not complete without the pin gate

Pin-to-pin at 390 and 1440 over the full URL list, plus the og guard before and after. The old
colour stops only after all of them pass. If the pin run cannot complete, the flip does not
happen and the reason is reported. `mv-flip.sh` with `MV_HOLD_OLD=1` exists for this: it brings
the new colour up, moves Caddy, proves the public gate, records the Caddy backup path, and then
stops with the old colour still running. `mv-flip-finish.sh` stops the old colour after the gates;
`mv-flip-abort.sh` puts Caddy back and stops the new colour, and refuses if no backup was recorded
for that sha.

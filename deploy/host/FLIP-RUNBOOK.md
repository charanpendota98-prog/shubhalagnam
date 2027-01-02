# FLIP-RUNBOOK — the cutover, step by step, for someone doing it tired

**WHICH SCRIPT THIS DESCRIBES.** This runbook describes the flip script that **carries the readiness
probe and the required memory inputs** — the one the next artefact brings. The script running on the
box **today** is older than that: no readiness probe, and it does not refuse when the memory inputs
are missing (it falls back to 300 and 150). Until the new artefact is flipped, steps 5 and 6 describe
guards that are not there yet.
**The identity of the script actually running is deliberately not written on this page.** It changes
with every artefact, and a document that quotes a sha goes stale the moment the thing it names moves.
Read it at step 1, from the box, and record it with the flip.

**READ THIS FIRST.** The dangerous tired mistake is not typing something wrong. It is typing
**nothing at all**. A wrong sha refuses loudly — the script has refused one before and said so.
A missing `MV_MIN_AVAILABLE_MB_AFTER` used to fail **silently**, because the script's own default
was 150 while the rule is 250, so the flip proceeded on a margin nobody chose and every signal said
it worked. That default is gone (the script now refuses), but the shape of the mistake is worth
knowing: at eleven at night, the failure that gets through is the one that does not complain.
**Paste the command. Do not retype it.**

---

## Before you start — all four, or stop

- The user's (or main's) word is in hand **for this flip**.
- The CI queue is drained.
- No flip is in flight: no `flip-result-*.json` newer than the last completed one.
- You are awake enough to read the log as it prints. If not, stop. The box will still be there.

## 1. Confirm the sha
```
gh api repos/charanpendota98-prog/shubhalagnam/commits/main --jq .sha
```
**GO:** note the **full 40 characters**. **NO-GO:** anything you cannot copy whole. The script
refuses an 8-character sha; the runbook's old `<sha8>` form has cost a flip before.

And the identity of the script you are about to run, which this page does not quote because it moves:
```
sha256sum /home/ubuntu/bin/mv-flip.sh
```
**GO:** write the hash into the flip record beside the sha. If it is not the hash the artefact you
staged was meant to install, stop and report — that means the box is running an older script than the
one this runbook describes.

## 2. Confirm the artefact is that sha
The staging is the **lane's** job, not this box's — `stage-artefact.sh` runs where the GitHub token
lives and pushes the tarball here. What you check on this box is that the staged file is present and
is the sha you are about to flip:
```
cd /home/ubuntu/artifacts && ls -l release-<full40>.tar.gz release-<full40>.tar.gz.sha256
sha256sum -c release-<full40>.tar.gz.sha256
tar -xzOf release-<full40>.tar.gz release-1/BUILD_SHA
```
**GO:** the sidecar prints `OK`, and `release-1/BUILD_SHA` inside the tarball is the same 40. **NO-GO:**
no such file, a sidecar mismatch, or a different sha inside — restart nothing, flip nothing, report.

## 3. The box is green
```
sudo /home/ubuntu/bin/mv-unit-alert-pending.sh          # must exit 0
sudo -u manavivaha bash -lc 'PM2_HOME=/home/manavivaha/.pm2 pm2 jlist' | jq -r '.[] | "\(.name) \(.pid) \(.pm2_env.restart_time)"'
curl -s 'https://manavivaha.in/healthz' | jq -r .buildId
```
**GO:** no pending alert, exactly the two live apps, the buildId is the live one. **NO-GO:** any
pending alert, a third app, a restart count you cannot account for.

## 4. Memory, before you start
**THREE READINGS, SIXTY SECONDS APART, GATE ON THE LOWEST, AND WRITE ALL THREE WITH TIMESTAMPS INTO
THE FLIP RECORD.** Two readings ten minutes apart would be conservative in the wrong direction: ten
minutes is longer than the drift's own period, so the two would measure different states, and a GO
would come to depend on not catching a bad minute. Three minutes apart measures one state three times.
```
for i in 1 2 3; do printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(awk '/^MemAvailable/{print $2}' /proc/meminfo)"; [ "$i" -lt 3 ] && sleep 60; done
```
Take the **lowest** of the three, divide by 1024, and require **>= 374 MB**. That is 374 = 124 (the
measured cost of a second colour) + 150 (the floor the gate enforces with it up) + 100 (the margin
rule of 2026-12-27).
**NO QUIET PERIOD IS REQUIRED FOR THIS READING.** Traffic does not move MemAvailable: 4,226 headless
requests in 16 minutes, and the front's RSS at the busiest minute (142.2 MB at 596 requests) was the
**lowest** of the five points in the window. So do not wait for a lull — wait for the number.
**GO:** the lowest of the three is at or above 374 MB. **NO-GO:** under 374 MB — stop, log the three
readings with their timestamps, and re-read later. A NO-GO that is re-read is evidence; a NO-GO that
is re-litigated is not.
**WHY THE READINGS MOVE, SO YOU DO NOT CHASE IT:** the front's V8 heap cycles across a ~36 MB band and
that band matches the ~39 MB swing in MemAvailable; it comes back on its own. `front_rss` minus
`front_anon` is the file-backed side — the build artefact — and that should be flat.
**THE ONE BOUNDED LEVER, AND ITS BOUND:** if the lowest of the three is under 374 MB and the front has
not been restarted today, restart the front **once**, wait 60 s, take the three readings again, and
accept that answer. **One restart, one re-read, then accept it.** Do not restart a second time because
the number moved a little — that is the loop this sentence exists to stop. And if you do take the
lever, flip promptly: the old colour's RSS refills at roughly 0.17 to 1 MB a minute after a restart,
so a restart buys a window, not a state.

## 5. The flip — paste this line
```
MV_MIN_AVAILABLE_MB=330 MV_MIN_AVAILABLE_MB_AFTER=250 MV_MAX_SWAPOUT_PAGES=16384 \
/home/ubuntu/bin/mv-flip.sh <full40> <nf-eco> <nb-eco> <rf-eco> <rb-eco> <full40> <prev-full40> \
  <old-front-app> <old-back-app> 3050 8040 3046 8036
```
All three numbers are **required**; the script refuses with a named message if any is missing or is
not a whole number. There is no permissive fallback for any safety bound in this script — typing
nothing is not safer than typing the right thing, it is a refusal.
- `MV_MIN_AVAILABLE_MB=330` — the box's pre-start bar.
- `MV_MIN_AVAILABLE_MB_AFTER=250` — floor 150 + margin 100, the rule derived on 2026-12-27.
- `MV_MAX_SWAPOUT_PAGES=16384` — **derived, not chosen:** 2.4x the 6,673 pages attempt 4 measured
(2026-12-22 09:03 ruling), and the number every flip has actually run — the live flip's log reads
`bound 16384 pages`. The "2048 pages = 8MB" you may find in older comments and in one evidence file
is a **stale comment**, not a tighter rule: real flips have swapped out 4,434, 7,684 and 9,250 pages
and passed, and the swap gate runs **after** Caddy moves, so a bound under those buys a rollback and
the 34–76 s API gap rather than safety. If you are ever told to pass a different number, get it from
main in writing and change it here first.

## 6. Watch for the readiness reads
The log must print, for each read the prerender makes:
```
readiness read /api/safety/tips answered in <ms>ms (budget 800ms, page: /safety, /en/safety)
readiness read /internal/community-snapshot answered in <ms>ms (budget 4000ms, page: the caste pages ...)
```
**GO:** both, each inside its budget. **NO-GO:** `READINESS READ FAILED` — the flip has already
refused, the old colour is serving, nothing was baked. Stop.
## 7. Watch for the page gate
**GO:** `postflip page gate: every prerendered route first response was clean`.
**NO-GO:** `refuse_page_gate_red_prestop` — old colour still serving, Caddy untouched.

**What "every prerendered route" is, and what it is not.** Measured 2027-01-02 against main
21dc924f, with the gate's own 5adbc934 baseline:

- The app has **113 static page routes** (57 Telugu, 56 English) and **24 dynamic route patterns**
  (12 each). The build prerenders **122 route entries**: 84 of the 113 static routes, plus 38
  generated instances of four patterns (blog/[slug] 12, castes/p/[n] 6, channels/p/[n] 10,
  districts/p/[n] 10).
- The gate requests those 122 and **cannot request the other 29 static routes**, because they are
  `force-dynamic` or read cookies and so carry no `.meta` for it to enumerate: 11 internal
  auth-gated dashboards, 6 member-account pages, 4 redirect-only routes, and 8 that carry copy a
  visitor reads.
- **Four of those eight are the pages the copy gate compares: /safety, /en/safety, /pricing and
  /en/pricing.** So /safety, the page this gate was written for after the 2026-12-22 bake, is not a
  page this gate has ever requested. The manual reads and the copy gate are the only cover it has
  had.
- **Dynamic route patterns are asserted by neither gate.** 20 of the 24 have no prerendered
  instance at all; the four that do are covered only as the instances the build generated, never as
  the pattern.

**The copy gate compares the app's static routes: all 113 of them.** The set is generated from
`frontend/src/app` by `frontend/scripts/copy-route-set.mjs`, committed as
`deploy/host/mv-copy-routes.txt`, and checked against the app in CI, so a new page cannot be left out
by nobody remembering a list. Ten routes was 8.8 percent of the app, and in the week before this
was written 22 of the 30 routes that changed were outside it.

**What it does with a route it cannot compare.** A route that answers anything but 200 has no page
body, so it is printed as `NOT COMPARED` on every run and **fails the pass unless it is declared**
in `status-<sha>.txt` with the status and a reason; the declarations for a release are printed by
`mv-capture-routes.sh statuses <sha>`. At the 2027-01-02 baseline 15 of the 113 answer non-200 to an
anonymous request: 14 session-gated dashboards and compatibility redirects at 307, and
/admin/erasures at 404 while the release that adds it is not live. A route that could not be
fetched fails on either colour, and a route the capture does not hold is not a route that passed.

**A 200 that serves nothing is not a page that passed.** Comparing two colours catches change and
never emptiness: a route that bakes an empty shell on both colours compares equal and reads green.
So the copy gate also fails any 200 whose visible text is under 200 characters, or under 60 percent
of what the old colour served (`THIN`); a release that means to shrink a page declares it in the
expectations file like any other change. What this still does not catch: a page that keeps its
navigation and footer and loses only its body while staying above both floors. On the 122
prerendered entries the page gate's per-route byte floor is the check for that class. On the 8
visitor-copy static routes outside it, and on the member pages, the THIN floor is the only check
there is, and it catches an empty page rather than a stripped one.

**Run it against the subject you think you are running it against.** The first attempt at measuring
this on the box printed `captured 10 routes` and exited 0: the route file's path went through a
quoted heredoc, never reached the box, and the wrapper fell back to the script's own ten-route
default. What caught it was the count printed beside the name. Every run of this script prints how
many routes it captured or compared, so read that number against the number you passed: a run whose
count does not match its subject is a failure, not a success, and it is the one failure that reads
exactly like a pass.

**Neither gate asserts a dynamic route pattern.** /p/[slug], /vendors/[id], /castes/[slug] and the
other 24 patterns have no finite URL set before a flip. A green page gate plus a green copy gate now
means 122 prerendered entries plus 113 static routes, 15 of them declared not compared. It does not
mean the site.

Re-measure these numbers when either set changes.

## 8. Watch for the swap gate, after the Caddy move
**GO:** `SWAP GATE PASS` — pswpout delta under the bound, MemAvailable above the floor, no OOM.
**NO-GO:** it restores the old colour itself and the log reports the 34–76 s API gap.

## 9. Verify, in this order
```
curl -s 'https://manavivaha.in/healthz?cb=1' | jq -r .buildId    # the full 40 you flipped TO
pm2 jlist                                                        # both apps online, 0 restarts
curl -s -o /dev/null -w '%{http_code}\n' 'https://manavivaha.in/'        # 200
curl -s -o /dev/null -w '%{http_code}\n' 'https://manavivaha.in/privacy' # 200
curl -s -o /dev/null -w '%{http_code}\n' 'https://manavivaha.in/api/health' # 200
curl -s 'https://manavivaha.in/healthz?cb=1' | jq .edge_forwarded_header # visitor_shaped... must be 0
curl -s 'https://manavivaha.in/healthz?cb=1' | jq .trusted_proxy_allowlist # configured must be true
```

**THE EDGE MUST KEEP ADDING `X-Forwarded-For`.** The application's server rate class treats a
loopback request with no forwarding header as its own render and gives it a 600-a-minute tripwire
allowance instead of a visitor's 20. A Caddy change that drops the header - a removed
`reverse_proxy`, an added `trusted_proxies`, a `header_up -X-Forwarded-For` - makes every visitor
the server class and silently lifts the anonymous limit. Nothing errors and nothing logs. The
health payload's `edge_forwarded_header.visitor_shaped_requests_classified_server` is how you would
see it: 0 is healthy, and anything that climbs after a config change means the edge changed.
`deploy/ci/check-edge-forwarding.sh` refuses such a candidate before it can be installed.

## 10. Report the four facts separately
**merged / artefact published / flipped / live-verified** — each with its sha, each naming the
instrument that produced it (a release lookup, a `sha256sum -c`, a flip log line, a buildId read).
Never merge two of them into one sentence: they fail independently.

## 11. If you have to abort — read this before you decide
- **Every gate aborts itself before Caddy moves.** A refusal at memory, readiness, page gate or
  route compare costs a wasted window and nothing else: the new colour is removed, the old colour
  keeps serving, Caddy is untouched.
- **The manual abort is not to be called.** `/home/ubuntu/bin/mv-flip-abort.sh` exists for an
  authorised exercise, not for a tired decision at 11pm.
- **A Caddyfile edit is not a safe rollback move either.** Restoring an older Caddyfile restores its
  ports too, and if that copy predates the current matchers it will not terminate `/api` or forward
  the client address; check both with `bash deploy/ci/check-edge-forwarding.sh <candidate>` before
  reloading anything.
- **Once Caddy has moved, the rollback is a RE-FLIP to the old release**, not a reload — the
  previous colour is stopped, so there is no idle colour to point at. That costs the **34–76 s API
  gap** measured on 2026-12-27. Decide knowing the price, not after.

---

*The three numbers in step 5 are the whole rule. Everything else here is bookkeeping around them.*

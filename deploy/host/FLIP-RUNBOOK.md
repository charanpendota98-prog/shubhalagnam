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

**A RELEASE IS A TAG AT A SHA, AND THE TAG IS THE TARGET. LIVE IS COMPARED TO THE TAG, NEVER TO THE
BRANCH.** The intended release is fixed when its `build-<sha8>` tag is pushed, and it does not move
when main moves. On 2027-01-01 main advanced while the release artefact was still being built; the
intended release stayed `5adbc934`, the artefact was built from `5adbc934`, and the flip went to
`5adbc934` while main was somewhere else entirely. So read the tag that names the release you are
shipping, not the branch:
```
git ls-remote --tags origin 'build-*' | grep build-<sha8>
```
**GO:** the tag exists and points at the full 40 you are about to flip to. **NO-GO:** no tag, or a tag
whose sha is not the one the staged artefact was built from - the tag is the only thing that pins a
release, and `main` at any later moment is a different sha by design.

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

**THE SCRIPT NOW MEASURES THIS THE SAME WAY YOU JUST DID.** Since 2027-01-01 every memory gate inside
`mv-flip-sameport.sh` compares the MINIMUM across a stated window and prints the window beside the
number, because the bars were being compared against a single instant: on an idle box MemAvailable
moved 36 MB in sixteen minutes (333,320 -> 322,960 -> 349,740 kB, load 0.00), so one reading near a
bar passes or fails by luck. Two windows, because the two places cost different things: the
pre-stop window is fifteen samples five seconds apart (70 s of span, free - nothing has stopped
yet), and the in-outage window is three samples a second apart (2 s, because every second of it is
public and ten extra seconds on a 22-second gap is 45 percent more downtime for a measurement). The
short window catches an outlier and not a slow trend, which is what it is for: the trend is the
pre-stop window's job, and the in-outage read exists to catch what the stop itself did to memory. A
manual reading and the script's own gate should agree; if they disagree, the script's log line
names its minimum and its window, and that line is the one to argue with.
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
```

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
- **Once Caddy has moved, the rollback is a RE-FLIP to the old release**, not a reload — the
  previous colour is stopped, so there is no idle colour to point at. That costs the **34–76 s API
  gap** measured on 2026-12-27. Decide knowing the price, not after.

---

*The three numbers in step 5 are the whole rule. Everything else here is bookkeeping around them.*

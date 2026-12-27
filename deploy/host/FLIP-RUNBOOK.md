# FLIP-RUNBOOK — the cutover, step by step, for someone doing it tired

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

## 2. Confirm the artefact is that sha
```
bash /home/ubuntu/bin/stage-artefact.sh <full40>
```
**GO:** it prints `STAGED_READY` (sidecar verified, `release-1/BUILD_SHA` inside the tarball is the
same 40). **NO-GO:** `NO_RELEASE_RUN`, `NO_ARTEFACT_YET`, or any mismatch — restart nothing, flip
nothing, report.

## 3. The box is green
```
sudo /home/ubuntu/bin/mv-unit-alert-pending.sh          # must exit 0
sudo -u manavivaha bash -lc 'PM2_HOME=/home/manavivaha/.pm2 pm2 jlist' | jq -r '.[] | "\(.name) \(.pid) \(.pm2_env.restart_time)"'
curl -s 'https://manavivaha.in/healthz' | jq -r .buildId
```
**GO:** no pending alert, exactly the two live apps, the buildId is the live one. **NO-GO:** any
pending alert, a third app, a restart count you cannot account for.

## 4. Memory, before you start
```
SAMPLES=5 INTERVAL_S=15 COST_MB=124 bash /home/sandbox/would-a-colour-fit.sh 144.24.144.218
```
**GO:** `verdict=FITS` (the minimum decides; the median is printed beside it).
**NO-GO:** `TIGHT` or `NO` — stop and report the number.
**THE ONE BOUNDED LEVER, AND ITS BOUND:** if it is TIGHT and the front has not been restarted
today, restart the front **once**, wait 60 s, and read again. **One restart, one re-read, then
accept the answer.** Do not restart a second time because the number moved a little — that is the
loop this sentence exists to stop.

## 5. The flip — paste this line
```
MV_MIN_AVAILABLE_MB=330 MV_MIN_AVAILABLE_MB_AFTER=250 \
/home/ubuntu/bin/mv-flip.sh <full40> <nf-eco> <nb-eco> <rf-eco> <rb-eco> <full40> <prev-full40> \
  <old-front-app> <old-back-app> 3050 8040 3046 8036
```
Both memory numbers are **required**; the script refuses with a named message if either is missing.
250 is floor 150 + margin 100, the rule derived on 2026-12-27. 330 is the box's pre-start bar.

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

*The two numbers in step 5 are the whole rule. Everything else here is bookkeeping around them.*

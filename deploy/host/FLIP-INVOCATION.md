# The flip, as one command you can read before you run it

This is the invocation for a blue/green flip on the Manavivaha box: the arguments in the order the
script takes them, the environment values that matter, the lines it prints at each checkpoint, and
the command that reverses each outcome.

It is a companion to `MOVING-TO-A-NEW-BOX.md`, which covers moving the site to a new box and has
one section on the flip that follows. Where the two overlap they agree. This file has what that
one does not: the command itself.

`mv-flip.sh` is authoritative. Its usage line at the top of the script is the argument order, and
if this file ever disagrees with it, the script is right and this file is a defect.

## 0. Before anything: the box must be running the script from the release

The box runs `/home/ubuntu/bin/mv-flip.sh`. That copy is not updated by shipping a release, and a
flip run with a stale copy runs stale logic while reporting current facts. On 2026-12-24 the box
copy was one release behind the tree, which would have run the old step order and printed the old
gap figure.

    sha256sum /home/ubuntu/bin/mv-flip.sh /home/ubuntu/bin/mv-flip-refusals.sh

Compare against the release tree you are flipping:

    git -C /home/ubuntu/shubhalagnam show <sha>:deploy/host/mv-flip.sh          | sha256sum
    git -C /home/ubuntu/shubhalagnam show <sha>:deploy/host/mv-flip-refusals.sh | sha256sum

At `f1a84cf` those are:

    b7c86bd1b06adac4aa21c665507e147737fbf6b954edd02b2f70c26a602311a3  mv-flip.sh
    19361225754f6264cbf7695e5ded8678ab6e54d3731cd978425904938631fcd8  mv-flip-refusals.sh

Both scripts are byte-identical at `9d622e88` and `f1a84cf`, so those two values cover both.
A mismatch is a stop: install the release's copies into `/home/ubuntu/bin`, re-hash, then go on.

**The release name is `artifact-<sha12>`, twelve characters, not eight.** `artifact-0933261c`
404s and reads exactly like a failed publish; the release for that build is `artifact-0933261ca53a`,
and the asset inside it is `release-<sha40>.tar.gz`. Query the twelve-character form, and if it 404s
say "no release named that" rather than "no release published" - the two are different faults and
only one of them is the publish step's.

Two files the load curve needs are installed the same way and are new with this step:
`mv-load-curve.py` and `mv-load-gate.sh`, from the release's `deploy/host/`. If they are missing the
flip refuses at the curve rather than skipping it (section 3b), so install them with the scripts.

## 1. Read the numbers off the box, do not carry them in your head

A flip alternates between two port pairs. The colour serving now is the old side; the idle side is
where the new colour starts. The port lives in the eco file, in the launcher, and in the argument
list, and all three must say the same number.

    sudo -u manavivaha pm2 jlist | python3 -c 'import json,sys
for a in json.load(sys.stdin):
    e=a.get("pm2_env") or {}
    if e.get("status")=="online": print(a["name"], e.get("pm_exec_path",""))'

    for f in /home/ubuntu/eco-front-<new_sha8>.json /home/ubuntu/eco-back-<new_sha8>.json; do
      python3 -c 'import json,sys
d=json.load(open(sys.argv[1]))
a=d["apps"][0]
print(sys.argv[1], a["name"], a.get("env",{}).get("PORT"), a.get("env",{}).get("BACKEND_URL"))' "$f"
    done

Two rules, both learned by getting them wrong:

* The new front's `BACKEND_URL` must name the NEW backend's port. It is baked per colour, so a
  front started against the wrong port bakes empty pages and the memory gate never notices. The
  flip's post-start preflight reads it from the process (`/proc/<front pid>/environ`), not from
  the eco, and refuses when the port disagrees.
* A new port that equals an old port is a stop, not a warning.

## 2. The dry run

    /home/ubuntu/bin/mv-flip.sh --dry-run \
      <new_sha40> \
      /home/ubuntu/eco-front-<new_sha8>.json /home/ubuntu/eco-back-<new_sha8>.json \
      /home/ubuntu/eco-front-<old_sha8>.json /home/ubuntu/eco-back-<old_sha8>.json \
      <new_sha40> <old_sha40> \
      manavivaha-frontend-<old_sha8> manavivaha-backend-<old_sha8> \
      <new_front_port> <new_back_port> <old_front_port> <old_back_port>

It prints one line per privileged operation, in order, and ends with a count and a failure count.
Read the order rather than the count: the page-gate line must appear before the line that stops the
old backend. If it does not, the box copy is stale (section 0).

The rollback ecos are the CURRENT colour's. They are what a hold or a refusal restarts.

## 2b. The build that writes the launcher, and the port it refuses to guess

    PM2_USER=manavivaha ./deploy/build/build-release.sh <sha40> --artifact <release.tar.gz>

The backend port is **not** a parameter with a default any more. It comes from the NEW colour's
eco - `/home/ubuntu/eco-back-<new_sha8>.json`, `apps[0].env.PORT` - which is the same place the
flip reads it, so there is one source of truth and it is not this script. Three refusals, all
before anything moves into place:

* **`BACK_PORT` unset and no eco readable** - the build stops. Unset is the state that wrote 8027
  on 24 Dec, so unset has to be loud. Pass `BACK_PORT=<port from the eco>` or
  `MV_ECO_BACK=<path to the new colour's eco>`.
* **`BACK_PORT` set and disagreeing with the eco** - stops and names both numbers: the eco says X,
  the environment said Y. The eco wins or the build stops; it is never quietly overridden.
* **the eco's PORT missing, zero, or not a number** - stops.

The same eco also names the app pm2 will start (`apps[0].name`), and the build writes `name=` into
`run-api.env`. A disagreement stops the build too: pm2 starts the eco's name while the flip stops
and rolls back by it, so the release would run under a name the flip is not managing - healthy,
serving, and invisible to the flip's checks. With no eco on disk the written name is accepted and
the log says it was not corroborated.

It is deliberately NOT read from the previous release's `run-api.env`: that file holds the port of
the colour that is **serving**, and a flip puts the new colour on the other port. Carrying the
serving port forward builds a launcher for the port the old backend still holds, which is the same
refusal as 8027 with the colours swapped.

Before this the default was 8027 on a box running 8036/8038: on 2026-12-24 the backend booted on
8027, logged `Application startup complete`, and the flip refused after sixty seconds waiting for
8036. Read the port out of the eco (section 1) and pass it, rather than trusting a number in a
script.

## 3. The flip

    sudo -u ubuntu env \
      MV_MIN_AVAILABLE_MB=430 \
      MV_STORE_PATH=auto \
      MV_MIN_AVAILABLE_MB_AFTER=150 \
      MV_MAX_SWAPOUT_PAGES=16384 \
      MV_MEM_WAIT_S=300 \
      /home/ubuntu/bin/mv-flip.sh \
      <new_sha40> \
      /home/ubuntu/eco-front-<new_sha8>.json /home/ubuntu/eco-back-<new_sha8>.json \
      /home/ubuntu/eco-front-<old_sha8>.json /home/ubuntu/eco-back-<old_sha8>.json \
      <new_sha40> <old_sha40> \
      manavivaha-frontend-<old_sha8> manavivaha-backend-<old_sha8> \
      <new_front_port> <new_back_port> <old_front_port> <old_back_port>

**`MV_MIN_AVAILABLE_MB=430` is not the default, and the number is 430 rather than 400.** The
script's own default is 300. 318MB of headroom produced the 29,790-page swap refusal on 2026-12-24,
which is why 400 was passed through 25 December. On 2026-12-26 the flip ran at 430 and that is what
saved it: the pre-start reading was 447MB, sixteen seconds later at launch it was 421MB, and the
script refused with `MemAvailable 423MB below 430MB; waiting (0s of 300s)`, waited, saw the reading
recover, and only then started. **Had the command still carried 400 it would have started at 421MB**
- below the 445MB a two-colour window actually needs (a fresh pair peaks at 295MB: backend ~117MB,
front ~178MB, staggered) and only 13MB above the 400 it would have passed on. So the protective
number is 430 and it belongs in the command, not in one lane's memory.

`MV_MAX_SWAPOUT_PAGES` is assigned by the script rather than defaulted the way the others are, so
pass it explicitly too if you want the value in the log to be the value you chose.

**Not in the script, and it has to be read by hand in the minute the flip starts:** `SwapFree` at
3,600,000kB or more. The swap gate measures a `pswpout` delta, an OOM delta, a `MemAvailable` floor
and a rise in swap in use. It has no absolute `SwapFree` floor.

    grep -E 'MemAvailable|SwapFree' /proc/meminfo

## 3b. The login load curve, which runs inside the flip and can refuse it

Between the route comparison and the stop of the old backend, the flip runs the login load curve on
the NEW colour. That is the last moment where the new colour is up, has passed the page gate and the
route comparison, and is still off-traffic: after the next line the old backend is stopped and the
site's API is down until Caddy moves, so a curve taken later would be a curve against a serving
colour. Forty concurrent password hashes aimed at the live colour is a deliberate degradation of the
site a visitor is using, and "there are only 21 members" makes that look harmless rather than safe.

What it measures: page p95 at 1, 5, 10, 20 and 40 simultaneous logins against an idle baseline taken
first, plus the logins that actually hashed and the ones a limiter or a lock refused. Forty is the
number that answers the question, because forty is where the cliff was - 592.1 ms p95 with a 1606.3
ms maximum before #714, against 6.7 ms at sixty on the sandbox after it. Every number in that family
came from a sandbox with one CPU where `PW_HASH_POOL_SIZE` resolves to 1, so the tool prints the
resolved value and the CPU count on one line beside the curve: if it resolves to 1 on this box too,
the pool is not what is holding the line and the attribution has to be argued from the bounds.

Three outcomes:

* **it ran and forty was valid** - the flip continues, and the numbers are in the log and the record.
* **it ran and forty was not valid** - the flip continues and says so. A bad number is a fact about
  the box; whether it holds a release is main's judgement, not the script's.
* **it could not run at all** - the flip REFUSES before stopping the old backend, with the old colour
  still fully serving. That is deliberate: a step that can be forgotten during a flip is a step that
  will be. The message names what is missing, which is normally that `mv-load-curve.py` and
  `mv-load-gate.sh` have not been installed into `/home/ubuntu/bin` (see `BOX-ONLY-SCRIPTS.md`).

The single deliberate opt-out is `MV_LOAD_CURVE=0`, and it writes `skipped by MV_LOAD_CURVE=0` into
the flip record rather than hiding the gap.

The member phones it drives are locked for fifteen minutes per phone per client, and the client is
the box itself, so no member's own login is affected by the probe.

## 4. What it prints, and what a failure there means

    flip start sha=... new=<nf>/<nb> old=<of>/<ob> expect=... prev=...
    cold-tree identity: front tree is exactly its manifest, backend tree is exactly the artefact's backend
    migration apply / migration gate: every migration ... recorded or exempt
    PREFLIGHT OK [static] ...                    ecos readable by the app user, ports free, names unused
    MEMORY GATE [before-start]: MemAvailable NMB >= 400MB
    RESIDENT GATE: only the live pair is resident (front PID, backend PID)
    SWAP GATE: baseline pswpout=N pages, SwapFree=NkB, oom events so far=N; bound 16384 pages, floor 150MB
    admin-key guard ok: ... carries the live key
    starting the new backend on <nb> alone, so its boot peak is paid before the front's
    real read /api/safety/tips answered in Nms on <nb> after Ns ... now starting the new frontend on <nf>
    new front serves <sha> on <nf>
    PREFLIGHT OK [post-start] ...
    new colour: build ..., caste hub 200 twice
    MEMORY GATE [before-stopping-old]: MemAvailable NMB >= 150MB with the new colour up
    SWAP GATE: PASS - pswpout delta D/16384 pages, swap in use rose R/16384 pages, MemAvailable NMB >= 150MB, no OOM event
    load curve: running on the NEW colour :<nb>, before the old backend stops ...
    PW_HASH_POOL_SIZE: pid N, unset -> min(4, N cpu) -> N hashing thread(s), N cpu visible
    logins hashed refused  login p95  wall  page p95  page max  verdict
        40     40       0      112.5    124       1.6       1.6  ok
    postflip page gate: every prerendered route first response was clean
    stopping the OLD backend ... BEFORE the Caddy move, so its flush lands while the new colour is still off-traffic
    old backend exited after Ns; its flush has landed
    store path policy: auto -> store reloaded through the route in Nms
    caddy backup -> /etc/caddy/Caddyfile.bak-<ts>
    caddy reloaded onto <nf>/<nb>
    api probe [first] / [second] ...
    public API gap: Nms from the old backend's exit (<epoch>) to the first public answer (<epoch>)
    public buildId and an API path both answer through Caddy -> stopping old colour

Every refusal writes `flip-result-<sha40>.json` with an outcome and a detail sentence, and appends
to `flip-<sha40>.log`. Read the json first: its `outcome` says which of the paths below you are on.

Two figures in that output are not the same figure, and confusing them is how a 30-second outage
gets reported as one second:

* **store path cost** (`GAP_MS`) is how long the store reload or the backend restart took.
* **public API gap** (`PUBLIC_GAP_MS`) is the old backend's exit to the first answer through
  Caddy. On 2026-12-24 that was 30 seconds, 87% of it the prerender page gate.

Only the second one is what a visitor experienced.

## 5. Reversing, by outcome

`did_not_start`, or `did_not_flip` before the Caddy backup: nothing public happened and the script
has already removed the new colour. No command. Read the json and confirm the public health
endpoint still names the old sha.

`did_not_flip` after the old backend stopped (the store path failed): the script restores the old
backend itself, in the order that cannot clobber the store, and Caddy never moved. Verify, and read
`old_backend_restored` in the json.

`rolled_back`: Caddy had moved and a post-flip check refused. The script restored Caddy from the
backup and left or restarted the old backend. Verify the public build id. If it is wrong:

    sudo cp /etc/caddy/Caddyfile.bak-<ts> /etc/caddy/Caddyfile && sudo systemctl reload caddy
    /home/ubuntu/bin/mv-pm2.sh restart /home/ubuntu/eco-back-<old_sha8>.json

`held_awaiting_gates`: both colours are up, the old frontend still serves, the old backend is
stopped. This is the one state that needs a decision, and the reverse is two lines:

    sudo cp /etc/caddy/Caddyfile.bak-<ts> /etc/caddy/Caddyfile && sudo systemctl reload caddy
    /home/ubuntu/bin/mv-pm2.sh start /home/ubuntu/eco-back-<old_sha8>.json

The script prices that at "a few seconds of API 502". If the gates pass instead, go forward:

    /home/ubuntu/bin/mv-flip-finish.sh <new_sha40> manavivaha-frontend-<old_sha8> manavivaha-backend-<old_sha8> <new_sha40>

`completed`: **there is no un-flip script.** The reverse is the same flip with the roles swapped,
which re-runs every gate including the memory gate:

    sudo -u ubuntu env MV_MIN_AVAILABLE_MB=430 MV_STORE_PATH=auto /home/ubuntu/bin/mv-flip.sh \
      <old_sha40> \
      /home/ubuntu/eco-front-<old_sha8>.json /home/ubuntu/eco-back-<old_sha8>.json \
      /home/ubuntu/eco-front-<new_sha8>.json /home/ubuntu/eco-back-<new_sha8>.json \
      <old_sha40> <new_sha40> \
      manavivaha-frontend-<new_sha8> manavivaha-backend-<new_sha8> \
      <old_front_port> <old_back_port> <new_front_port> <new_back_port>

That works only because both trees and both eco pairs stay on disk. They are what makes a rollback
a flip rather than a rebuild.

## 6. Two things this file cannot tell you

Whether the app user can read the new tree: `build-release.sh` now refuses to ship a tree it
cannot prove that user can read (`deploy/build/env-permission-guard.sh`). The build proves it; the
flip does not repeat the proof on a tree somebody may have moved since.

Whether the site renders: that is the verifier's sweep, not the flip's. A green flip is a claim
about which code is serving, not about what the pages look like.

## 7. The three ways this work stops you, and which are not bugs

All three have stopped somebody. The first two are about the flip; the third is about the build
that precedes it.

**The box copy of `mv-flip.sh` is not updated by shipping a release.** Section 0. A flip run on a
stale copy runs stale logic while reporting current facts, and nothing in its output says so.

**`BACKEND_URL` is baked per colour, so the front must not start before its own backend answers.**
Section 1. A front started against a port that is not yet serving bakes empty pages into its
prerenders, and the memory gate never sees it: on 2026-12-24 a `/safety` page baked an empty
`<select>` into 104KB of HTML and sat wrong for 9h45m, because ISR only re-renders on the first
request after expiry.

**A build on a box without passwordless sudo now refuses rather than shipping.** `build-release.sh`
proves the app user can read the tree by reading `run-api.env` AS that user, and becoming that user
needs `sudo -n`. On a box where the deploy user has no passwordless sudo, the build stops with:

    STOP: ownership and modes look right, but this build cannot become '<user>' to prove the read
    (no matching uid and sudo -n is unavailable); refusing to assume a permission nobody checked.

That is the guard working. The alternative it replaced was shipping a tree whose `run-api.env` the
backend could not read, which starts uvicorn with whatever environment the caller happened to hold
and says nothing about it. Fix the sudoers rule; do not remove the guard. A rebuilt box is where
this bites first, because its sudoers file is written by hand.

# Signed-in harness for the two blocked proofs

Two probes that create their own members and hold real member sessions, so neither
needs a phone number a person controls.

    ./harness/run.sh <sha>                 # from the repo root: check out that sha, run both probes

The tree is pinned by argument and recorded in each report as `tree`, from
`git rev-parse HEAD`, so a pass always names the build it ran on. Live is not main:
at the time of writing live is d0dce131 (tree a5a5769f) and main is 0e08aba8.

## What it needs

- A checkout of the repo (public on GitHub, clone works), passed in `$REPO`; the
  default is `/workspace/shubhalagnam`.
- Python 3.11 with `backend/requirements.txt` and `backend/requirements-test.txt`,
  passed in `$VENV`; the default is `/workspace/venv311`. `run.sh` builds both if missing. 3.10 is too old
  (Pillow 13 needs 3.11); `uv python install 3.11` is the quick route.
- Nothing else. No live member data, no seeding, no writes to manavivaha.in.

## How a member and a session are made

Every member comes from the app's own write path, in a store built by the repo's
`test_storage.isolate_test_stores`:

1. `POST /api/register` with a synthetic 10-digit number, a password and a photo
   (a portrait from the repo's own `scripts/calibrate_photo_dup.py` plus per-pixel
   noise, which is how the repo's guard test gets past the blur check). Returns 200 and
   sets `mv_member_session` + `mv_member_csrf`.
2. `POST /api/control/profile/{id}/action {"action":"approve"}` with an owner control
   session (`POST /api/control/login`, then the `x-control-csrf` header). Needed because
   the search surfaces only serve approved profiles.
3. `POST /api/auth/login-password {phone, password}` — a member session, and **no OTP is
   used anywhere on this route**. This is the whole reason the phone-number ask was never
   necessary.

The photo gate takes the app's own sandbox bypass (`MANA_VIVAHA_SANDBOX=1` +
`MANA_VIVAHA_SANDBOX_FACE_BYPASS=1`); it prints its own notice and refuses if any
production marker is set. Blur, quality and text checks run for real.

## probe_sweep.py — the four-surface sentinel sweep

Five members, four of them load-bearing:

| member | why it exists |
| --- | --- |
| viewer one (Groom) | reads every surface |
| viewer two (Groom) | sends the second interest, so both sends are a member's first send and the credit balances match |
| target one (Bride) | **filled** star/rasi/gothram and set `birth_details=per_viewer` through `POST /api/profile/{id}/grants/settings` |
| target two (Bride) | **never filled** them, and made the **same** per-viewer choice |

The control is the part that is easy to get wrong: target two must make the same
per-viewer choice as target one, otherwise a field like `dob` (filled by both, visible for
the one on the default public setting and withheld for the other) shows up as a difference
that is not a leak. With the choice matched, the only thing separating the two records is
whether the three values exist.

The birth values are distinctive (`Ashwini` / `Mesha` / `Kashyapa`) so a leak can also be
found by scanning the answer text for them.

Surfaces compared, target one against target two, as viewer one:

- `GET /api/search/{tsap_id}` — the comparison arrays
- `GET /api/search?gender=Bride&limit=50` — the row for each target
- `POST /api/interest/send` — one send per target, from viewer one and viewer two
- `GET /api/matches/compatibility-radar/{viewer}/{target}`
- `GET /api/matches/{viewer}/insights/{target}`

Two verdicts per surface, and they are both recorded so the JSON cannot disagree with the
prose: `clean` (no sentinel value, no *unexplained* difference) and
`clean_counting_every_difference`. Anything that may legitimately differ goes in
`EXPLAINED_PATHS` with its reason — today that is only `owner_message_preview`, the
recipient's own notification text, which describes the **sender** and therefore differs
when two different viewers send.

Filter oracles, because the search filters read the same withheld keys:
`star=<her star>` vs `star=Bharani`, `rasi=<her rasi>` vs `rasi=Vrishabha`, and
`skip_same_gothram`. A filter that returns the restricted member under her own value and
nobody under a different value answers the question the payload refuses.

Reports: `sweep-report.json`; full answers in `payloads/`.

## probe_restore.py — the closed credential and the restore route

One member plus one other, both created the same way.

1. Close through `POST /api/profile/{id}/delete {"intent":"delete","reason":"privacy_concern"}`
   → 200, status `deleted`, `erasure_state` pending, `erasure_due_at` set.
2. Sign in again with the same number and password → `closed_only: true`, `profile: null`:
   the closed screen's credential, in `mv_member_session`.
3. Present that credential to: `GET /api/profile/{id}` (must refuse),
   `POST /api/profile/{other}/restore` (must refuse), `POST /api/profile/{id}/restore`
   (the one door it exists to open), then `GET /api/matches/{id}` after the restore.

### The red half, which is what makes the green mean something

A 200 on its own could come from a blind harness. To check the probe is sensitive to the
fix:

    git -C /workspace/shubhalagnam worktree add --detach /tmp/prefix <sha>
    # remove these two lines from _require_session_before_lookup in /tmp/prefix/backend/main.py
    #     if closed_door and closed_identity(request):
    #         return
    HARNESS_BACKEND=/tmp/prefix/backend HARNESS_TREE="<sha> mutated" \
        /workspace/venv311/bin/python /workspace/harness/probe_restore.py   # expect 401

## What these probes are not

The tree's code executed in-process (FastAPI `TestClient`), not the deployed process and
not a browser. A pass is a pass on the code that is serving, with the serving process
itself not exercised.

# Handover: the served-bytes half of the "could not look" guard

Status: **built** as `frontend/scripts/read-state-served.test.mjs` (patch 29), wired as
`npm run test:readstate-served` and as a CI step after `npm run build`. This file is the design
as it was built, with the three places where the design was wrong corrected in the text rather
than left for the next reader to discover. It is not a plan any more; it is the record of what
the gate does and why it is shaped the way it is.

## What it proves

The static guard (`scripts/read-state-distinguishable.test.mjs`) proves a reader *can* express
"could not read". It cannot prove the state reaches the bytes. `/safety` is the proof that the
gap was real: the code had a fallback, the served page still showed a chooser with zero options,
and a green guard never noticed.

## The three states, per surface

For each surface under test, fetch the served HTML in three runs and assert:

| run | backend | assertion |
|---|---|---|
| ok | healthy | the surface's content marker is present, so a uniformly broken run cannot pass |
| empty | healthy, payload with nothing in it | bytes differ from the failed run |
| failed | no listener on the backend port | bytes differ from the empty run |

The failure condition is `empty` and `failed` producing **identical bytes**. That is the defect.

## Mechanics, as built

1. Build the frontend once; the step runs in CI after `npm run build`.
2. Start **three** copies of the standalone server, each with its own `BACKEND_URL` — one
   healthy, one empty, one pointing at a dead port. Three servers, not three requests to one,
   because these pages cache per process (`revalidate 300`): one process serves one state, and
   three requests to one server measure one state three times. **Correction:** this file
   originally said to reuse the gate's existing single server on 3111. That cannot work.
3. Fetch each surface with node `fetch` and assert on the HTML string, never on the hydrated
   DOM. Playwright runs the page's own JavaScript, which repairs exactly the state under test,
   which is how the defect stayed invisible.
4. A surface whose healthy run lacks its content marker is reported as "the fixture is wrong, so
   this surface cannot be judged" rather than failed. That refusal is the point: a gate that
   guesses from a stale build produces a confident green about nothing.
5. Positive controls (`/search/[id]`, and `/vendors/[id]` through its layout) must pass before
   the test is allowed to fail on anything. A control failure is a fault in the test.

## Surfaces

- `/safety` (te and en) — the subject. The chooser renders in the served HTML when the backend
  answers; an unreadable payload still serves an empty chooser that looks exactly like a payload
  with no categories.
- `/org/[slug]` (te and en) — **not** covered by the served-bytes gate, and the reason is
  corrected here. The route's only server read returns `res.status === 404`, and its `catch`
  returns `false`, which means "do not 404". So an unreachable backend serves the portal shell
  rather than a 404 — deliberately, because turning an outage into "this portal does not exist"
  is the worse lie. The collision is that the shell's bytes are identical whether the portal
  exists or the read failed, and the portal body is a client component, so there is no
  server-side marker to assert. **Correction:** this file originally said a live portal reads as
  a missing one. It does not.
- `/vendors/[id]`, `/search/[id]` — the positive controls, both of which already answer
  "unknown".

## What the marker should be

`data-read-state="ok|empty|failed"` on the element that renders the content, or on its nearest
stable container, in the server-rendered HTML and not added after hydration.

## Client-only reads

A read that happens after hydration cannot be measured in served bytes. The org portal and the
member hub's support tickets already carry three states in their components; what holds them is
a browser-gate spec (`tests/org-portal-read-state.spec.ts`, a hold, and the control dashboard's
five reads in `tests/control-five-reads.spec.ts`, a guard), with the endpoint routed to 503
rather than stopped, because a stopped backend and a 503 are different events and only one of
them is what a member meets. **Correction:** this file originally named SupportWidget's config
as the client-only case. SupportWidget renders a WhatsApp link from static config and performs
no read at all.

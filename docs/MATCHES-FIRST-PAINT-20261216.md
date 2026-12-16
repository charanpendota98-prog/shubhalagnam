# Matches page: first paint (2026-12-16)

Plan items covered here: WT-01, MT-01, MT-02, MT-03, MT-04, FLT-07, STA-04.

## What the page served before

`/matches` was 202,725 bytes of prerendered HTML (`/en/matches` 179,743) for a
visitor who cannot use any of it: the whole filter panel, every caste, district,
education, occupation and astrology option in both languages, 201 `<option>`
elements. The page then mounted, showed "searching…" while a debounced search
request ran, and only from that request's answer learned that the visitor had to
sign in.

## What it serves now

- **WT-01.** The filter panel renders only after the session probe answers, so it
  is not in the document the visitor is sent. Measured on a production build
  (`BACKEND_URL=https://manavivaha.in npm run build`, `.next/server/app/matches.html`):
  **202,725 -> 107,963 bytes** Telugu, **179,743 -> 102,587 bytes** English, and
  `<option>` elements **201 -> 3**. Both are under the plan's 120 KB bar, by the
  panel-deferral route as well as by the size route.
- **MT-01.** The "searching…" state is gone. Nothing is searched until the
  session is known, and a signed-out visitor never triggers a search request at
  all. The sign-in card is in the served HTML, so it does not wait for a network
  round trip: measured with Chromium emulation, the card is painted at **490-562 ms**
  at 390 and 1440 (4 Mbps / 20 ms RTT profile) and at **1,802-1,882 ms** on a harsh
  1.6 Mbps / 150 ms profile, where the document competes with the page's own chunk
  preloads for the same pipe. The 1-second bar is met on the first profile and not
  on the second; the verifier should say which profile it used.
- **STA-04.** Both first-frame states (skeleton and sign-in card) are rendered and
  CSS shows exactly one. The class comes from an inline script that reads
  `mv_member_csrf`, the readable cookie the same login response sets and that the
  frontend already sends back as `X-CSRF-Token`; it expires with the session and
  logout deletes it. Checked: a browser without the cookie gets `gate: block,
  skeleton: none`; with it, `gate: none, skeleton: block`. A stale hint costs one
  moment of skeleton and can never show results to a signed-out visitor, because
  the probe still decides.
- **MT-02.** The gate names three unlocks (matching profiles, saved searches,
  hide-seen) above a sign-in button and a register link.
- **MT-03.** Decision recorded: **hard gate**. The results are gated; the filters
  are not, because a visitor who sets filters before signing in is the visitor
  this page wants. No blurred preview while the site has no approved profiles,
  because a preview of an empty list is worse than an honest wall. Revisit when
  approved profiles exist.
- **MT-04.** Filters are mirrored into the address bar (also what FLT-03 asks for:
  both range bounds visible and shareable), and the gate's sign-in link carries
  `?next=<current page with filters>`. The login page now honours `next`, but only
  for a same-site absolute path (`/x`, never `//host` or `/\host`); until now the
  two existing `/login?next=%2Fmatches` links on this page went nowhere, because
  login always pushed `/requests`.
- **FLT-07.** Hide-seen and hide-requested are disabled for a signed-out visitor,
  in the desktop panel and the mobile sheet, with the existing "works when you are
  signed in" line attached through `aria-describedby`.

## Guard

`frontend/scripts/matches-first-paint.test.mjs` (in `test:structure`, 5 blocks)
fails the build if the sidebar loses its `showFilterUI` guard, if the search runs
before the session resolves, if either first-frame state or its CSS rule goes, if
the gate stops naming its three unlocks, or if login starts honouring an
off-site `next`.

## FLT-05: Hindu-only fields, second patch

Star, rasi and dosham were offered to every visitor: the desktop panel had an
"Astrology details" block and the mobile sheet had an Astrology tab, neither of
them looking at the religion filter. A search for Muslim or Christian still got
the full Hindu astrology panel. That is the religion-first rule broken on the
page that matters most.

- Filters: the astrology block and the mobile Astrology tab render only when the
  religion filter is Hindu, and changing the religion away from Hindu clears any
  star, rasi or dosham already chosen and returns the sheet to the Basics tab.
- Result cards and the profile page: a row or profile that states another
  religion no longer shows the nakshatra/rasi, gothram or dosham rows, not even
  empty. A payload that states no religion keeps today's behaviour, because the
  data cannot prove either way; that is the open end of this item and it needs
  the row payload to carry religion (or the engine's guarantee) before the rule
  can be enforced on data rather than on the stated field.
- Checked at 390 and 1440 with `?religion=Muslim`: no Astrology tab, no rasi or
  nakshatra text, no dosham text. With `?religion=Hindu` both are back, so the
  fix does not over-correct.
- Guard: frontend/scripts/hindu-only-astrology.test.mjs (5 blocks).

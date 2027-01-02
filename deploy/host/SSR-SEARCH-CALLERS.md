> **The data now lives in `deploy/host/ssr-search-callers.json`, and it is generated and gated.**
> `frontend/scripts/ssr-search-callers.mjs --write` regenerates it from a build, and the frontend CI
> job runs `--check` against that build, failing on a caller ADDED or REMOVED and on a change in the
> count of chunks with no module path. This page is the explanation of why the list matters; it is no
> longer the list. It was accurate on 4f6f7bef by coincidence rather than by any check - the modules
> it names had not changed since 5adbc934, so their content hashes held - which is exactly the
> fragility the gate removes.

# Server-side callers of `/api/search`

Written 2027-01-01 against the build that is live: **`5adbc9346d6b0b55055df4c982087212fe3b73cc`**,
read from `/healthz` on the box in the same run as the chunk scan.

## Why this list exists

A `fetch` issued by the Next server carries no visitor `X-Forwarded-For`, so the backend sees
`127.0.0.1` and every visitor shares one bucket. A `fetch` issued by the browser goes through Caddy,
which sets the visitor's address, so each visitor gets their own.

The buckets are not loose, and they are keyed on the client address by the search routes
themselves (`backend/hardening.py`, `SEARCH_READ_LIMITS`, applied at `backend/main.py:6829`):

| caller | cap | window |
| --- | --- | --- |
| not signed in | **20 requests** | 60 s |
| signed in | 120 requests | 60 s |

A server-side fetch carries no member session, so it is charged as **anonymous: 20 per minute for
the whole site**. That is the reason this list is worth keeping: a page that starts reading
`/api/search` on the server does not add one request per visitor, it spends a budget every visitor
shares.

`GET /api/search` also carries the generic rule `(120, 60)` in `RL_RULES`. The search routes apply
the tighter `SEARCH_READ_LIMITS` themselves, so the anonymous figure is the one that binds.

## The list, per chunk, on `5adbc934`

Taken from the built chunks, not from the source tree:
`grep -rl --include='*.js' '/api/search' .next/server` → **7 chunks**.
Of those, **2 execute in the Node process** and 5 are client code that ships inside an SSR chunk
(a `"use client"` module's `useEffect`/handler does not run during SSR, so it does not spend the
loopback bucket). A further 5 chunks under `.next/static` carry the same string and are browser
code only.

| # | chunk (`.next/`) | source | where it runs | URL it asks for | cost |
| --- | --- | --- | --- | --- | --- |
| 1 | `server/chunks/[root-of-the-server]__14dbrxg7wl1-4._.js` | `frontend/src/proxy.ts:122`, path built by `frontend/src/lib/entity-miss.mjs` | **server** (the proxy, on every `/search/{id}` and `/en/search/{id}` request) | `${BACKEND_URL}/api/search/{ID}` | 1 anonymous hit per profile page view; `AbortSignal.timeout(400)`, `cache: "no-store"`, a `missing` answer remembered 60 s per instance |
| 2 | `server/chunks/ssr/src_app_(telugu)_search_[id]_0fcpd5x_7b879._.js` | `frontend/src/app/(telugu)/search/[id]/page.tsx` (`readProfileOnce`, deduped by `profile-read-cache.mjs`) | **server** (page render and `generateMetadata`) | `${BACKEND}/api/search/{ID}` | 1 anonymous hit per profile page view; `serverReadNoStore`, one read per request through a `WeakMap` keyed on `headers()` |
| 3 | `server/chunks/ssr/src_app_(telugu)_biodata_biodata-client_tsx_0v5uwgd80xg5b._.js` | `frontend/src/app/(telugu)/biodata/biodata-client.tsx` | browser | `/api/search/{ID}` | visitor's own bucket |
| 4 | `server/chunks/ssr/src_app_(telugu)_matches_page-client_tsx_07bcb-na902hr._.js` | `frontend/src/app/(telugu)/matches/page-client.tsx` | browser | `/api/search?<filters>` | visitor's own bucket |
| 5 | `server/chunks/ssr/src_app_(telugu)_search_[id]_ProfileView_tsx_0f55kr358b7km._.js` | `frontend/src/app/(telugu)/search/[id]/ProfileView.tsx` | browser | `/api/search/{ID}` | visitor's own bucket |
| 6 | `server/chunks/ssr/src_app_(telugu)_second-marriage_page-client_tsx_0lc0o0anwhw0y._.js` | `frontend/src/app/(telugu)/second-marriage/page-client.tsx` | browser | `/api/search?second_marriage=true&limit=60` | visitor's own bucket |
| 7 | `server/chunks/ssr/src_components_control_Dashboard_tsx_0tjzbi03astig._.js` | `frontend/src/components/control/Dashboard.tsx` importing `components/Showcase.tsx` | browser (control dashboard) | `/api/search/facets?limit=60` | control-session bucket |

### What one profile view costs

**Two** server-side reads of `/api/search/{id}`: the proxy's existence probe (#1) and the page's own
read (#2). The `WeakMap` in `profile-read-cache.mjs` collapses the page's three calls into one; it
cannot collapse the proxy's, because the proxy runs before the page and holds no such scope.

So ten profile page views in one minute exhaust the 20/60 anonymous bucket that every visitor
shares. After that the probe gets a 429, which `classifyEntityStatus` treats as `unknown` (the page
renders rather than 404ing, by design), and the page's read also gets a 429, which costs that view
its per-profile metadata and falls back to the site card.

This is the number to watch when the next server-side caller is added, and it is why the count of
server-side callers should stay at two.

## What no longer calls it, and reads like it does

- `frontend/src/lib/community-snapshot.ts` — the hub count moved to `/internal/community-snapshot`,
  which the public edge cannot reach. Its `/api/search` mentions are the docstring explaining why.
  In the build, `/internal/community-snapshot` appears in `server/chunks/_1ujnotsmw72sn._.js` and
  the `castes/[slug]` chunk, and `/api/search` does not.
- `frontend/src/app/(telugu)/second-marriage/page.tsx` — the build-time read was removed on purpose
  (two builds of one commit produced different bytes). Its comment names `/api/search`; the fetch in
  that route is the client one at row 6.
- `frontend/src/lib/match-results.mjs` — parses the response; it never fetches.
- `frontend/src/lib/entity-miss.mjs` — builds the probe path; the proxy fetches.
- `frontend/src/proxy.ts` also mentions `/api/search/` in a comment beside the regex rule.

## How to regenerate this list

From the live tree on the box, so the answer is about what is served rather than what is in the
source:

```
T=/home/ubuntu/manavivaha-front-<sha8>/.next
grep -rl --include='*.js' '/api/search' "$T/server" | sort      # every server chunk that mentions it
grep -rl --include='*.js' '/api/search' "$T/static" | sort      # browser-only chunks, for contrast
grep -o '.\{90\}/api/search.\{120\}' <chunk>                    # the call site, in the built bytes
```

Read the context, not the filename: a chunk under `server/chunks/ssr/` is a chunk that the SSR pass
uses, not proof that the code inside it runs on the server. The question is whether the `fetch` sits
in a `"use client"` module (browser, its own bucket) or in a server module or the proxy (Node, the
shared anonymous bucket). Rows 3-7 above are client code and are listed so that a change in that
classification is visible, not because they cost the shared budget.

When this list changes, that is the review signal: a new row that runs on the server is a new charge
on a 20-per-minute budget every visitor shares.

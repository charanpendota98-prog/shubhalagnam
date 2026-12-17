# Route cache policy

What each kind of response in `frontend/next.config.mjs` is allowed to be cached by,
and the one case this file cannot cover.

Set 2026-12-17 with the account-route fix. Everything here is measured with plain
requests against a production build (`BACKEND_URL=... npx next build && npx next
start -p 3000`), not asserted from the config.

## The rules

| Response | Cache-Control |
| --- | --- |
| A page the app really has (`/`, `/about`, `/matches`, `/pricing`, `/en/about`, …) | `public, max-age=0, s-maxage=600, stale-while-revalidate=600` |
| Account routes: `/me`, `/requests`, `/en/me`, `/en/requests` | `private, no-store, max-age=0, must-revalidate` |
| The not-found catch-all (`app/(telugu)/[...missing]`, `app/(english)/en/[...missing]`) | `private, no-store, max-age=0, must-revalidate` |
| Hashed assets and images (`png`, `jpg`, `webp`, `avif`, `svg`, `ico`, `woff2`, `mp4`) | `public, max-age=86400, stale-while-revalidate=604800` |
| The two self-hosted fonts | `public, max-age=31536000, immutable` |

## Why the page rule is a list and not a pattern

`headers()` matches request paths, not responses. A blanket rule over "every
extensionless path" also matched paths that do not exist, so a 404 inherited the
public ten-minute cache and a shared cache could keep answering 404 for a route we
had just shipped. The page rules are therefore generated from `src/app` at config
load: a new page gets its rule without anyone remembering this file, and a path that
does not exist matches only the catch-all, which is `no-store`.

Order matters inside the array: a later entry overrides an earlier one for the same
header key. The catch-all rule sits before the per-page rules for that reason, and
the account rules sit after them.

## Known limitation: a 404 returned by a page that exists

A 404 that comes from a real page still carries that page's public header, because
the response belongs to that route rather than to the catch-all.

Measured, after the fix above:

```
GET /blog/some-post   404   Cache-Control: public, max-age=0, s-maxage=600,
                            stale-while-revalidate=600
```

`/blog/[slug]` exists and calls `notFound()` for a slug it cannot resolve, so the
response keeps `/blog/:slug`'s rule. `next.config` `headers()` cannot see a response
status, so closing this needs a mechanism that can: a route handler that returns the
404 itself, or a server-layer rule in front of Next.

It is left open deliberately. The case that caused the outage this policy was written
for was routes with no page at all (the six routes that 404'd after a deploy), and
those are the catch-all surface, which is now `no-store`. A per-page 404 is a
narrower problem with a much smaller blast radius: it can pin a missing blog post or
profile for ten minutes, not a page we just shipped.

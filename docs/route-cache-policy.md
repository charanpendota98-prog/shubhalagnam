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

## A 404 from a page that exists is not cached

A 404 that comes from a real page used to carry that page's public header, because the
response belongs to the route rather than to the catch-all, and `headers()` matches
request paths rather than response status.

That is closed by not giving a public rule to any page route with a dynamic segment.
`/blog/[slug]` exists and calls `notFound()` for a slug it cannot resolve, so its rule
was the one the miss inherited; with the rule gone, the response falls through to the
`:missing+` no-store rule, and Next's own default for a dynamic page agrees.

Measured before the change, on the live site:

```
GET /pricing                          200   Cache-Control: public, max-age=0, s-maxage=600,
                                            stale-while-revalidate=600
GET /vendors/this-does-not-exist-zz9  404   Cache-Control: public, max-age=0, s-maxage=600,
                                            stale-while-revalidate=600
```

After, on the same route shapes:

```
GET /pricing                          200   Cache-Control: public, max-age=0, s-maxage=600,
                                            stale-while-revalidate=600
GET /vendors/this-does-not-exist-zz9  404   Cache-Control: private, no-store, max-age=0,
                                            must-revalidate
```

A prerendered page cannot fail to resolve an id, so the static routes keep the public
rule: that is what the cache is for.

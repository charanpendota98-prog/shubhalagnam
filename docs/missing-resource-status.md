# Missing resource status

Ordinary missing pages in both locales keep the full localized server-rendered 404, including without JavaScript. The existing proxy supplies their HTTP status because separate root layouts otherwise return a minimal error shell for thrown notFound.

A URL landing in the Telugu catch-all under a reserved resource prefix now throws server notFound: api, _next, cards, photos, voice, docs, openapi, metrics, promo, icons, editorial and .well-known. These are resource/service paths, not member-facing pages. Real static assets and backend rewrites resolve before the catch-all. A missing resource may use the minimal Next error shell; it must not return a successful 200 HTML response. No actual page route overlaps these prefixes; a static test pins that invariant.

Proxy exemptions for docs, openapi.json and metrics are exact, matching their rewrite definitions, not arbitrary child paths. Backend rewrite definitions and service authorization are unchanged. No live photo/member resource was probed; scope research used fictional missing names only.

Browser tests cover reserved missing status, prefix lookalikes, full EN/TE no-JavaScript pages, real font MIME/body size, static resources and existing redirects. No copy, member data, payment or backend changes.

## Crawler metadata on a 404, measured 2026-12-17

A 404 page should not tell a crawler it may index it, and should not advertise a
canonical. What the build actually sends, from plain requests against a production
build:

| Path | Status | robots meta | canonical |
| --- | --- | --- | --- |
| `/no-such-page-mv-proof` (catch-all) | 404 | `noindex`, then `noindex, nofollow` | none |
| `/en/no-such-page` (catch-all) | 404 | `noindex`, then `noindex, nofollow` | none |
| `/blog/not-a-real-post` (page-level) | 404 | `noindex`, then `index, follow` | `https://manavivaha.in` |
| `/castes/not-a-real-caste` (page-level) | 404 | `noindex`, then `index, follow` | `https://manavivaha.in` |
| `/en/blog/not-a-real-post` (page-level) | 404 | `noindex`, then `index, follow` | `https://manavivaha.in` |

The catch-all is already deliberate: `app/(telugu)/[...missing]/page.tsx` and its
English twin declare `robots: {index: false, follow: false}` and
`alternates: {canonical: null}`, and the `canonical: null` does remove the tag.

The page-level rows are the same class as the cache gap in
[route-cache-policy.md](route-cache-policy.md): a route that exists and calls
`notFound()` for an id it cannot resolve keeps its own metadata, so it still says
`index, follow` and still carries the site-root canonical. Next itself injects the
first `noindex` tag on any 404 response, which is why the status keeps these out of
an index regardless.

Not fixed here, and the reason: metadata is per route segment, so removing that pair
means changing `generateMetadata` in every dynamic route that can miss (blog,
castes, vendors, org, review, referral code), which is wider than the not-found
surface this note covers. The alternative, a status-aware hook, is the same one the
cache gap needs: a route handler or a server-layer rule, since neither
`next.config` nor `not-found.tsx` can see a response status (`not-found.tsx` is a
client component and cannot export metadata at all).

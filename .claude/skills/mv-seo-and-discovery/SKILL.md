---
name: mv-seo-and-discovery
description: Change a public route, its metadata, structured data, canonical, hreflang or the sitemap without breaking discovery, and avoid the generated-path traps. Use when adding or renaming a public page, a community or district page, or any crawler-facing copy.
---

# mv-seo-and-discovery

Crawler-facing copy is a claim like any other, and a generated path is a second
implementation of a route that can disagree with the first.

## 1. Metadata and locale

- Every public route carries metadata in both languages. `getLocalizedPageMetadata`
  and `src/lib/metadata-i18n` own it; the audit reports `metadata_i18n` when a route has
  only one.
- Build locale URLs with `localeHref` from `src/lib/locale-path.ts`, driven by
  `locale-routes.json`. Never hand-build an `/en` prefix: the mapper also handles
  query strings, hashes, external URLs, assets and unknown routes, and a test proves
  every published pattern round-trips.
- A page that holds typed input or a single-use token declares `data-lang-keep` instead
  of navigating. A language switch that reloads a submitted registration loses the
  verification code.

## 2. Sitemap

`frontend/src/app/sitemap.ts` builds the sitemap from route groups.

- Dates come from `src/lib/sitemap-dates.json`, generated per route from git history by
  `scripts/sitemap-dates.mjs`. One hard-coded date for every URL is a claim a crawler
  learns to ignore.
- Dynamic search results and member dashboards stay out. Only public guides and
  editorial pages are discovery destinations.
- Paginated directories use `pageHref`/`paginate` so the sitemap and the page agree on
  how many pages exist.

## 3. Structured data

- JSON-LD is serialized through `src/lib/safe-json-ld.ts`: text is escaped and must
  round-trip as JSON. A `</script>` in a title must not close the tag.
- `scripts/directory-schema.test.mjs` renders the component and asserts one script tag
  with escaped, round-tripping text.
- Schema describes what the page shows. Never mark up a rating, a review count or an
  offer that the page does not display.

## 4. The generated-path traps

- **A second implementation of "valid slug".** The proxy's 404 and the catalogue must
  agree in both directions, over the whole catalogue.
  `scripts/caste-slug-proxy-agreement.test.mjs` generates the table from the data,
  every listed slug plus a variant the catalogue rejects. Hand-written examples missed
  the other nine hundred.
- **A generated page that 404s a listed slug**, or serves a page for a slug the
  catalogue does not have.
- **A route that repaints in place** being tested by a static list of routes. The facts
  moved to the specs that exercise the real pages.
- **A missing resource answering 200** with an empty shell. `missing-resource-status`
  and `entity-miss` own the status codes.

## 5. Steps

1. Name the route and its owner file; check it is in `locale-routes.json` if it has an
   English twin.
2. Add metadata in both languages, canonical via `localeHref`.
3. Add or regenerate the sitemap date for that route.
4. If the path is generated, prove both directions: a listed slug renders, an unlisted
   one 404s.
5. Run `npm run test:static` (it includes the schema, sitemap, locale-path, robots and
   slug-agreement checks).
6. Fetch the live URL cache-busted and read the head: title, canonical, hreflang, JSON-LD.

## Mistakes this exists to prevent

- A crawler-facing sentence that is not true (#389: untruthful crawler copy rewritten).
- A sitemap where every URL shares one date.
- An English route that loses its query string on the way back to Telugu.
- A slug table typed by hand and correct on three examples.

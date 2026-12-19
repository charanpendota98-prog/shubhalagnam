# Playbook: SEO

**Last reviewed:** 2026-12-19, cycle 20:51 IST. A playbook rots silently, so the date is part of the file.

Read `027-verifying-what-the-site-does.md` for the cross-lane rules. This file is only what this lane owns. The deep version, with the steps and the handoff, is `../skills/served-bytes-and-guards.md`; this sheet is what a run reads first.

**Every entry here is a habit or a guard. A habit gets a guard within a week or it is deleted, and this file says which it is.**

## 1. What this lane owns
What a crawler receives: robots policy per route, the sitemap and its dates, canonical and hreflang between the two locales, page titles and metadata, and the open-graph card. It does not own page copy, page layout, or the release process. A title that reads wrong to a member is a copy question and goes to that lane, even when the same string is the `<title>`.

## 2. Invariants it must not break
- Search results stay `noindex` but followed, and the profile route keeps its own robots policy in both locales: `frontend/scripts/search-robots.test.mjs:13`, `:18`, `:26`.
- Every sitemap route carries its own generated revision date, read from the generated file rather than a literal: `frontend/scripts/sitemap-dates.test.mjs:12-36`.
- Every English dynamic route states its own English title instead of inheriting the Telugu one, and an unknown route answers 404 from the server: `frontend/scripts/dynamic-route-metadata.test.mjs:29`, `:55`.
- An editor's title keeps its standalone brand; the locale suffix is added only to unbranded titles: `frontend/scripts/cms-title.test.mjs:5`, `:12`.
- Locale mapping is reversible and query- and hash-preserving: `frontend/scripts/locale-path.test.mjs:4`.

## 3. Proof standard
Served bytes, per locale, with the URL, the fetch time, the byte count and the release id, read cache-busted. A metadata claim is quoted from the response, not from the source file that generates it. **Guard:** the five guards above hold the shapes; nothing holds the served bytes, so the report is the instrument. **What would make this report wrong:** the fetch came from a cache or a reader service rather than the origin, the bytes counted were source rather than response, or one locale was read and both were claimed.

## 4. Three mistakes this lane has made
- A 404 route served two robots metas that contradicted each other, and the report picked one. Now: report the pair and quote both, because one of them is the bug and you do not get to guess which. **Habit.**
- Sitemap dates that came from a literal, so every route claimed the same day. Now: `sitemap-dates.test.mjs` reads the generated dates. **Guard.**
- Tonight, a fetch tool served a cached, reader-processed copy of the home page (14,436 chars, `ఆధార్` ×5) while the cache-busted origin returned 196,006 bytes with none of it. A report written from the first would have accused the live site of a copy defect it does not have. Now: cache-buster plus release id, or no claim. **Habit.**

## 5. Where the open work lives
The open-graph card for a non-approved id is pinned by the test added in #528; the sitemap and robots guards are green on `b031189`. Anything about what a crawler sees in production needs the release id from `/healthz` first, because releases moved twice tonight.

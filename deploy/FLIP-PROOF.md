# What a flip proves, and what it cannot see

Written 2026-12-22, from measurements on release 5ad8e574, not from intent. Read this before you
trust a green flip.

## What the flip refuses on, before Caddy moves

1. **Cold-tree identity.** The new front tree on disk is exactly the tree its tarball carried:
   same file set, same names, nothing added, nothing missing. Asked before any new process
   starts, because the running app writes its own route cache into `.next/server` - 805 files
   from one pass over the routes, 891 after three and a half hours of traffic - so the question
   can only be asked while the tree is cold.
2. **Backend identity.** The new backend tree is exactly the backend the artefact carried, 615 of
   615 files. A shortfall is a failure, not a floor.
3. **Declared status.** Every prerendered route answered with the status the build recorded for
   it.
4. **Rendered bytes**, for the pages whose build status is 200: a non-empty `<title>`, a non-empty
   `<h1>`, at least one `<option>` in any `<select>` it carries, and not Next's error shell.

## What the page pass actually asserts

It enumerates 129 routes from the build's own `.meta` files under `.next/server/app` and requests
each one once, over loopback, reading the **first** response - no retry, no redirect following.
Of those 129: 126 are prerendered pages and 3 are non-page artefacts; of the 126, 120 declare a
200 and 6 do not. So assertion 4 runs on 120 routes, assertion 3 on all 126, and the 3 artefacts
get neither.

## What none of it covers

- `/favicon.ico`, `/robots.txt`, `/sitemap.xml` - listed, not asserted.
- The bodies of the six pages that do not declare 200: the four declared 307, `/_not-found` and
  `/_global-error`.
- Anything with no `.meta` in the build: force-dynamic pages, request-time rendering, the app's
  route handlers.
- The backend API on 8027. The flip's probe checks `/api/health` and the served buildId, and that
  is all.
- Every subresource: no CSS, no JS chunk, no image, no font. A page whose bundle 404s passes.
- Everything the client does: hydration, dead buttons, a failed client fetch.
- Content. A wrong price, a wrong number, a wrong name all pass. It reads structure, not words.

## The two claims a green flip does not make

The artefact's MANIFEST does not list `.next/server/route-cache`, because those files are runtime
output - so the served page bytes are covered by the page pass and by nothing else.

And a release-artifact run existing on the commit is not the same claim as these bytes being that
run's bytes: on 2026-12-22 the run's publish step was skipped and the asset was uploaded by hand
with the owner PAT six minutes later, and the provenance guard passed it.

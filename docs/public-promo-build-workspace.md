# Public promo asset cleanup

## Scope and rollback

Branch: `fix/public-promo-reference-guard`  
Base: `a3819e0e59baa6fa402e6a2bf540ea42700e10fe` (tree `27803ecd8ef12b178ef8c69659dc243b92b604ef`)  
No push and no pull request.

Rollback: this is a local branch based on the named commit. To discard the change set, reset this branch to `a3819e0e59baa6fa402e6a2bf540ea42700e10fe` (or remove the local branch after switching away). The original assets remain recoverable from that base commit. No live files or production data were changed.

## Outcome

Deleted 26 public image/video assets, two obsolete generators, and the CSS-only `.wedding-story__image` rule. Removed the two default-avatar paths from each of the proxy and service-worker allowlists, four entries total. No current page/component route references the deleted promo assets. The homepage's `WeddingStorySection` remains in place; its current path uses the `cs-media`/`/scenes/*.webm` system, not the old promo film or `.wedding-story__image` CSS selector. No files under `frontend/public/scenes/` or current editorial hero assets were changed.

The no-photo states already use gender emoji/icons and text, and `/search/[id]` uses the normal `HeroBackdrop` when `bandPhoto` is null. There is no stock portrait fallback, so the root portraits were not needed for an empty-photo state.

The deleted set contains 24 files with clearly identifiable human faces: 12 of the 13 zero-hit promo files, all 10 generator-only story/cine files, and both root portraits. The remaining two deleted images are `wedding-flatlay.jpg` (objects) and `hero-wedding.jpg` (a blurred couple/background with no identifiable face). Repository inspection found no source, creator, copyright, or consent record for the face-visible set. This does not establish whether the images are real or AI-generated, or where they originated; this change does not claim that they were downloaded.

The eight retained promo assets are `film/f1-garlands.jpg` through `film/f5-jeelakarra.jpg`, `hero-bg-ultra.jpg`, `wedding-film.mp4`, and `wedding-film-mobile.mp4`. They are object/detail imagery without identifiable faces and are inputs/outputs of the retained manual-only `build-hero-film.py`. That script is not invoked by the app, package build, CI, Docker, or deploy configuration; no current page consumes its films. It remains the folder's only generator, a build-workspace tool whose outputs have no runtime consumer.

## Classification of deleted assets

| Asset | Reference before change | Visual/provenance classification | Change |
|---|---|---|---|
| `frontend/public/promo/app-couple.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable faces; no provenance record found | Deleted |
| `frontend/public/promo/bride-card.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable face; no provenance record found | Deleted |
| `frontend/public/promo/bride-kapu.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable face; caste-named asset | Deleted |
| `frontend/public/promo/cine-blessings-hd.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable faces | Deleted |
| `frontend/public/promo/cine-couple-hd.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable faces | Deleted |
| `frontend/public/promo/cine-hero-telugu.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable faces | Deleted |
| `frontend/public/promo/cine-jeelakarra-hd.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable faces | Deleted |
| `frontend/public/promo/cine-royal-hd.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable faces | Deleted |
| `frontend/public/promo/cine-royal-wide.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable faces | Deleted |
| `frontend/public/promo/groom-kamma.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable face; caste-named asset | Deleted |
| `frontend/public/promo/groom-vysya.jpg` | No source, test, script, config, whitelist, or route hit | Identifiable face; caste-named asset | Deleted |
| `frontend/public/promo/hero-wedding-cinematic.png` | No source, test, script, config, whitelist, or route hit | Identifiable faces | Deleted |
| `frontend/public/promo/wedding-flatlay.jpg` | No source, test, script, config, whitelist, or route hit | Flatlay, no identifiable face | Deleted |
| `frontend/public/promo/cine-1.jpg` | Input to obsolete, manually run `make_hero_video.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator inputs |
| `frontend/public/promo/cine-2.jpg` | Input to obsolete, manually run `make_hero_video.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator inputs |
| `frontend/public/promo/cine-3.jpg` | Input to obsolete, manually run `make_hero_video.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator inputs |
| `frontend/public/promo/cine-4.jpg` | Input to obsolete, manually run `make_hero_video.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator inputs |
| `frontend/public/promo/story-1.jpg` | Input to obsolete, manually run `make_story_film.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator inputs |
| `frontend/public/promo/story-2.jpg` | Input to obsolete, manually run `make_story_film.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator inputs |
| `frontend/public/promo/story-3.jpg` | Input to obsolete, manually run `make_story_film.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator inputs |
| `frontend/public/promo/story-4.jpg` | Input to obsolete, manually run `make_story_film.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator inputs |
| `frontend/public/promo/wedding-story-film.mp4` | Output of obsolete, manually run `make_story_film.py`; no runtime consumer | Sampled frames show identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator |
| `frontend/public/promo/wedding-story-poster.jpg` | Output of obsolete, manually run `make_story_film.py`; no runtime consumer | Identifiable faces; source/creator/copyright/consent not recorded | Deleted with generator |
| `frontend/public/dp-tsbride.png` | Only in proxy static-file set and service-worker public-root set; no component reference | Identifiable woman's face; current UI has no-photo fallbacks instead | Deleted; removed both allowlist entries |
| `frontend/public/dp-tsgroom1.png` | Only in proxy static-file set and service-worker public-root set; no component reference | Identifiable man's face; current UI has no-photo fallbacks instead | Deleted; removed both allowlist entries |
| `frontend/public/promo/hero-wedding.jpg` | CSS `background` URL at old `.wedding-story__image` rule; selector has no consumer | Blurred couple/background, no identifiable face | Deleted with the obsolete CSS rule |

The two obsolete generators removed are `frontend/scripts/make_hero_video.py` and `frontend/scripts/make_story_film.py`. The separate `build-hero-film.py` generator and its eight object-only files are retained. No route is confirmed to have rendered any of the deleted files.

## Reference guard and verification

`frontend/scripts/public-promo-assets-referenced.test.mjs` checks every file in `public/promo/` and root `dp-*.png` against source, tests, scripts, and config. Proxy and service-worker allowlists alone do not count as consumer references. A second test verifies that image/video URLs named in those two allowlists exist in `public/`.

The pre-deletion red run on the original tree was `cd frontend && node --test scripts/public-promo-assets-referenced.test.mjs`: the reference subtest failed and listed exactly 15 zero-hit candidates (13 promo assets and the two root portraits); the allowlist-existence subtest passed. After deletion and whitelist cleanup, `npm run test:public-promo-assets-referenced` passes 2/2 tests. Combined with `node --test scripts/service-worker-cache.test.mjs scripts/media-layout.test.mjs`, the post-change result is 45/45 tests passing.

The post-change exact-name scan used `rg -n -F` with all 26 deleted basenames against `frontend/src`, `frontend/tests`, `frontend/scripts`, `frontend/public/sw.js`, `frontend/package.json`, and `frontend/next.config.mjs`. Output: `no-matches`. The four DP entries are absent from the two allowlists, and the remaining generic `/promo/` service-worker prefix is not a deleted filename.

## Build, route checks, and fresh-profile service-worker install

Build, built-route smoke, and fresh-profile service-worker install were NOT run locally because this checkout has no `frontend/node_modules/.bin/next` and no `frontend/node_modules/.bin/playwright`, and `npm ci --no-audit --no-fund` timed out at 120 seconds. The gate is therefore the first build. The first live check after the next deploy must include a fresh-profile service-worker install with no 404 in the precache list.

The 120-second install timeout is a workspace constraint worth tracking: if a lane cannot install dependencies in under 120 seconds, that lane cannot produce a local build proof. This is a limitation of the workspace, not a claim that the build passed.

The source/reference scan found no route that renders any deleted asset, and the CSS-only image was on an orphan selector. The guard and service-worker tests passed, but they do not substitute for the unrun built-route and browser-install checks.

## Relevant source evidence

- Photo behavior: `frontend/src/app/(telugu)/search/[id]/ProfileView.tsx` derives `bandPhoto` only when `photo_url` exists and is allowed; `frontend/src/components/SceneStage.tsx` uses `HeroBackdrop` otherwise.
- No-photo examples: `frontend/src/components/PublicProfileTeaser.tsx`, `frontend/src/components/ProfilesOfTheDay.tsx`, and `frontend/src/components/ProfileRail.tsx` render text/icons rather than stock portrait assets.
- Current story component: `frontend/src/components/WeddingStorySection.tsx` remains imported on the home route and uses the current `cs-media` / optional `SCENE_MEDIA` flow, which is empty for all three faiths. It is not the old `.wedding-story__image` promo film consumer.
- The owner's Manavivaha rule is recorded in `/memory/knowledge/preferences/design/manavivaha-ui-design.md`: use visuals made for Manavivaha only, not downloaded photos; every site image is expected to have a source/creation record. The change removes assets whose usage/provenance could not be established without claiming their origin.

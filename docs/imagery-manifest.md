# Imagery manifest: wedding scenes

Every decorative still on the site is listed here with its scene, the community whose wedding it
shows, its pixel size, its weight and the one page it is used on. Each image has its own creation
record beside it in `frontend/public/editorial/scenes/<name>.provenance.json`; all 26 scene files
have one, written 2026-12-17 for the three cinema scenes that were missing theirs.

Rules the set is built to (Cherry, 2026-12-16):

- wedding scenes, not flower close-ups: mandapam, homam, garland exchange, pelli choopulu, church
  wedding, nikah, families, mehndi and jewellery all appear
- made for Mana Vivaha; nothing downloaded, no stock, no reference imagery
- never a member photo and never presented as a testimonial or a real couple
- no text, label, caption, logo or watermark written anywhere in the frame
- no picture repeats: one scene per page, so the same photograph never shows twice on the site

`faith` is whose wedding the scene shows. `All` means the frame carries no ritual object, so it
suits every community and is the safe default for a page that serves all three.

| Asset | Scene | Faith | Used on | Size | Weight |
| --- | --- | --- | --- | --- | --- |
| `home-note-pelli-choopulu` | Pelli choopulu first meeting: bride with a brass tray, her family seated opposite | Hindu | / (home editorial note) | 960x720 | 75 KB |
| `member-stage-neutral.webp` | Wedding table: brass tumblers, jasmine, ivory silk, laddus, lamp out of focus | All | the default backdrop, for a page that passes no scene (today the /register heading); never a named page's scene, or the default becomes a repeat | 1600x900 | 94 KB |
| `muhurtham-homam` | Priest offering ghee at the wedding homam, couple's hands joined over a coconut | Hindu | not wired, retired: superseded by `muhurtham-cinema`, kept for a future page about the homam | 1600x900 | 164 KB |
| `porutham-jathakam` | Two families reading a palm-leaf horoscope together over a brass plate | Hindu | not wired, retired: superseded by `porutham-cinema`, kept for a future page about jathakam matching | 1600x900 | 121 KB |
| `search-families` | Two Telugu families talking over tea in a living room, no ritual object | All | /search | 1600x900 | 119 KB |
| `stories-reception` | Wedding reception hall in the evening, decorated stage, guests out of focus | Hindu | /stories | 1600x900 | 137 KB |
| `blog-church-wide` | Church aisle lined with flowers, couple small at the altar | Christian | /blog | 1800x771 | 149 KB |
| `blog-article-lunch` | Wedding lunch served on banana leaves, guests' hands | All | /blog articles | 1600x900 | 130 KB |
| `vendors-nikah-hall` | Decorated banquet hall before a nikah, emerald and gold, white flowers | Muslim | /vendors/[id] | 1800x771 | 240 KB |
| `register-haldi` | Turmeric being applied at a haldi ceremony, bangles and marigold | Hindu | /register step 1 | 1100x825 | 122 KB |
| `register-mehndi` | Mehndi being drawn on a bride's palm | Hindu | /register step 2 | 1100x825 | 114 KB |
| `register-jewellery` | Bridal gold temple jewellery and jasmine on red silk | Hindu | /register step 3 | 1100x825 | 135 KB |
| `register-garland` | Couple seated at the mandapam with jasmine garlands, side view | Hindu | /register step 4 | 1100x825 | 107 KB |
| `compare-tea` | Tea and sweets on a lace tablecloth in a family home, no people | All | /matches compare studio | 1100x825 | 121 KB |
| `detail-requests` | Betel leaves, turmeric and a small brass box on red silk | All | /requests | 1600x900 | 161 KB |
| `detail-shortlist` | Folded wedding silks with a string of jasmine | All | /shortlist | 1600x900 | 168 KB |
| `detail-saved` | Gold bangles and jasmine on a velvet tray | All | /saved searches | 1600x900 | 131 KB |
| `detail-pricing` | A plate of sweets between two lit brass lamps | All | /pricing | 1600x900 | 134 KB |
| `detail-safety` | A brass box tied with gold thread beside a lamp | All | /safety | 1600x900 | 102 KB |

## Wiring

`frontend/src/lib/wedding-scenes.ts` is the single source of truth: each scene's path, size, faith
and localised alt text. `HeroBackdrop` takes a `scene` prop, `SceneStage` forwards one,
`WeddingHeroMotion` maps `HOME_HERO_SCENES` (home hero collage, one card per community) and
`/register` walks `REGISTER_STEP_SCENES`, one scene per step. A page that passes no scene gets
`DEFAULT_HERO_SCENE`.

## Retired: do not re-wire

The flower-only set is retired, not deleted: `mana-neutral-still`, `mana-neutral-detail` and
`mana-jasmine-silk-20261120` (plus its derivatives) still sit in `frontend/public/editorial/` with
their provenance records, because other records and tests reference the files. Nothing on the site
points at them any more. Do not wire them back to a page: Cherry asked on 2026-12-16 for wedding
scenes, and jasmine close-ups on red silk are exactly what he rejected.

## Contrast

The interior page strips carry their scene behind a lighter veil than the home hero, so the photo
is visible there. Measured, not eyeballed: 79 text runs across /muhurtham, /search, /blog,
/stories, /porutham, /register, /pricing and /safety at 390 and 1440, sampling the pixels under
each text box and comparing them with the rendered text colour. All 79 meet WCAG AA; the lowest is
4.59:1 (the small step numeral "02" on /search at 1440, which needs 4.5:1).

## 2026-12-16 evening - cinema pass (current hero)

The single-photo hero and the three-card band replace the earlier three-frame collage.
Collage assets are gone from the page; the band now carries the faith range further down.

| Asset | Scene | Faith | Used on | Size (px) | Weight |
| --- | --- | --- | --- | --- | --- |
| `home-cinema.webp` | Groom's hands lifting a jasmine garland over the bride's head, mandapam out of focus behind | Hindu | `/` hero, full-bleed behind the copy | 1800x771 | 89 KB |
| `muhurtham-cinema.webp` | Mandapam at dusk, marigold and lamp bokeh, shallow focus, no faces | Hindu | `/muhurtham` banner strip | 1800x771 | 99 KB |
| `porutham-cinema.webp` | Hennaed hands, bangles and a brass kumkum box on red silk, shallow focus | Hindu | `/porutham` banner strip | 1800x771 | 93 KB |
| `band-hindu.webp` | Back of the bride's head, jasmine in her braid, the groom's hand settling a strand; brass lamps behind | Hindu | `/` faith band, left card | 1100x825 | 93 KB |
| `home-cinema-mobile.webp` | Upright crop of the hero scene for phones | Hindu | `/` hero at 767px and narrower | 900x1125 | 101 KB |
| `band-christian.webp` | Bride's hands with a white rose and jasmine bouquet in a church, stained glass behind | Christian | `/` faith band | 1100x825 | 66 KB |
| `band-muslim.webp` | Bride's hennaed hands and gold bangles on emerald silk | Muslim | `/` faith band | 1100x825 | 124 KB |

Band order on `/`: Hindu jasmine-braid detail, Christian bouquet, Muslim hennaed hands. All three are detail frames with no face in the frame. Each card's
faith is page text under the frame, never drawn on the picture.

Deleted from the repo, do not restore: `home-hero-garland`, `home-hero-church`, `home-hero-nikah`
(the three posed portrait frames of the collage the user rejected) and `home-backdrop-mandapam`
(the old home backdrop).

`member-stage-neutral` was deleted with them and restored the same day: it is the value of
DEFAULT_HERO_SCENE, and the /register page heading renders SceneStage with no scene, so the
default is live. Deleting it made the default borrow the home hero and put one photograph on two
pages. A default must not be a named page's scene.

Retired but kept, because they are still plausible scenes: `muhurtham-homam` and
`porutham-jathakam`. Their records carry status retired and the reason.

Retired but kept, because they are still plausible scenes: `muhurtham-homam` and
`porutham-jathakam`. Their records carry status retired and the reason.

Phones load `home-cinema-mobile` through a `<picture>` source at 767px and narrower, so the
garland stays centred in a narrow viewport.

Motion: the hero photograph runs a 26s slow zoom (`heroDrift`) plus a one-off soft reveal
(`heroReveal`). Both are off under `prefers-reduced-motion: reduce`.

Contrast: 156 text runs sampled from rendered pixels across `/`, `/muhurtham`, `/porutham`,
`/search`, `/stories`, `/blog`, `/register`, `/pricing`, `/safety` at 390 and 1440. Zero below
WCAG AA; lowest 4.59:1 (small 14px numeral on the search page).

## Wired in code (2026-12-17)

`frontend/src/lib/wedding-scenes.ts` is the single source of truth and the table above is
reproduced by it. What each route actually requests, verified by loading the route in a browser
and reading the image requests (`frontend/tests/scene-uniqueness.spec.ts`):

| Route | Scene file |
| --- | --- |
| `/` hero | `home-cinema` (phone: `home-cinema-mobile`) |
| `/` faith band | `band-hindu`, `band-christian`, `band-muslim` |
| `/` editorial note | `home-note-pelli-choopulu` |
| `/search` | `search-families` |
| `/stories` | `stories-reception` |
| `/blog` | `blog-church-wide` |
| `/blog` articles | `blog-article-lunch` |
| `/muhurtham` | `muhurtham-cinema` |
| `/porutham` | `porutham-cinema` |
| `/vendors/[id]` | `vendors-nikah-hall` |
| `/register` steps 1-4 | `register-haldi`, `register-mehndi`, `register-jewellery`, `register-garland` |
| `/register` page heading | `member-stage-neutral` (the default: it passes no scene) |
| `/compare` | `compare-tea` |
| `/requests` | `detail-requests` |
| `/shortlist` | `detail-shortlist` |
| `/saved-searches` | `detail-saved` |
| `/pricing` | `detail-pricing` |
| `/safety` | `detail-safety` |

No scene file is requested on two routes. Pages with no assigned scene (`/login`, `/me`,
`/events`, `/spotlight`, `/referral`, `/vendors`, `/vendors/register`, `/matches`,
`/search/[id]`) render `member-stage-neutral`, the documented default: a still life with no
ritual object, so it does not read as one community's page. That default is therefore on more
than one page by design; if it reads as a repeat, the fix is more scenes, not a different default.

## Hero motion

The home hero is the only page with a clip. It is cut from its own scene still by
`frontend/scripts/build-hero-motion.mjs` (provenance and a build report sit beside the files in
`public/editorial/motion/`), so the poster and the clip are the same frame and nothing flashes:

| File | Size | Bytes | Used on |
| --- | --- | --- | --- |
| `home-cinema-wide.mp4` | 1280x548, 6s, 24fps, no audio | 174,860 | hero at 768px and wider |
| `home-cinema-tall.mp4` | 540x676, 6s, 24fps, no audio | 96,711 | hero at 767px and narrower |

The still paints first and the clip fades in only once it can play. No clip is requested at all
under `prefers-reduced-motion: reduce`, Save-Data, or a 2G/3G connection.

`public/editorial/mana-motion-hands.mp4` and `mana-motion-lamps.mp4` stay in the repo and are
**not** wired: both are 480x360, which the hero would upscale 2.7x at 1280px wide. They are kept
for a smaller placement, not deleted.

## Phone derivatives (2026-12-17)

The three faith-band frames are drawn into cards about 110px wide on a phone, so the band serves
480px-wide copies below 768px instead of the 1100px originals. Each derivative has its own
creation record beside it, so the folder stays one file to one record:

| Derivative | Parent | Size | Bytes | Used on |
| --- | --- | --- | --- | --- |
| `band-hindu-480.webp` | `band-hindu` | 480x360 | 29,130 | `/` faith band, 767px and narrower |
| `band-christian-480.webp` | `band-christian` | 480x360 | 21,622 | `/` faith band, 767px and narrower |
| `band-muslim-480.webp` | `band-muslim` | 480x360 | 38,310 | `/` faith band, 767px and narrower |

That is 89,062 B for the band on a phone against 289,900 B for the originals: 200,838 B less, and
the picture is the same picture. `srcPhone` in `wedding-scenes.ts` is the only thing that selects
them, through a `<picture>` source at 767px and narrower.

## Hindu first, and the band changes (2026-12-18)

The home band now leads with Hindu and keeps changing, which is the user's 00:57 direction: the
photos should change, multiple photos are better to look at, and Hindu is the main identity.

| Slot | Scene | Faith | Size on screen |
| --- | --- | --- | --- |
| hero | `home-cinema` (`home-cinema-mobile` on phones) + clip | Hindu | full bleed |
| lead frame, cycling | `band-hindu`, `muhurtham-homam`, `porutham-jathakam` | Hindu | 2.1fr of the band |
| side card | `band-christian` | Christian | 1fr |
| side card | `band-muslim` | Muslim | 1fr |

The lead frame advances every 6.2 seconds with a 1.2 second crossfade, first change 2.6 seconds
after the page's `load`, and only while it is on screen. It does not cycle at all under
`prefers-reduced-motion: reduce`, Save-Data or 2G/3G: there it is the first frame and nothing else.
Only the first frame is requested up front; the other two are requested when the cycle reaches
them, so nothing in the band delays a button.

`muhurtham-homam` and `porutham-jathakam` were retired on 2026-12-17 because the cinema scenes
took their original pages. They are active again here: the home band is a different page, so
neither file repeats across routes.

Phone derivatives used by the band and the note: `band-hindu-480`, `muhurtham-homam-480`,
`porutham-jathakam-480`, `band-christian-360`, `band-muslim-360`,
`home-note-pelli-choopulu-480`; desktop uses `band-hindu-720`, `muhurtham-homam-720`,
`porutham-jathakam-720`, `band-christian-480`, `band-muslim-480`. Each has its own record.

## Accepted trade: no pause control on the cycle (2026-12-18)

The lead frame changes every 6.2 seconds, which is auto-updating content that runs longer than five
seconds, so WCAG 2.2.2 wants a mechanism to pause it. There is no pause button. The reasoning,
recorded here so it is a decision rather than an omission:

- the cycle never starts under `prefers-reduced-motion: reduce`, which is the preference a person
  who does not want moving content sets;
- it pauses whenever the frame is off screen, so it only moves while someone is looking at it;
- it is decoration with no information that is only available while it moves: the same three
  scenes are on the page as stills, and every one of them is described in alt text;
- a pause button in a band of three small cards would be a new control on the home page, which is
  the kind of thing the user asked to keep simple.

If a reviewer requires a control, the smallest change that satisfies 2.2.2 is a stop button on the
lead frame that is only rendered while the cycle is running, which costs no bytes and no requests.

## The phone hero stays dark, and why (2026-12-18)

Two attempts to let the hero photograph show on a phone were measured against the contrast gate
(`tests/hero-artwork.spec.ts`, six frames, both locales, 390 and 1440) and both failed:

1. Scrim on the copy, light veil over the image: headline 3.88:1, gold second line 1.73:1. A scrim
   carried by the text's own box also cannot be measured, because the gate hides that box to
   sample what is behind the words.
2. Scrim on the backdrop, dark at the top and light from 26% down: 8 of 8 cases failed.

So the veil is unchanged: the phone hero is a dark, legible frame with the photograph as texture,
and the visible wedding photography on a phone is the band, which carries three scenes at 1.7:1
and 1:1 of the lead width plus the hero's own motion. If the hero photograph has to be visible on
a phone, the change is a taller hero with the copy in its own solid panel below the image, which
is a layout decision rather than a scrim.

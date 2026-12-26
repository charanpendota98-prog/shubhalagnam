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
| `neutral-hero-wide.webp` / `neutral-hero-tall.webp` | Ivory and gold silk over a dark polished table, three loose jasmine blossoms, daylight; no ritual object | All | the default backdrop, for a page that passes no scene (today the /register heading and seven other surfaces); never a named page's scene, or the default becomes a repeat | 1800x771 / 900x1125 | 68 KB / 50 KB |
| `member-stage-neutral.webp` | Wedding table: brass tumblers, jasmine, ivory silk, laddus, lamp out of focus | All | NOT the default since 2026-12-26: it carries a lit brass lamp and reads as a Hindu still life, which is wrong for a visitor who has not said their community. Still in the map for a page that names it deliberately; none does | 1600x900 | 94 KB |
| `muhurtham-homam` | Priest offering ghee at the wedding homam, couple's hands joined over a coconut | Hindu | not wired, retired: superseded by `muhurtham-cinema`, kept for a future page about the homam | 1600x900 | 164 KB |
| `porutham-jathakam` | Two families reading a palm-leaf horoscope together over a brass plate | Hindu | not wired, retired: superseded by `porutham-cinema`, kept for a future page about jathakam matching | 1600x900 | 121 KB |
| `search-families` | Two Telugu families talking over tea in a living room, no ritual object | All | /search | 1600x900 | 119 KB |
| `stories-reception` | Wedding reception hall in the evening, decorated stage, guests out of focus | Hindu | /stories | 1600x900 | 137 KB |
| `blog-church-wide` | Church aisle lined with flowers, couple small at the altar | Christian | /blog | 1800x771 | 149 KB |
| `blog-article-lunch` | Wedding lunch served on banana leaves, guests' hands | All | /blog articles | 1600x900 | 130 KB |
| `vendors-nikah-hall` | Decorated banquet hall before a nikah, emerald and gold, white flowers | Muslim | /vendors/[id] | 1800x771 | 240 KB |
| `register-haldi` | Turmeric being applied at a haldi ceremony, bangles and marigold | Hindu | /register step 1 | 1100x825 | 122 KB |
| `register-mehndi` | Mehndi being drawn on a bride's palm | Hindu | /register step 2 | 1100x825 | 114 KB |
| `register-jewellery` | Bridal gold temple jewellery and jasmine on red silk. RETIRED 2026-12-26: goddess pendant and deity figures on the waist belt, so it is not served to any community | Hindu | not served (was /register step 3) | 1100x825 | 135 KB |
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

`member-stage-neutral` was deleted with them and restored the same day: it was the value of
DEFAULT_HERO_SCENE at the time, and the /register page heading renders SceneStage with no scene,
so the default was live. Deleting it made the default borrow the home hero and put one photograph on two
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
| `/register` steps 1-4 | `register-haldi`, `register-mehndi`, `register-garland` (rotating; `register-jewellery` retired 2026-12-26 for deity imagery) |
| `/register` page heading | `neutral-hero` (the default: it passes no scene) |
| `/compare` | `compare-tea` |
| `/requests` | `detail-requests` |
| `/shortlist` | `detail-shortlist` |
| `/saved-searches` | `detail-saved` |
| `/pricing` | `detail-pricing` |
| `/safety` | `detail-safety` |

No scene file is requested on two routes. Pages with no assigned scene (`/login`, `/me`,
`/events`, `/spotlight`, `/referral`, `/vendors`, `/vendors/register`, `/matches`,
`/search/[id]`) render `neutral-hero`, the documented default since 2026-12-26: ivory and gold
silk, loose jasmine and daylight with no ritual object, so it does not read as one community's
page. That default is therefore on more than one page by design; if it reads as a repeat, the fix
is more scenes, not a different default. It carries CSS motion only, so it adds no bytes and no
second request.

## Hero motion

The home hero is the only page with a clip. It is cut from its own scene still by
`frontend/scripts/build-hero-motion.mjs` (provenance and a build report sit beside the files in
`public/editorial/motion/`), so the poster and the clip are the same frame and nothing flashes:

| File | Size | Bytes | Used on |
| --- | --- | --- | --- |
| `home-cinema-wide.mp4` | 1280x548, 6s, 24fps, no audio | 174,860 | hero at 768px and wider |
| `home-cinema-tall.mp4` | 540x676, 6s, 24fps, no audio | 96,711 | hero at 767px and narrower |

The still paints first and the clip fades in only once it can play. No clip is requested at all
under `prefers-reduced-motion: reduce`, Save-Data, or a slow-2g/2g connection (3g keeps the clip:
it is 97-175 KB behind an already-painted poster).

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

## Per-community first frames (2026-12-27)

The neutral pair stays the default for anyone who has not said their community. These four frames
are the counterpart for a visitor who has: the register steps after religion is asked, and the
community pages. They are **not wired yet**, and they must never be the home hero.

Each is a still life on the same dark polished table in the same upper-right daylight as the neutral
pair, with nobody in the frame, so the three read as one set.

| Asset | Faith | Scene | Size | Weight |
| --- | --- | --- | --- | --- |
| `first-christian-wide.webp` | Christian | White roses and jasmine on ivory linen, a closed book with no lettering, two gold bands, silk falling in from the top right | 1800x771 | 93,322 B |
| `first-christian-tall.webp` | Christian | The same still life upright, objects in the upper third, the lower two thirds open for a text panel | 900x1125 | 60,526 B |
| `first-christian-unity-wide.webp` | Christian | **The shipping Christian frame.** One lit ivory pillar candle in a clear glass holder, white roses and jasmine on ivory linen, two gold bands | 1800x771 | 95,696 B |
| `first-christian-unity-tall.webp` | Christian | The same still life upright, objects in the upper third, the lower two thirds open for a text panel | 900x1125 | 71,682 B |
| `first-muslim-wide.webp` | Muslim | A brass plate of dates, a blank folded document, a brass rose-water sprinkler and jasmine on ivory cloth | 1800x771 | 90,584 B |
| `first-muslim-tall.webp` | Muslim | The same still life upright, objects in the upper third, the lower two thirds open for a text panel | 900x1125 | 66,450 B |

Four frames, 310,882 B, plus the two `first-christian-unity` frames at 167,378 B, which are the
shipping Christian pair; the book pair above stays as the fallback. The Christian frame first went
into the brief as white roses, a closed book and two gold bands, and it read as a wedding rather
than a Christian wedding: the refusal list had removed the church interior, the aisle and the
crucifix, which is most of what codes Christian in a photograph. The unity candle replaced it, and
the holder became clear glass rather than brass because brass plus flame is the shape of a diya
whatever the wax is doing. That round trip is recorded in the audit of 2026-12-27 and in the
records beside both pairs. Each has its own creation record beside it, and each record carries the
refusal list the frame was judged against: a Christian frame refuses the church interior that
`blog-church-wide` already carries; a Muslim frame refuses emerald-and-gold shorthand and requires
the dates, because henna and bangles cross all three communities in Telangana.

Four clips are cut from them by `scripts/build-hero-motion.mjs` (`first-christian-wide`,
`first-christian-tall`, `first-muslim-wide`, `first-muslim-tall`), 458,645 B in total. Nothing
requests them yet: they exist so the pair matches the shape of the neutral pair, and they should be
deleted rather than carried if no declared surface ever takes motion.

The brief these were made from is `docs/imagery-briefs/per-community-first-frame.md`. Before either
frame ships, one reader from that community looks at it, and their objection is a block rather than
an input.

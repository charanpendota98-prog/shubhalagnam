# Per-community first frames: Christian and Muslim

**Status: not commissioned.** Written 2026-12-26 so that whoever draws these does not need the
conversation they came from. The neutral pair (`neutral-hero-wide`, `neutral-hero-tall`) is the
first frame today and stays that way for anyone who has not said their community.

## Where they are served, and where they are not

Decided 2026-12-26: the neutral frame stays the default everywhere. A visitor who has not said who
they are must not be guessed at, and on a matrimony site guessing wrong at the front door is worse
than being neutral. These frames go only where the visitor has already told us: the register steps,
where religion is asked before the step scenes are chosen, and the community pages.

Never the home hero. Never a page that passes no scene.

## What to make

Two frames per community, a pair built the same way as the neutral pair:

| File | Size | Served at |
| --- | --- | --- |
| `first-christian-wide.webp` / `first-muslim-wide.webp` | 1800x771 | 768px and wider |
| `first-christian-tall.webp` / `first-muslim-tall.webp` | 900x1125 | 767px and narrower |

Same still, re-composed upright, not a second photograph. The tall frame keeps its lower two
thirds open and calm for a text panel.

Four frames in total, plus the two motion clips per community built from them.

## House style, which is what makes three frames read as one set

- a still life on a dark, smooth polished wooden table
- late-afternoon daylight, from the upper right, one source
- silk falling in from the top right
- no person in the frame: no face, no hands. The neutral pair has nobody in it, and a community
  pair with hands would read as a different set rather than the same one
- the same warmth and the same table as `neutral-hero-wide`, or the three will not sit together

## The Christian frame

Refuse: a church interior, an aisle, pews, stained glass, a crucifix, an altar. A church aisle is
exactly the stock-looking frame the blog already carries (`blog-church-wide`), and repeating it is
what turns a community into a symbol instead of a family's wedding.

Draw instead what a Christian Telugu family's wedding table actually holds: white roses and jasmine
loose on the cloth, a plain white or ivory cloth, a closed book with a plain dark cover and no
lettering, gold bands resting on the cloth. One candle at most, and only if its flame has a visible
source.

**Must be in frame:** white flowers and a plain white cloth.

## The Muslim frame

Refuse: emerald-and-gold shorthand, a banquet-hall stage, a mosque interior, any Arabic or other
lettering anywhere, and a composition that is only hennaed hands and bangles. Emerald and gold is
what makes the existing `band-muslim` fail without its dates plate, and henna and gold bangles cross
all three communities in Telangana, so they identify nobody.

Draw instead: a brass plate of dates (khajur), a plain folded document blank of any writing, a small
brass rose-water sprinkler, white jasmine, on ivory or cream cloth.

**Must be in frame:** the dates. They are the one unambiguous marker in a still life.

## Never in any of these frames

A deity, a lamp or flame with no visible source, a kalash, kumkum, turmeric, betel or areca, a
garland, thread or jewellery, a red-and-gold Kanjivaram, a face or hands, and any text, label,
caption, logo or watermark. Those are the Hindu markers, and putting them in a Christian or Muslim
frame is how a set starts reading Hindu-first again.

## No frame that looks made

No symmetry the room does not have, no light with no source, no repeating silk folds, no gold thread
that goes nowhere, no dissolving card edges, no too-even jasmine. Look at the frame at 390 and at
1280 before it goes anywhere near a branch.

## Technical

- WebP quality 80, compression level 6, same as the neutral pair.
- Clips: `node scripts/build-hero-motion.mjs`, which runs a 6 second 8% centred push-in at 24 fps,
  H.264, no audio, faststart. Wide 1280x548 at crf 30, tall 540x676 at crf 33.
- Weight ceiling: the neutral pair is 138,881 B and 43,649 B for the stills and 182,530 B for both
  clips. A community pair should not exceed that.

## Provenance

Every frame gets its own `.provenance.json` beside it, with the same source line as the rest of the
set: an original image made for this project from a written brief by our own image tool, nothing
downloaded, no stock or reference imagery, no member photo, no text, label, caption, logo or
watermark anywhere in the frame. Name the source file, copy this brief's refusal list into the
`note` field, and set `faith` to Christian or Muslim. Update `docs/imagery-manifest.md` in the same
commit.

## Before it ships

One reader from that community looks at the frame and says whether it reads as their wedding.

**The reader is a person, not a checklist.** They are not signing a form that the refusal list was
followed; they are telling us whether the frame reads as their wedding. A refusal list written by one
person is still one person guessing, it just guesses with more confidence, so the reader is what
turns the guess into a check.

**Their objection is a block, not an input.** If the reader says the frame reads wrong, the frame does
not ship, and nobody overrules them on the grounds that the list was followed. A reader whose note
can be overruled is decoration within a month.

`register-khada` is the reason this section exists: it is a beautiful frame that reads as rich Indian
bridal to anyone outside Hyderabad. A frame that is right to us can still be a missed cue to the
people it is for, and only they can tell us which it is.

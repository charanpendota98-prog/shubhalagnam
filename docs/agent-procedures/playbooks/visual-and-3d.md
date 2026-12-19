# Playbook: visual and 3D

**Last reviewed:** 2026-12-19, cycle 20:51 IST. A playbook rots silently, so the date is part of the file.

Read `027-verifying-what-the-site-does.md` and `MEASURING-AND-GUARDING.md` for the cross-lane rules. This file is only what this lane owns. The deep version is `../skills/visual-upgrade.md`; this sheet is what a run reads first.

**Every entry here is a habit or a guard. A habit gets a guard within a week or it is deleted, and this file says which it is.**

## 1. What this lane owns
The scenes, the motion, the intro band, the crop at 390 and 1280, and whether the result looks made rather than assembled. It does not own the copy inside a scene, the page's data, or the release. A scene that changes what a page says is a copy change wearing a costume, and it goes to that lane.

## 2. Invariants it must not break
- The hero ships no video file and no remote media, and its motion is compositor-only and pausable: `frontend/scripts/media-layout.test.mjs:1-40`, which asserts the replacement contract rather than the film it replaced.
- A fixed overlay must leave the content it covers reachable: the clearance specs under `frontend/tests/` (`fixed-overlay-clearance`, `overlay-transient-states`), which are the ones that catch a nav sitting on top of a heading.
- One scene per route, and no second `h1` where the band already renders one: `frontend/tests/scene-uniqueness.spec.ts`, `frontend/scripts/route-frame.test.mjs:115`.
- Telugu and English render in the same weights and the same glyphs: `frontend/scripts/telugu-font.test.mjs`, `frontend/tests/telugu-font.spec.ts`.

## 3. Proof standard
A capture per state, labelled with width, locale and whether it is before or after, with the subject inside the frame and not covered by anything, and inspected as pixels rather than by DOM state. Two states are proved different by hashing the images, not by looking at them. **Guard:** the structural guards above; nothing checks that a capture shows what it claims. **What would make this report wrong:** the capture landed on the wrong element or under a fixed overlay, the two screenshots are byte-identical, or the before and after came from different builds.

## 4. Three mistakes this lane has made
- Four screenshots sent in the order after-390, after-1280, before-390, before-1280, labelled only "the before/after at 390 and 1280", so the reader took the before for the after. Now: label every capture with its state, width and locale. **Habit.**
- Twenty-six scenes built and delivered as patch files with descriptions, none on main, while the owner had been told the site was changing. Now: the rung in words, patch is not page. **Habit.**
- Tonight, a 390 capture of a section heading landed on the fixed bottom nav, and hiding the nav by selector did not help. A capture showing the wrong element is indistinguishable from a page rendering the wrong thing, which is how a rendering bug gets invented out of a capture bug. Now: assert the subject is in frame. **Habit.**

## 5. Where the open work lives
Hero motion, the crop at 390, and the scene set are the live items. Every one of them needs a capture the reader can audit, so the labelling habit is the first thing to fix in any run that produces images.

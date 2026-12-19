# Playbook: speed

**Last reviewed:** 2026-12-19, cycle 20:51 IST. A playbook rots silently, so the date is part of the file.

Read `027-verifying-what-the-site-does.md` and `MEASURING-AND-GUARDING.md` for the cross-lane rules. This file is only what this lane owns.

**Every entry here is a habit or a guard. A habit gets a guard within a week or it is deleted, and this file says which it is.**

## 1. What this lane owns
Core Web Vitals, layout stability, the hero's motion budget, and media weight on the pages it touches. It does not own page copy, SEO metadata, the release process, or another lane's components. A performance change that alters what a page says is a copy change wearing a speed hat, and it goes back.

## 2. Invariants it must not break
- The hero ships no video file and no remote media, and its motion is compositor-only and pausable: `frontend/scripts/media-layout.test.mjs:1-40`. That guard asserts the replacement contract, not the film it replaced.
- A box that will be filled later is reserved at the size it settles at, not at the size it has mid-shift. The hero container settles at 1,259 tall at 390; the LayoutShift `currentRect` height of 787 is the box at the shift. **Habit** until a test asserts the reservation against the settled box.
- An image's declared ratio is not its rendered box: with `object-fit: cover` the file's 0.80 and 2.334 render as 0.331 and 1.313. Reserve the rendered box. **Habit.**
- No per-request copy on any pricing surface, which is a copy invariant this lane keeps bumping into: `frontend/scripts/no-per-request-copy.test.mjs`.

## 3. Proof standard
A median with a spread, from alternating rounds, never a single run: `MEASURING-AND-GUARDING.md`. A change is proved when the metric moves beyond the spread and the cause is gone, not when one number is smaller. Two instruments measuring the same geometry and agreeing to three digits settles the geometry; one careful instrument agreeing with itself settles nothing. Throttled and local numbers are different findings and neither substitutes for the other: a local 0.0000 beside a throttled 0.93 is a main-thread finding, not a CSS one. **Guard:** none yet. `scripts/ab-median.mjs` is not on main as of `b031189`, so the median is still run by hand. **What would make this report wrong:** one run instead of alternating rounds, a number read at the moment of a shift rather than after settling, a measurement from source rather than from a throttled phone, or two numbers that agree because they came from the same instrument.

## 4. Three mistakes this lane has made
- A reservation built to the rect at the moment of the shift (787), which would have shifted twice. Now: reserve the settled box. **Habit.**
- A published intrinsic ratio (0.80, 2.334) treated as the rendered box, so a fix moved the metric and left the cause. Now: measure the laid-out box. **Habit.**
- Two numbers published and then withdrawn by the agent that published them, and one change cancelled because its evidence was noise. The protocol came out of that night; the lane's report now carries a spread or it carries nothing. **Habit.**

## 5. Where the open work lives
Hero motion and the settled-box reservation are the live items; the reservation assertion is the guard this lane owes next. The motion agent's harness is the missing instrument, and until it lands the proof standard above is the only thing keeping a single run out of a report.

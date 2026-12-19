# Playbook: registration and photo quality

**Last reviewed:** 2026-12-19, cycle 20:51 IST. A playbook rots silently, so the date is part of the file.

Read `027-verifying-what-the-site-does.md` for the cross-lane rules. This file is only what this lane owns. The deep version is `../skills/registration-and-capability.md`; this sheet is what a run reads first.

**Every entry here is a habit or a guard. A habit gets a guard within a week or it is deleted, and this file says which it is.**

## 1. What this lane owns
The wizard, the double-submit path, photo capture and the quality verdict, and the capability check that decides what a device can do. It does not own the copy a member reads on those screens, the grants that decide who sees a photo, or the release. A photo that is accepted but never reviewable is this lane's defect, not the reviewer's.

## 2. Invariants it must not break
- Submit has a synchronous double-click lock released in `finally`, retries use an opaque key, and only a confirmed response clears the draft or the retry key: `frontend/scripts/registration-submit.test.mjs:11`, `:19`, `:34`.
- A page that gates on a member renders the id from the session, never from storage alone: `frontend/scripts/member-id-source.test.mjs:8`, `:24`.
- Media paths are root-relative and stay on this origin: `frontend/scripts/safe-media-path.test.mjs:16`, `:33`.
- A required control has a label, an error message and a schema field, and the schema is checked in both directions: `frontend/scripts/directory-schema.test.mjs`, `frontend/scripts/a11y-static.test.mjs`.
- The photo verdicts are pinned by their own specs: `frontend/tests/photo-face-eligibility.spec.ts`, `frontend/tests/photo-quality-rejections.spec.ts`.

## 3. Proof standard
The step and control actually driven, the browser, width and locale, a screenshot per state, the suite run twice (alone and in the gate's own command), and the skip count. **Guard:** the five guards above hold the shapes; the render is only held by a browser run. **What would make this report wrong:** the page driven was not the build being served, the suite was run only alone, or the screenshots were never hashed, so one state was reported twice.

## 4. Three mistakes this lane has made
- Photo capture committed with unit tests and `tsc` green, while clicking "Take photo now" opened nothing: the tests tested the handler, not the button. Now: a render check before a capability claim. **Habit.**
- A suite that passed alone and failed in the full file run, because a module set environment variables at import that changed every later module in the same process. Now: run it in the gate's command, not only alone. **Habit.**
- Two screenshots that were byte-identical because the locale seed never took effect, so a two-locale report covered one. Now: hash before sending. **Habit.**

## 5. Where the open work lives
The photo-quality verdicts and the capture path are the live items, with the review state behind them. Anything about what a device can do is a capability measurement, so it is read from the device rather than assumed from the user agent.

---
name: mv-vision-qa
description: Capture and judge a rendered screen at 390 and 1280 in English and Telugu, decide what counts as evidence, and describe what you see in plain words. Use when merging or reporting anything a member or visitor can see, including emails.
---

# mv-vision-qa

A page is judged by looking at it. Everything else is a proxy that can pass while the
page is broken.

## 1. The four shots

Any member-facing change needs rendered screenshots at:

- **390** (phone) and **1280** (laptop), and
- **English** and **Telugu**.

320 is for overflow edges, not the design. A change that only appears at one width or
one language is a defect, not a shortcut. An email a member receives counts as
something they see: its evidence is a rendered screenshot at phone width plus its text,
not a diff.

## 2. What counts as evidence

A screenshot of the rendered page at a stated width and language, named by its state,
with the release commit or build id beside it. That is the whole list.

Not evidence, each of these has been reported as a pass and been wrong:

- **DOM state.** An element present in the DOM is not an element a person can see.
- **A computed style.** `color`, `height` and `z-index` can all be correct while the
  element sits under a fixed bar or off the viewport.
- **HTTP 200.** A 200 says the server answered, not that the page drew.
- **A green unit test or a passing type check.** Photo capture was green in unit tests
  and `tsc` while the button opened nothing (procedure 007).
- **Served HTML.** Three instruments gave three answers on one unchanged build
  (procedure 008). A skeleton string can be served and never seen.
- **An uncached fetch.** A fetch without a cache-buster returned a stale home page and
  four false defects (2026-12-19). If you quote raw bytes, cache-bust and quote the
  byte count.

## 3. Capture

```bash
cd frontend
npm run test:visual     # 8 viewports x 6 routes -> artifacts/visual/
npm run test:axe        # WCAG serious/critical on 5 routes
```

The suite flags overflow and tap-target regressions. It does not replace looking: its
own header says so. For a specific change, take a targeted shot of the page or element
at 390 and 1280 in both languages, before and after, and keep both.

## 4. Judge

Read the image. Answer, in plain words:

- What is on the screen, top to bottom, in one or two sentences.
- What is clipped, cut, overlapping or behind a fixed bar. Measure the fixed element,
  never round it: a 64px reservation for a 65px bar hid 1px of the page.
- Whether Telugu is cut: a heading sliced through the ై hook by a gradient span is a
  defect (2026-12-12).
- Whether a Latin word sits in a Telugu screen outside the keep-English list.
- Whether anything overflows horizontally at either width.
- Whether the thing the change altered is the thing you can see.

Describe the pixels, not the intention. "The heading is sliced through the hook" is a
finding. "Heading looks fine now" is the patch talking.

## 5. Before and after

Name every screenshot by its state and prove they differ. Four unlabelled shots went
out at 23:42 on 2026-12-17 and the before was read as the after (procedure 002). If
the two images are identical, the change did not land.

## 6. The guard that sees one member of its set

When you write a guard for a visual rule, ask what the full set is and whether the
assertion covers it. A 44px tap-target floor was asserted on the menu button while a
23px language toggle sat beside it, and the guard stayed green. One instance is not
the rule.

## What the report carries

The four screenshots (paths or attachments), the build id or commit, one plain
sentence per image on what is visible, what you could not see (a real device, a
screen reader, a slow connection), and Pass, Fail, Blocked or Not Tested. There is no
partial pass.

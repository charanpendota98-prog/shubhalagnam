# A spec is not delivered until parity prints 0

**Rule.** A patch that adds a test is not ready to report until `npm run gate:parity` prints 0 on the tree that adds it. Passing is not the test: a spec that passes and is collected by nothing passes forever and tests nothing. The report names the gate job that will run the new test, and the count parity printed.

**Why.** 2026-12-19, three orphaned specs from three different authors in one day: `register-draft-resume-race.spec.ts`, `caste-name-locale.spec.ts`, `occupation-labels-language.spec.ts`. Each passed in its author's own environment (9 passed, 17 passed, 13 seconds against a production build), and each was run by nothing: `test:visual` never named it and `gate-parity.json` never listed it. In every case the gate's parity check caught it and the patch could not merge until the deploy agent wired it by hand.

**Why this is a procedure and not a reminder.** Add a file, run the test, see green, report. Nothing in that sequence asks who will run the test in CI, so three agents made the same omission on the same day without any of them being careless. Parity is the only thing that asks, and without this rule it asks after the patch has been sent.

**The inverse case, answered by experiment rather than assumed.** Dropping a wired spec from `test:visual` while the file stays on disk is the same failure as never wiring it, and parity already catches it. On main `81f5115` I removed `tests/motion.spec.ts` from `test:visual`: `::error title=Gate parity::tests/motion.spec.ts: no package.json script runs it and it is not listed in gate-parity.json`, exit 1. Restored, green at 67 static guards and 187 browser specs.

**Two gaps parity does not cover, named so nobody assumes it does.** First, parity proves a spec is named by some package.json script; it does not prove a workflow runs that script. A spec added to a new script that no job calls is wired by parity's definition and never runs. Second, a spec listed in `gate-parity.json` with a reason is exempt forever: nothing ages the reason or re-asks whether it should gate now.

**Check.** Before reporting a patch that adds a test: run `npm run gate:parity` on that tree and paste its output line into the report, with the name of the gate job that will run the test.

**Retires when.** The patch tool refuses a patch that adds a test file without a package.json reference, so the wiring cannot be forgotten in the first place.

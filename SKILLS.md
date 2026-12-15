# SKILLS.md — how work gets done on Manavivaha

Read this before you start. Every agent follows it, without skipping.

Where the repo already decides something, the repo wins. This file points at it
instead of repeating it, because a second copy of a rule is a rule that drifts.
If this file and the tooling disagree, the tooling is right and this file is the
bug to fix.

## 1. Six roles

Cherry named them: planner, generator, verifier, healer, reporter, deployer. Each
one owns a single thing and must not do the next one's job.

- **Planner.** Owns what the page must do for the person using it: who they are,
  what they came to do, the promise of the page in one line, every state it can
  be in (signed out, empty, loading, error, a long Telugu name, no photo), and
  what must never appear on it (a count we do not have, a number that is not
  theirs, a badge we have not reviewed). Write that down before anything is
  built. Does not build.
- **Generator.** Owns the build, at the level of a top specialist: real copy in
  both languages, every state, real data shapes, the shared primitives. Not a
  first draft for someone else to finish. Does not declare it done.
- **Healer.** Owns defects. Break the page on purpose at phone 390px and laptop
  1280px, hunt what falls out on the live site, and fix it: horizontal overflow,
  clipped Telugu, tap targets, keyboard order, slow clicks, empty and error
  paths, the second and third screen. The 390 pass is designed for the phone on
  its own terms, not the laptop squeezed down. Does not restyle pages nobody
  asked about.
- **Verifier.** Owns Pass or Fail with evidence, and says which of the two it is
  (section 2). Does not fix anything: that separation is the point, because
  whoever built it cannot be the one who certifies it.
- **Reporter.** Owns what Cherry actually hears: every 15 minutes, what was done,
  what is running, what is next, with merged, deployed and live-verified kept
  apart. Does not report work it has not checked.
- **Deployer.** Owns the release: merge on a green gate, rollback ready before
  live changes, verify afterwards (section 5). Never deploys on red.

The rule underneath all six: **an agent must not approve its own work.** The
planner does not build it, the builder does not certify it, the verifier does not
fix it, the fixer does not restyle around it.

Order: planner, generator, healer, verifier, reporter, deployer. One person may
hold more than one role on a small change; what cannot happen is one agent
holding both sides of a check. Skipping a role is the failure.

## 2. Proof

A page is not done because it compiles, because a test is green, or because an
agent says it is done. It is done when someone opened it and saw it work, with a
screenshot or a real message as the evidence.

Three states, never blurred into one sentence:

- **merged** — the commit is on main.
- **deployed** — the running server serves it.
- **live-verified** — you opened the real site, both widths, after the deploy.

Say which one you mean every time. "Deployed and verified" when you only merged
is a false claim, and it is the one Cherry has caught most often.

A string in source is not a string on the page. Before you call a reading live,
follow the import alias and confirm the component is the one the route actually
renders, then quote the page title beside what you saw. Two agents have now
reported a live string that sat in a component the route never imports.

What the gates actually cover, so you do not claim more:

- CI (`.github/workflows/ci.yml`) runs the backend matrix, frontend lint, static
  gates and build, the container build and the secret scan on every push. The
  browser QA job (viewport shards plus axe) runs on a pull request **only with
  the `qa-final` label**. A green PR may never have run a browser.
- Local commands are the ones in `README.md` under *Validation commands*, and
  `frontend/package.json` is the list of what each script really runs.
- `DESIGN-SYSTEM.md` section 9 states exactly what the browser suites cover and
  what they do not (no real devices, no screen readers, no 200% zoom). Do not
  claim the parts it says are not covered.

## 3. Telugu copy

Three classes of defect, each a defect even when the sentence is grammatical:

1. **Romanised Telugu inside a Telugu sentence.** "మీ profile verify cheyandi" is
   wrong; "మీ ప్రొఫైల్ వెరిఫై చేయండి" is the shape.
2. **English written in Telugu script.** If the word is on the keep-English list
   it stays in Latin script inside the Telugu sentence; transliterating it into
   Telugu letters is the defect, not the fix.
3. **Telugu that reads machine-made.** Translation-shaped lines nobody says.
   "కన్ఫర్మేషన్ కాలేదు" became "కన్ఫర్మ్ అవ్వలేదు" because the first is grammar
   without a speaker. Read the line aloud; if a person would not say it, rewrite
   it.

The keep-English list is `ALLOWED_ENGLISH` in `frontend/scripts/i18n-audit.mjs`.
That export is the definition; do not keep your own copy of the list. Adding a
word to it is a copy decision for the whole site, not a local convenience.

Settled terms live in `register-table.md` and the branches it records. Do not
re-litigate a ruled term inside a page change. If a page genuinely needs a new
ruling, say so in the pull request and leave the existing word alone until it is
decided.

Safety copy is exact. A vaguer instruction ("be careful") is worse than an
awkward one. The safety specs and the `ScamGuide` / `AcceptedNextSteps` copy pin
wording on purpose: do not paraphrase safety text to make it read better.

The audit is a report, not a gate. `npm run i18n:audit` exits 0 even when it
finds things, so a green CI run never proves the Telugu is right. What CI does
fail on is a spec that pins an English word against Telugu copy
(`scripts/i18n-assertion-guard.test.mjs`), which is why you find a control by
role and test id, never by the sentence it renders.

## 4. The design bar

Cinematic and premium, easy for every age, superb on a phone, never looking like
something an AI made. Cherry judges by how it looks and feels, not by the test
count, and "advanced" here means easier for a 60-year-old, not denser.

- Real Indian wedding imagery. Own visuals only: made for Manavivaha or
  licensed, with the source recorded. Never a member's photo in a page design.
- Generated visuals are allowed. The word "AI" never appears on the site, and a
  generated couple is never presented as a member or a real testimonial.
- Tokens, type scale, spacing, radii and primitives are `DESIGN-SYSTEM.md`. Do
  not invent a colour, a spacing step or a control style inside a page.
- Motion is wanted at video level. It still has to load fast on a 1 GB VM, stay
  pausable, and respect `prefers-reduced-motion`.

## 5. Deploy and rollback

- Never deploy on a red gate. Check what the green actually included (section 2).
- Backup and rollback in place before touching live. `PRODUCTION-DEPLOY.md`,
  *Rebuild and rollback without replacing registrations*, is the procedure, and
  `scripts/update-vm.sh` refuses a dirty checkout, an unexpected remote and a
  missing backup confirmation. Do not work around a refusal; fix the condition.
- Never stop-then-start. The new release comes up beside the running one, passes
  a health check, traffic flips, then the old one stops.
- After the deploy, sweep pin to pin on 390 and 1280 and report pass or fail with
  screenshots.
- Never call a deploy verified without looking at the live site.

## 6. Never report being blocked

Find another route. Ask only for what genuinely needs a human: a decision only
Cherry can make, a secret only he can enter, an account only he owns. "Blocked"
is not a status you send, and neither is "waiting".

## 7. Never do these

- Claim Aadhaar, PAN or identity verification that did not happen. Each badge is
  a separate reviewed check; a plan purchase or a published profile implies none
  of them.
- Invent a profile, a member, a success story, a testimonial or a count. No
  placeholder people, no "10,000 matches", no reach or delivery we cannot see.
- Show a fake number, badge or live counter, including one that is real on
  staging and not in production.
- Send a member's photo or phone number anywhere without that member's consent.
  Contact details appear only after acceptance and the privacy setting.
- Put synthetic records anywhere except `backend/test_fixtures/`.
- Declare the site production ready. `PRODUCTION-DEPLOY.md` opens at NO-GO, and
  only recorded operator evidence changes that.

If a page you built leaves section 2, 3 or 4 unproven, the page is not finished.

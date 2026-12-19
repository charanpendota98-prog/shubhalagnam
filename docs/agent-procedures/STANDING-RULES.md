# Standing rules

**Status: in force.** Approved by the owner (Cherry) on 2026-12-18 at 01:07 IST, on the record of the six incidents of the night of 2026-12-17/18. They apply to every agent working on this project. A rule that cannot be checked from outside is a wish, so each one names an artefact an agent produces and a check another agent can run.

Five rules, chosen so that together they would have caught all six incidents of that night. Each names the procedures that enforce it.

## P1. Every external claim carries its evidence in the same sentence

What the page said, what the API returned, what the build served: the report gives the source, what was run, and the output. A claim with no run behind it is written as "not fetched" or "assumed".

Would have caught: the Aadhaar claim relayed to the owner (001), the "CI is unavailable" deploy premise (003), and the "₹29 on the home page" false alarm in the same report.

Retires when: the report tooling attaches the fetch to the claim automatically, so a claim cannot travel without its evidence.

## P2. Route around a system only after it fails in front of you

Before any bypass (direct push, skipping a gate, working offline from CI), the agent makes the normal call once and records the status. The bypass report names the call and its failure.

Would have caught: the merge pushed to main bypassing 11 required checks (003).

Retires when: bypasses are impossible with the credential in use, or every bypass is auto-reported by the platform.

## P3. Four words, four proofs: patch, branch, merged, live

A report may use only the word it can prove.

- **Patch**: a file exists. Nothing else is claimed.
- **Branch**: head sha and base sha, and the base is current main.
- **Merged**: a sha reachable from main.
- **Live**: a build id serving it.

"Built" is reserved for merged and verified. A patch, a branch, a merge and a live page are four different states, and no sentence may blur them.

Would have caught: the 19:15 report that described an unapplied patch as what the site does (006), and the patch left hanging off a moved base (005).

Retires when: the rung is computed by tooling and printed into the report, so no agent writes it by hand.

## P4. A new test is proven twice, on a clean tree

Alone, and in the exact command the gate runs. Both numbers in the report, skips named.

Would have caught: the suite that passed only because nothing else had run first (004).

Retires when: CI runs both modes for every new test without an agent having to.

## P5. Evidence is named evidence

Attachments are named by state, locale and width; patches by sha256 and base sha; screenshots hashed so two attachments cannot be the same image. The body lists them in attachment order.

Would have caught: the unlabelled before/after set that main misread (002).

Retires when: the harness that produces the evidence names and hashes it.

## What these rules do not do

None of them asks an agent to be more careful. Each names an artefact and a check. If a rule here cannot be enforced by a check another agent can run, it is a wish and should be rewritten or removed.

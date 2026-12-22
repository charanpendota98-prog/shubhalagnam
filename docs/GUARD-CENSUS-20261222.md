# Guard census, 2026-12-22

What this file is: for every guard this lane tried or examined, whether it went red under a
mutation of the behaviour it claims to hold, and for the ones that stayed green, exactly what
they cannot see. Written so that a reader who never spoke to this lane can find the holes
without repeating the work.

Base: main `009fbce0` for the mutation pass, `2cf6eabc` for the read-state sweep. Instrument:
delete the store write the route claims to make, then run the whole backend suite (113 test
files, 1709 tests). A mutation counts only if the code changed and the suite ran; a red from a
syntax error or a missing module is not credit.

**Nine mutations were run, one per guard. Zero went red. Eight of those guards are blind to the
behaviour they claim to hold.**

That number is the finding. It is not a claim that the gate is bad everywhere: it is a claim
about the guards for the store-mutating routes, which is where money, approval and account
identity live. The ninth mutation (row 9) is reported in full and then reclassified, because
reading the whole route showed the write I removed was not the money-critical one; it is
listed so nobody re-runs it, and it is not counted in the eight.

## 1. Guards tried under mutation

| # | Guard (behaviour it claims to hold) | Mutation applied | Result | What it cannot see | Patch |
|---|---|---|---|---|---|
| 1 | `admin_approve` persists before answering (`main.py:8136`, store write at `:8175`) | the store write deleted | 0 red, 1709 passed | nothing asserts an approval survives a restart; the response says approved whether or not anything was written | 22 |
| 2 | Email change lands on the right account | the persist removed | 0 red | no test reads the account back after the change | 23 |
| 3 | `verify/request` records the verification request (`main.py:12689`) | the persist removed | 0 red | the badge renders as requested from the response alone | 27 |
| 4 | Reset-email records the new address | the persist removed | 0 red | same shape as 2 | 23 |
| 5 | `refund` (`main.py:15283`) | the persist removed | 0 red | the 200 is the only thing asserted; nothing reads the balance after | 24 |
| 6 | `confirm` (`main.py:15268`) | the persist removed | 0 red | same shape as 5 | 24 |
| 7 | `pay/verify` (`main.py:15127`) | the persist removed | 0 red | the order was not marked paid and the receipt still rendered | 26 |
| 8 | Payment webhook (`main.py:15177`) | the persist removed | 0 red | an unknown permanent reason retried forever, an unknown retryable reason answered 200 and the entitlement was lost silently | 25 |
| 9 | `interest/send` (`main.py:9141`) | the persist removed | 0 red | **reclassified, see below** | none |

Row 9 is not a blind guard and should not be counted as one. The flagged write is the second,
bookkeeping persist; the money-critical write in that route is checked and rolled back
correctly. The lesson: read the whole route before assigning severity.

## 2. Guards examined and deliberately not mutated

A guard this lane skipped is information, and a census that lists only what was finished reads
as complete when it is not.

| Guard | Why it was not mutated |
|---|---|
| Backup import / restore (`main.py:15683`) | Its defect is a race, not a missing write. Four repro scripts proved 45 of 102 registrations dropped and durable under a concurrent restore, with the mechanism (a per-test store isolation split-brain) confirmed by reversal. A mutation would have produced a green that said nothing about the race. Patch 20. |
| The 23 store routes unnamed by any test (`route-inventory-009fbce0.tsv`) | "No test names this route" is a different finding from "the test is blind": there is no guard to mutate. Mutating them would produce a green meaning "nothing runs here", which the inventory already says. |
| Slice-assignment neighbour of the restore race | Investigated and characterised; not mutated, because the repro already established the behaviour and the patch for it was not in scope. |
| `MemberEcosystemHub` tickets, the `/me` shell | Out of scope by instruction: another lane owns those components. |

The suite itself had zero skipped tests on `009fbce0` (`skip-audit-009fbce0.tsv`, 113 files,
1709 passed, 0 skipped), which matters here: a green built out of skipped tests would have
invalidated every row above.

## 3. Read-state census (different instrument, not comparable to the above)

The mutation pass asks "can this guard fail". The read-state sweep asks a different question of
a different surface: "can this page tell an empty result from a failed read". It was done by
static analysis of every server read (`serverRead` / `serverReadNoStore` call sites) and then by
a served-bytes gate. The two counts below come from two instruments and must not be added
together.

Server readers: **11. Six can express "could not read". Five cannot:**

| Reader | What it cannot see |
|---|---|
| `app/(telugu)/safety/page.tsx` | `catch` returns `{tips: [], categories: []}`: an unreadable payload and a payload with no categories serve identical bytes. The chooser now renders in the served HTML when the backend answers (`safety-categories-in-bytes.test.mjs`), which makes the collision sharper, not smaller. |
| `app/(english)/en/safety/page.tsx` | same, English route |
| `app/(telugu)/org/[slug]/page.tsx` | `catch` returns `false`, and `false` means "do not 404" — so an unreachable backend serves the portal shell. Correct on its own terms (an outage must not become a 404), but the shell's bytes are the same whether the portal exists or the read failed. **The collision is shell-versus-shell, not exists-versus-missing** (this lane first reported it as a 404 collision and withdrew that). |
| `app/(telugu)/org/[slug]/layout.tsx` | same collision, same file pair |
| `app/(english)/en/org/[slug]/layout.tsx` | same, English route |

A separate sweep of rendered surfaces (lists, counts, conditional elements) counted, on the same
base: 2 member-facing surfaces that cannot distinguish, 5 admin reads that cannot, all in
`control/Dashboard.tsx` (`:559` castes, `:570-571` vendors, `:580` ads, `:643-644` directory,
`:774-775` demand matrix), and 15 that can. Those numbers are about rendered surfaces; the
eleven above are about server reads. Different instruments, different denominators.

## 4. The worst blind guard not patched

**The demand matrix read at `control/Dashboard.tsx:774-775`.**

The other four admin reads lose their content when the read fails; this one loses the section.
The row list is conditional on non-empty data, so a failed read renders nothing at all — no
empty state, no error, no heading. A reader cannot tell it from "there is no data", and a test
cannot tell it from a broken fixture. That is the failure mode this whole lane exists to find:
the page does not lie, it simply stops mentioning the thing.

Why it was not patched here: the five admin reads were held pending the page healer's work on
two neighbouring components, and a patch to a component another lane is editing is a conflict,
not a fix. What exists instead is a guard (`tests/control-five-reads.spec.ts`, patch 32) which
asserts the failed-read state and the Retry, and which is red on pre-patch code by design.

## 5. What this census does not cover

- Only guards for store-mutating routes were mutated. Guards for rendering, routing, copy and
  headers were not, and nothing here says they are blind.
- The read-state sweep covers server reads and rendered surfaces; it does not cover client
  fetches that never had a server read to begin with.
- One standard this lane applied and could not fully apply everywhere: a green is evidence of
  blindness only if a second, independent mutation the guard must notice also goes green. For
  rows 1-8 the mutation was checked to be live (code changed, suite ran, no skips), but the
  second-mutation control was not run for each route individually. That is the first thing a
  follow-up pass should add.

## 6. Follow-up: the second mutation, on the four money-and-approval routes

The census above reports that a mutation went green. That says nothing was watching the write; it
does not say whether a guard exists for the route at all. The two are different pieces of work,
so each route was probed a second and third time on `2cf6eabc` with mutations that break the same
behaviour another way. Three possible worlds: (a) no guard exists for this behaviour, so the fix
is a new assertion; (b) a guard exists and stayed green under a second independent mutation, so
it is misaimed; (c) a guard exists and goes red on a second mutation, so it is aimed correctly
and only the first write was unheld.

Instrument: the test files that reference each route, run one process per file (the group run
produces two false failures from cross-file store interference: `test_audit_remediations.py` and
`test_capture_provider_binding.py` both pass alone and fail together, which is why ci.yml runs
one process per file). Baseline on `2cf6eabc`, recorded so no red is credited twice:
`test_capture_provider_binding.py` 36 passed; `test_gateway_webhooks.py` 17 passed;
`test_referral_bind.py` 18 passed; `test_member_csrf_route_coverage.py` 108 passed;
`test_audit_remediations.py` **1 failed** already (`test_verification_refresh_requires_the_profile_owner`,
401 against 403, unrelated to payments and not counted anywhere below).

### Row 1 — `pay/verify` (`main.py:15633`)

| mutation | result |
|---|---|
| 1. delete `_persist_core_state()` | 0 red in all four files |
| 2. drop the response contract (`return {"success": True}`) | RED: `test_capture_provider_binding.py::test_wave34_case_c_route_captured_exact_metadata_adds_five_once` |
| 3. `paypro._persist()` reports a durable write that never happened | RED: `test_audit_remediations.py::test_payment_id_ownership_survives_a_real_module_restart` |

**World (c).** Guards exist, they are aimed at this route, and they are live: one holds the
response contract, one holds the payment ledger's durability across a module restart. What is
unheld is `_persist_core_state()` — the core-state write, specifically. The fix is one assertion
on that write, not a new suite.

### Row 2 — the payment webhook (`/api/pay/webhook`, `main.py:15690`)

| mutation | result |
|---|---|
| 1. delete `_persist_core_state()` | 0 red in all four files |
| 2. drop the response contract | RED: `test_referral_bind.py::RouteReplayTest::test_fulfillment_result_unaffected_by_referral_stage` |
| 3. `handle_razorpay_webhook` claims handled and moves nothing | RED: the same test |

**World (c), same shape as row 1.** The guard is aimed at the webhook and is live; the unheld
write is again the core-state persist.

Correction to section 1, row 8: the live route is `/api/pay/webhook`. `/api/payment/webhook`
(`main.py:7058`) is the retired legacy callback and answers 410 by design; it was not the subject
of the mutation, and a reader who greps for "webhook" will land on the retired one first.

### Row 3 — `refund` (`/api/admin/payments/{order_id}/refund`, `main.py:15789`)

No file under `backend/tests/` references the route path or calls `admin_refund(`. The only
refund routes any test names are `/api/refunds/request` and `/api/admin/refunds/{id}/resolve`,
which are the member refund-request flow, not this one.

**World (a).** No guard exists. The route is exercised only by the generic CSRF/auth coverage
sweep, which asserts who may call it, never what it writes.

### Row 4 — `approve` (`/api/admin/approve/{tsap_id}`, `main.py:8335`)

No file under `backend/tests/` references the route path or calls `admin_approve(`.

**World (a).** No guard exists, same as row 3.

### What this changes in the census

Rows 7 and 8 of section 1 are not "no guard": both routes have guards, and both are live and
correctly aimed. The unheld thing in both is one write, `_persist_core_state()`. Rows 1 and 5 are
"no guard at all" for approve and refund, which is the more serious finding and the one that
needs a new assertion rather than a redirect.

Not probed, and said plainly: confirm, the email routes and verify/request were not probed a
second time. Two finished rows beat four guessed ones, and rows 1-4 above are the four that were
asked for.

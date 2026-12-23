# Money paths: which write makes a payment durable, and how to prove a test of it

A member pays, the route returns 200, and the process dies. If the entitlement is not already on
disk, the member has paid for nothing and the store has no record that they did. This document
says which write actually puts the entitlement on disk, which routes are covered, and how to
tell a test that proves it from a test that only passes.

Written 2026-12-23 from measurements on `02437132`, after a census found that deleting
`_persist_core_state()` from `/api/pay/verify` changed nothing in 1709 tests.

## The rule

**A money route must have its effect on disk before it reports success, and the write that does
that must be named.** Naming it matters because "the store is durable" is a property of one
specific call, not of the route: `db_store.save(..., force=True)` writes immediately, while
`save(..., force=False)` may be debounced (see below) and a process that dies inside the window
loses the snapshot.

## The three writes on the verify path, and which one carries the weight

Measured by instrumenting `db_store._write_atomic` and reading the stack of every write during a
real `/api/pay/verify` request:

1. **`paypro.fulfill_order` → `persist_core_or_restore` → `main._persist_core_state()`.** This is
   the one that carries the weight. It runs after `interest.apply_payment` has applied the plan or
   the credits and after `_upsert_core_payment_record` has recorded the payment, so the snapshot it
   forces contains both the entitlement and the payment row.
2. **`main._security_middleware`** autosaves the core state after any 2xx `POST`/`PUT`/`PATCH`/
   `DELETE` (`main.py`, the "mutation autosave" block). It calls `save(...)` without `force`, so it
   writes immediately only when the debounce window has already elapsed.
3. **The route's own `_persist_core_state()`** at the end of `/api/pay/verify`.

**The route's own call is redundant, not load-bearing.** Removing it leaves the store correct
because (1) already forced a snapshot. That is why the census mutation went green: it is a genuine
no-op rather than an untested guard. Removing (1) and (3) together is also green, because (2)
covers it whenever the debounce window has elapsed. **Red is only reachable by removing all
three.**

**A mutation that proves nothing is a fact about the code, not a hole in the test.** When a
mutation goes green, the first question is whether the code has another writer, not whether the
test is weak. Here it had two.

## The debounce, and why no money route relies on it

`db_store.SAVE_DEBOUNCE_S = 5.0`. `save(payload, force=False)` writes immediately when the window
has elapsed and otherwise buffers the snapshot, flushing it on a timer. `force=True` always writes.

Money routes never rely on the debounce:

- `fulfill_order` persists through `_persist_core_state()`, which calls `DBSTORE.save(...,
  force=True)`.
- The middleware autosave is a second net, not the first one. It is allowed to be debounced
  precisely because a money route has already forced its own snapshot.

A route that mutates an entitlement and then depends on the middleware autosave is one process
death away from losing the entitlement inside a five-second window. If you add a money route, force
the snapshot in the route or in the code that applies the benefit, and say which.

## The `atexit` trap: why a durability test must kill its process

`db_store` registers `flush_pending` with `atexit`. So a test that runs the money path and lets the
process exit normally writes the in-memory state to disk **whatever the route did**. Every mutation
reads green against such a test, including ones that remove the write being tested.

A durability test must therefore end with `os._exit(0)` immediately after the route answers, so
`atexit` never runs. That is the case a durable write exists for.

`backend/tests/test_pay_verify_durable_write.py` does this: it runs the payment in a subprocess,
kills it with `os._exit`, and reads the core store back in a second subprocess. It also writes the
pre-state to disk before the payment, so a failure reads "credits 3, plan FREE" (the entitlement was
never written) rather than "the member is not in the store at all" (a different defect).

## Routes that hold the rule

Each of these mutates an entitlement or a money record and forces a core snapshot:

| Route | The write that makes it durable |
| --- | --- |
| `POST /api/pay/verify` | `fulfill_order` → `persist_core_or_restore` (forced) |
| `POST /api/pay/webhook` | the same fulfillment path, then `_persist_core_state()` |
| `POST /api/admin/payments/{order_id}/confirm` | `_persist_core_state()` after the entitlement is applied |
| `POST /api/admin/payments/{order_id}/refund` | `_persist_core_state()` after the reversal |
| `POST /api/admin/grant-plan` | `_persist_core_state()` with rollback to the pre-state on failure |
| `POST /api/control/profile/{id}/upgrade` | the same, staff path |
| `POST /api/admin/refund/{tsap_id}` | the reversal path, which refuses on a failed persist |

## Routes that correctly do not

- **`POST /api/pay/order`** and **`POST /api/pay/claim`** write only the paypro order store
  (`PP._persist()`), never the core store. An unpaid order is not an entitlement: nothing a member
  owns changes until a payment is verified, so there is nothing in the core state to force.
- **`GET /api/pay/status/{order_id}`** is a read.

The distinction is the one to keep: the core snapshot exists to make **entitlements and money
records** durable. An order in flight belongs to paypro's store and is durable there.

## Proving a durable-write test is load-bearing

1. Write the test so it reads the store a **new process** reads, not the objects the old one holds.
2. Kill that process with `os._exit` after the route answers, so `atexit` cannot do the write for you.
3. Remove **every** writer of the property, not the first one you find, and confirm the test fails.
4. Restore, and confirm it passes.
5. Quote both results. An assertion that has never been seen to fail is a comment with a semicolon.

## The replay guard, and the paragraph to delete

**State as of 2026-12-23: `fix(pay): the replay guard reads the core payment record, not only the
ledger` (commit `f171e40d`) is NOT in main.** It is the guard that stops one provider payment id
from being fulfilled against a second order. Until it lands, a reader of the payment code should not
assume the replay path is closed, and no report should describe the money path as fully guarded.

**DELETE THIS PARAGRAPH once `fix/core-payment-replay-guard` merges.** It exists only to stop a
stale claim from outliving the fix; a document that says how to keep itself true is worth more than
one that is true today. Do not hand-edit it to pre-empt the merge: a self-announcing stale
paragraph is safer than a hand-edited one nobody re-checked.

## Before flipping `PAY_GATEWAY_WEBHOOKS_ENABLED`

The gateway webhook routes (`/api/pay/webhook/phonepe`, `/api/pay/webhook/ccavenue`, and the
signature-gated Razorpay handler) return 404 while `PAY_GATEWAY_WEBHOOKS_ENABLED` is off
(`paypro.py`, the `_gateway_webhooks_enabled` helper). Whoever flips it is turning on a public,
unauthenticated endpoint that fulfils payments, so before that flag changes:

- the replay guard above must be in main, because a webhook that can be replayed is a free
  entitlement;
- each provider's signature check must have a test that **forges** a bad signature and is refused.
  For the checkout verify path that test now exists: `backend/tests/test_pay_verify_signature_refusal.py`
  refuses a signature over a different payment, a signature from the wrong secret, and an empty
  signature. phonepe and ccavenue have their own forged-signature tests. The webhook handler's own
  signature (`verify_webhook_signature`) should be checked the same way before the flag is flipped;
- the endpoint must be reachable only through the proxy that carries the provider's IP range, and
  that must be a fact about the deployed config, not about this repository.

## What is still not covered

- `control_profile_upgrade` and `api_admin_grant_plan` share the rollback helper that a separate fix
  made merge rather than replace; both callers are tested there.
- The manual-approval and refund-reversal durable-write tests described above as a shape are not
  written. `test_pay_verify_durable_write.py` covers verify only.

---
name: mv-billing-and-plans
description: Work with plans, credits and refunds without claiming money can be taken: where the price ladder lives, how credits are spent and returned, and why live payments are the owner's own work. Use when touching pricing, plans, credits, receipts, refunds, or any copy about paying.
---

# mv-billing-and-plans

The site can describe a price without being able to take money. Most mistakes here come
from confusing the two.

## 1. Where the truth lives

- **Prices and request counts:** `backend/interest.py`. Free 3; ₹99 = 5; ₹199 = 12;
  ₹299 = 25; ₹499 = 50. Add-ons: boost ₹49, who-viewed 30 days ₹49, photo review ₹199.
- **What a plan includes:** the product rules in `README.md` and the plan code, not a
  marketing page.
- **Live mode:** `PAYMENTS_LIVE=false` until a merchant account, a webhook secret and a
  sandbox replay are all verified. Nothing in a skill, a PR or a screenshot changes it.

A price in a doc, a PR body or a screenshot is not the live price.

## 2. Credits

Credits are money: they buy a member a request they cannot otherwise send.

- Buckets are FIFO (`grant_credit_bucket`, `consume_credit_fifo`). Spend the oldest
  first, and record which bucket paid.
- A declined interest returns one credit. That is a published-policy invariant: the code
  and the copy must both hold it.
- A receipt is a record of a real transaction. Never invent a reference, a UTR or a
  provider event.
- A retry must not double-charge and must not double-refund. The duplicate-safe path is
  part of the feature, not an edge case.

## 3. Refunds

- The published refund policy is the only thing a member may be told.
- A refund you cannot see in the ledger did not happen, whatever the screen said.
- The refund statement and wallet error states were both fixed on 2026-11-16/17 because
  a failed read looked like a zero balance. Check the failure path, not only the happy
  one.

## 4. The gateway is the owner's own work

- Razorpay was proven end to end in TEST mode and then refused matrimony merchants.
  Cashfree refused at activation. CCAvenue has no account. PhonePe's gateway is not
  active.
- So: a gateway proven in TEST mode is not a live gateway, and a plan page that renders
  is not a checkout.
- Live merchant onboarding, keys and legal agreements are the owner's, entered by him
  through the vault. Never enter, change or "fix" payment credentials yourself.

## 5. Copy rules

- "Free" means the free tier, not "no payment ever".
- A plan card may state its request count and validity; it may not promise reach,
  matches, views or a partner.
- Never write a sentence that implies a payment succeeded before a provider confirmed it.
- Both languages on every price, plan and refund string.

## 6. Proof that closes the work

- The plan ladder read from `interest.py`, quoted with the line.
- A credit spend, a decline refund and a receipt, on a test member, with balances before
  and after.
- The member-facing page at 390 and 1280 in both languages.
- A sentence stating plainly what is live: "checkout is off; no money can be taken."

## Mistakes this exists to prevent

- Reporting a price as live because the pricing page renders.
- Turning on live payments to make a test pass.
- A refund promised in copy and not returned by the ledger.
- A duplicate charge after a retry.
- Treating a provider's TEST-mode success as merchant approval.

# Paid membership checkout (₹200 tier)

Built so it can go live the day a payment gateway is approved, and switched
**off** until then. While it is off, the site behaves exactly as it does today:
a free launch, no paid checkout, no way for a visitor to reach this code.

## What is built

| Piece | File | What it does |
| --- | --- | --- |
| Tier definition | `backend/membership.py` | Price (₹200), currency, validity, credits, labels. The only place "what ₹200 buys" is written. `grant()` / `revoke()` are the only code that changes a member's paid membership. |
| Gateway adapters | `backend/pay_providers.py` | One interface, one registry: `create_payment`, `verify_return`, `parse_webhook`, `fetch_status`, `refund`. Adapters for `mock`, `razorpay`, `phonepe`, `ccavenue`. |
| Checkout state machine | `backend/membership_checkout.py` | Order creation, browser return, webhook, status, refund. Provider-agnostic: it never branches on a gateway name. |
| Ledger integration | `backend/paypro.py` | Membership orders live in the existing payment ledger with `purpose="membership"`, so admin payment history, CSV export, idempotency and refund clawback work unchanged. |
| Routes | `backend/main.py` | `/api/pay/membership/config`, `/order`, `/verify`, `/status/{order_id}`, `/webhook/{provider}`, and the admin `/api/admin/membership/{order_id}/refund`. |
| Proof | `backend/tests/test_membership_checkout.py` | 24 tests: flag off, happy path, duplicate webhook, declined, abandoned/expired, amount mismatch, currency mismatch, forged webhook, forged return, one payment reused across orders, unverified notification, refund reversal, refund idempotency, entitlement idempotency. |

The money rules are the same as the rest of the site:

* the amount is computed on the server from `membership.TIER`; a client-sent
  amount is ignored (there is a test for it);
* a membership is granted only when the gateway itself reports the payment
  **captured**, for **this order**, in **INR**, for **exactly** the order amount;
* one provider payment can fulfil one order, ever (the shared payment index);
* a duplicate webhook returns `duplicate` and grants nothing;
* a refund reverses exactly the grant that order bought, and a second refund is
  a no-op;
* a notification the adapter cannot authenticate (CCAvenue has no MAC) is
  recorded as unverified and never grants.

## The switch

```
PAY_MEMBERSHIP_CHECKOUT_ENABLED=true     # off unless this is exactly 1/true/yes/on
PAY_MEMBERSHIP_PROVIDER=razorpay         # razorpay | phonepe | ccavenue (default: razorpay)
```

Both are environment variables read by the backend at request time, so flipping
the flag needs no code change and no rebuild: set it in the backend environment
and restart the backend under pm2. Turning it off again is the same edit.

**Who flips it:** Cherry (the site owner). It is a money switch, so it is his
call, taken after the gateway is approved in writing and the checklist below is
done. Nothing in this build flips it, and no deploy does either.

With the flag off, every membership route returns 404, `/api/pay/config` is
unchanged, and the pricing page shows what it shows today.

## What changes per gateway

Everything provider-specific is one adapter class in `backend/pay_providers.py`.
The checkout, the ledger, the idempotency and the refund logic do not change.

| | Razorpay | PhonePe PG | CCAvenue |
| --- | --- | --- | --- |
| Start a payment | `POST /v1/orders` with key id + secret; frontend opens Razorpay Checkout | Needs a merchant token (`client_id` / `client_secret`), then the pay endpoint | Needs merchant id + access code + working key, then the hosted form POST |
| Browser return | `HMAC_SHA256(order_id\|payment_id, key_secret)` | not used (webhook only) | not used (webhook only) |
| Webhook auth | `X-Razorpay-Signature` = HMAC-SHA256 of the raw body | `Authorization` = SHA256(user:password), or legacy `X-VERIFY` | AES-128-CBC decrypt with the working key. **No MAC**, so a notification can never verify itself |
| Trusting a payment | webhook signature + `GET /v1/payments/{id}` for captured + amount + order + currency | payload `state` (COMPLETED) + status API | status API only (`CCAVENUE_STATUS_CHECK`) |
| Refund | `POST /v1/payments/{id}/refund` | not built yet (adapter raises until the endpoint is configured) | not built yet |
| Status today | adapter complete, needs live keys | webhook verification reuses the code from PR #314; starting a payment and the status API are not built | notification handling exists; verification and refunds need the status API |

An adapter that lacks credentials fails closed: the order route answers "not
available yet", never a fake checkout page. `GET /api/pay/membership/config`
reports `provider_ready` and which environment variables are missing, so the
operator can see what is still needed without exposing any secret.

## Before the switch can be flipped

1. **A gateway approved in writing for a matrimony site.** Razorpay and Cashfree
   both refused; CCAvenue and PhonePe are still pending. Nothing here creates an
   account or accepts a merchant agreement.
2. **The tier's two open numbers decided by Cherry.** `validity_days` and
   `credits_on_purchase` in `membership.py` are placeholders (365 days, 12
   credits). Also unresolved: does ₹200 replace the ₹99/₹199/₹299/₹499 credit
   ladder, or sit alongside it? The pricing page and `interest.PLANS` still carry
   the ladder.
3. **Live credentials in the vault** (never in chat): the adapter's key id and
   secret, plus the webhook secret. Then a sandbox end-to-end run with a real
   test payment, a real decline, a real abandoned checkout and a real refund.
4. **The gateway's webhook URL registered** as
   `https://manavivaha.in/api/pay/membership/webhook/<provider>`.
5. **Refunds and the refund policy matched.** The Terms/Refund pages currently
   say paid checkout is unavailable; they must be updated in the same release
   that turns the flag on.
6. **The referral commission path checked against this payment.** Referral
   commissions mint from the Razorpay webhook pipeline
   (`referral_bind.wire_webhook`); a membership payment through another gateway
   will not mint a commission until that is wired. Decide whether ₹200 sales earn
   the referrer reward before switching on, or commissions will silently stop.
7. **Support ready for a paid launch:** the grievance mailbox, the 24h/48h/15-day
   policy deadlines, and a refund route an operator can actually run.
8. **Owner approval of this exact checklist**, then the two environment
   variables above.

## Deliberate limits of this build

* No live gateway account was created or configured, and no real payment was
  attempted.
* The mock provider refuses to run when `APP_ENV` is production.
* No offer codes or discounts apply to the membership price.
* No UI is shown while the flag is off; the frontend surface ships with the flag
  work, not before it.

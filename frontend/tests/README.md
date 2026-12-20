# Browser tests: two rules for assertions that compare responses

Both come from a red on main (d6064904) that took an afternoon to name, and both are
cheap to follow.

## 1. A comparison controls the server state for both sides

If a test fetches the same URL twice and asserts the two responses match, it is
comparing whatever state the server happened to be in for each request, not the
difference it names. Measured on this suite: the first request to a route after a
server starts carries an extra `<link rel="preload" as="image" href="/logo.png"/>`
that later requests do not (+49 bytes exactly), and the streamed RSC payload's rows
can arrive in a different order when two renders overlap. Neither is a defect in the
page, and both make a raw byte comparison fail at random.

Warm the route first, or compare responses that are both cold, or compare the thing
that is supposed to differ. Do not let the test's meaning depend on what ran before it.

## 2. A comparison that normalises something away carries a negative

Any time a comparison is loosened - sorted, trimmed, stripped of scripts - add a test
that proves the loosened comparison can still fail for the reason the original existed.
Without it, a flaky red becomes a permanent green and nobody notices for months.

The worked example is in `locale-routing.spec.ts`: `documentShape()` compares the
document byte for byte outside inline scripts plus the payload rows as a sorted set,
and the last test in that file asserts that the English and Telugu documents do NOT
share a shape. If that control ever passes as equal, the cookie assertion above it has
stopped being able to see a language leak.

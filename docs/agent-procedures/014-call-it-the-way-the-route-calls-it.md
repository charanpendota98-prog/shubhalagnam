# Call it the way the route calls it

**Rule.** A unit test that calls a function directly is testing the function, not the product. The input a test passes must be the input the route passes, built the same way. When a test and a route disagree about the argument, the test is green about a call nobody makes.

**Why.** 2026-12-18, 01:42. The matching engine's empty-state message was measured against a candidate pool that had already been filtered by the member's audience, so a member whose list was emptied by the faith cut was shown the message that blames no filter. The unit tests passed because they called the ranking function directly with an unfiltered pool, while the route passed the filtered one. Same function, different input, and the test could not see the bug because the bug was in what the route handed it.

The count and the list came from the same unguarded function, which is why both were wrong together rather than one being wrong alone. The fix was to resolve the audience in one place (`main._audience_ok` per Main's account; the line numbers are not verified here) so that the test and the route cannot disagree about it.

**Why it is hard to notice.** The test is honest, the function is honest, and the defect lives in the seam between them. Nothing in the test says "the route calls this with something else".

**Check.** For each unit test of a function that a route also calls: the test builds its argument with the same helper the route uses, or it calls the route. If the test constructs its own argument by hand, the report says so and names what the route passes differently. Where two callers must agree, one function decides and both call it.

**Retires when.** Routes and their tests share one argument-building path that a test cannot bypass.

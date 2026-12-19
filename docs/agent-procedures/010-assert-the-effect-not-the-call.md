# Assert the effect, not the call

**Rule.** A test that reports a request's status is not a test of what the request did. Every check that exercises a write asserts the state afterwards, read back through a route that is not the one that wrote it. An accepted status list is a claim about which answers mean success, and each entry in it has to be justified per endpoint.

**Why.** 2026-12-18, before 01:35. `test_e2e_feature_matrix.py` reported 141 passed while the writes it was meant to exercise were being refused at the CSRF gate. The suite ran a child process, captured its output, and asserted only that the child ran; five of its cases accepted `[200, 403]` and `[200, 400]`, so a refused write counted as a pass and nothing downstream checked whether anything had changed. The endpoints were fine and the suite could not tell.

**How it was caught.** A second run through a wrapper that recorded every 401 and 403 whose body looked like a gate refusal (csrf, session required, admin key, unauthorized). That recorded what the answers actually were, per case, instead of what the suite was willing to accept. Re-run with the statuses measured, one case (`93 Counselor CRM Call Log`) answered 403 CSRF until it sent `X-Control-CSRF` from the control session, and then answered 200.

**Why it is the class's worst shape.** The count was high, the failures were zero, and the number looked like coverage. A suite that asserts the call has no way to notice a refusal, because a refusal is a perfectly good HTTP response.

**Check.** For each write a check exercises: the status, the response body, and the state read back afterwards by a different route. The accepted-status list has at most one entry per endpoint and a sentence saying why any non-200 belongs. And a run through a recorder that logs every 401/403 with its case id, because that is the cheapest way to find a refusal nobody noticed.

**Retires when.** The harness reads back state by default and refuses to record a pass on a write whose effect it did not observe.

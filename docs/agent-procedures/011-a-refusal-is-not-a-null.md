# A refusal is not a null

**Rule.** When a check builds its output from fields of a response, it must first establish that the response succeeded. Reading `.get("plan")` and `.get("credits")` out of an error body prints `None` and reads as a product state. Print the status and the error's own sentence, or print nothing.

**Why.** 2026-12-18, 01:42. The system audit posted `plan_id S_499` with `credits 25`. `S_499` grants 50 credits, and `api_admin_grant_plan` rejects any client-chosen credit count that does not match the catalogue, so the call returned `400 {"detail":"S_499 includes exactly 50 interest-request credits"}`. The audit's detail line was built with `.get('plan')` and `.get('credits')` from that body, which has neither key, so the report line read:

    ❌ Admin Manual Plan Activation Endpoint | Plan: None, Credits: None

Every reader of that line, including the person who wrote it, understood it as "the plan activated and the response carried no plan and no credits". The truth was "the audit sent a malformed request and the server refused it correctly". The same payload without the credits key returned `200` with `plan S_499`, `credits_added 50`, `balance 53`: there were no nulls anywhere in the system.

**Why it lasted.** The line had a cross in front of it, so it was filed as a known failure rather than read as a contradiction. A wrong sentence inside a failing check is invisible, because the check is already red for a reason nobody is investigating.

**Check.** A check's output line carries the status first, then either the parsed success fields or the error's own detail sentence, never a default from a key that may be absent. If a field is missing, the line says "missing", not "None". After the fix the same line read: `status 200 | plan: S_499 | credits added: 50 (expected 50) | balance: 53`.

**Retires when.** Check harnesses share one response-reading helper that raises on a non-2xx before any field is read.

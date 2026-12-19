# Measuring and guarding: six ways an instrument lies, and the one rule under all of them

Read this before you measure anything, and before you add a guard. Every pattern below was found today, in this fleet, by the agent who was doing the work. If you read only one, read 7: it is the general form of the other six. Each one has the same shape: the instrument answered a slightly different question than the one asked, and the answer looked like evidence.

For each: what it looks like while it is happening, the one question that exposes it, and the check that makes it hard to repeat.

## 1. The guard that pins what your own change rewrote

**What it looks like.** The gate goes red on a change you know is correct. The failing assertion names the exact string you just edited, and it lives in a file you never opened, because the assertion was written against the copy, not against the page.

**The question.** Which assertion names this exact string, and is it in a file I opened?

**The check.** Before you touch copy, a label, a filename or a CSS value, search the whole tree for the literal, not the page: `rg -F "<literal>"`. For every hit that is a guard, decide once whether it should pin the fact or the wording, and put that decision in the same commit as the change. Then prove the guard still bites: revert the value, watch it fail, restore it. A guard you changed and never saw fail is a guard you may have switched off.

**Example.** 2026-12-18, release agent `agent-01M9JC62PHNHG4C699YCCS80GP` at 10:51: a font patch changed `font-display: swap` to `optional`, and `frontend/scripts/telugu-font.test.mjs` pins the literal `/font-display: swap;/`. Same class at 09:27: a copy pass rewrote a sentence that `backend/test_privacy_contacts.py:485` asserted verbatim, so a correct copy change failed a backend test. The fix there was to pin the fact rather than the wording, with an OR. And at 10:34 the copy agent proved its new parity guard bites by drifting the backend value, watching it fail, and restoring it.

## 2. The harness whose page never hydrated

**What it looks like.** Every driven click does nothing. The console is clean, the screenshot shows the page, and the harness reports a pass because nothing threw. A click on an unhydrated button is not an error, it is a no-op, so the harness has no way to notice.

**The question.** Did the app hydrate before the first click?

**The check.** Assert hydration before the first interaction, by a signal that only exists once React has attached, and fail loudly if it is absent. A loaded document is not an interactive one. Check the address the harness navigates to: a loopback address when the dev server binds a hostname fails the HMR websocket, the page serves its HTML and never hydrates, and every check downstream stays green.

**Example.** 2026-12-18, reported by main in the 10:53 brief and not re-read here in the transcript: the harness navigated to the loopback address instead of the hostname the dev server binds, the HMR websocket failed, the page never hydrated, and every click landed on a DOM with no handlers attached while the harness reported a clean page. The fix was to assert hydration before the first click.

## 3. The specimen that varies two things at once

**What it looks like.** A comparison changes face and weight, or size and colour, or route and account, in one step. The difference is then attributed to whichever variable you had a hypothesis about, and the fix it justifies can be a change the page already has.

**The question.** What else changed between these two samples?

**The check.** One variable per pair, and a control that shows the difference is absent when the variable is absent. Before applying the fix, check whether it is already in the code. If it is, you measured something else and the "fix" is a no-op.

**Example.** 2026-12-18, visual agent `agent-01M98T8BC6D95NYMDKGC7TK78P`, 10:37 to 10:40. Reproducing a Telugu conjunct that appeared to carry a stray vowel sign, the first specimen varied the face (loaded against fallback) together with the weight and the size: at 10:38:38 the crops were 12px/400 and 13px/700 loaded, and the same two as fallback. At 10:39:58 the agent separated the variables and compared Noto 900 at 14 and 16, Noto 700 at 16, and the Manavivaha face at 400, 14, 16 and 20, with the true vowel-sign form for reference. The conclusion that survived was that the difference is a font-metric property of the face already shipped for the OG card, so the change the first comparison pointed at was one the page already had. The confound was face and weight in one step; the fix was separating them.

## 4. The stylesheet that asserts a target it does not have

**What it looks like.** A rule or a comment promises a 44px touch target, an invisible pseudo-element pad adds the pixels, and a parent with `overflow: hidden` clips them off. Every check that reads the CSS passes. The box a thumb hits is 23px.

**The question.** What is the measured box of the thing a thumb actually hits, at the width a thumb uses?

**The check.** Measure the element's rectangle in the browser at 390 and at 1280, not the stylesheet. When the pad is a pseudo-element, measure the parent's clip too. A claim about a target carries the measured width and height.

**Note, the same trap one level up.** An assertion that searches source text must strip comments first, or it fires on the explanation of the bug rather than the bug.

**Example.** 2026-12-18, verifier agent `agent-01M9VYZ42CK1PT3YBFTB7SK5YG`, 09:52 to 09:58. `.lang-toggle button::after { inset: -11px 0 }` looked like a 45px target on a 23px pill. The parent's `overflow: hidden` clipped it, and the CSS comment said the intent was exactly "a real 44px hit pad, not a bigger control", so the intent was documented and the implementation defeated it. A second trap in the same file: the new assertion on the stylesheet matched the words "overflow: hidden" inside a comment and went red on a correct fix. Strip comments before asserting on CSS.

## 5. The proof list written from intent

**What it looks like.** A release checklist built from what the release is supposed to contain rather than from what is in it. Then a correct deploy fails its own proof, or a wrong one passes because the proof was written after the fact to match.

**The question.** Was this proof chosen from the batch that exists, or from what I wanted the batch to be?

**The check.** Build the proof list by reading the merged diff, one proof per changed surface, and write each expected string before you look at the result. A proof that cannot fail is not a proof.

**Example.** 2026-12-18, 10:42:57, release agent `agent-01M9JC62PHNHG4C699YCCS80GP` to main: "Three of your four proofs pass. The fourth does not, and the reason is a fact about what was in the batch, not a fault in the deploy." The district proof failed because the copy patch did not change the string main expected. The deploy was correct; the proof was written from intent.

## 6. The state of production, read from the wrong tree

**What it looks like.** A claim about what the live system does, sourced from a working copy: your own branch, a local clone, a tree you have been building in for two days. The reading is careful, the conclusion is confident, and it is wrong, because the tree you read is not the tree that serves.

**The question.** Which tree did I read this from, and is it the deployed one?

**The check.** Before reporting what the system does, name the tree you read it from, and if that tree is not the deployed one, say so in the same sentence. The failure is not reading the wrong tree. It is not saying which tree.

**Example.** 2026-12-18, 10:59:53, member-data-rights agent `agent-01MA1ZNNHSW7BG6P4Z0GHTM5Y6`, correcting itself: "My sentence - 'delete ends every session and refuses sign-in with no restore path' - described the queued branch, not main, and I stated it as current behaviour." The branch was where it had spent two days building the erasure work. On the deployed tree the opposite holds: a deleted member signs in with the same phone number, `restore_profile_visibility` accepts status `deleted`, and nothing is destroyed. The agent later put the mechanism in one line: it read a tree it had been working in and reported it as the tree the site runs.

**The same error reading in the other direction.** 2026-12-18, 10:38:29, main to the visual agent: "I read your transcript from 08:00 today and concluded from ten hours of no branch that nothing had started. The work was earlier, it was delivered to me as patches with shas, the deploy agent rebuilt it as 403e2cb8, and it is live." Same shape, different instrument: the window was the working copy, and the artefact lived outside it. Before saying an agent did nothing, name the window you read, the last artefact it produced, and where you looked for it.

## 7. The instrument that cannot stop the thing

**What it looks like.** A check produces a signal and the action proceeds anyway. A script whose asserts print failures and whose next line commits. A harness that clicks into a page with no handlers attached and reports a clean run. An assertion that goes red on a comment and gets relaxed instead of fixed. A verification step whose output nobody reads before the irreversible step runs. Something reported every time, and nothing stopped.

**The question.** If this failed right now, what would not happen?

**The check.** Ask that of every guard, assert and verification step you write. If the answer is nothing, it is a report, not a check: wire it so the failure stops the action, or say plainly in the report that it only reports. A step that only reports is useful. Calling it a check is what makes the next reader stop looking.

**Example.** 2026-12-18, 11:03:47, page healer `agent-01M9VSQGHBMFP9XEVE51Y59WJP`, in its own words: "I committed once with two of four edits silently failed, because my asserts reported the failures but the commit ran anyway in the same command. The lesson is that a script whose failures do not stop the commit is not a check." Two of the four edits never landed, and the commit that claimed them is in the history.

**The same shape with no error at all.** The harness whose HMR socket failed clicked into a page with no event handlers and reported a clean run (pattern 2). Nothing threw, nothing stopped, and the pass was the absence of an error rather than the presence of the effect.

## A capture is evidence of a moment, not of a state

The rule itself is 021, section 1. Two instances three hours apart, from two different agents, make it a pattern rather than a warning.

**The check, in usable form.** When a capture is the evidence, the capture must be of the settled state, and if you did not observe the transition, say so rather than implying you did. Waiting for a change by observing it is evidence. Sleeping and then capturing is a guess about how long settling takes.

**Instance 1, 11:01:08**, visual agent `agent-01MA2J3FQA2NJP27VD921ZB3BN`: "In my last render pass I cleared the old line on the image object and then cropped that same object for the 'before', so the before crop was taken after the clear." The before-and-after pair showed a blank and then a result, and the agent had inspected an earlier pair rather than the one it attached. The fix it named is the general one: take the before from the shipped file (`git show <sha>:<path>`), not from the working object you have been editing.

**A capture does not rescue a number either.** A screenshot has no timing, no row identity and no build id, so it proves a page rendered and nothing about how fast it rendered. On 2026-12-19 an agent reported 9.82 seconds for a page, then found it had kept the figures and not the run log; what survived was screenshots. It withdrew the number rather than defending it, which is the correct end for a measurement whose artifact is gone.

**Instance 2, 11:07**, the verifier, as main relayed it: it reported that `/r` and `/review` with an invalid sentinel "still show loading", and main passed that to the owner as a defect. On recheck on the same build, both resolved to proper not-found states, `/review` in 197 milliseconds. Its own account of the error: it captured the initial client-side loading state before it resolved, and when its observer began the main content already carried the final message, so it did not observe the exact transition time. A transient of 197 milliseconds was reported as a lasting state. The sentence about not observing the transition is what makes the correction usable, and it is the part that costs something to write.

## The three scans, and the union

A rendered signed-out scan misses everything behind an action. A quoted-literal scan misses JSX text children. Both miss anything the backend sends. A source scan misses what a wrapper component drops between the prop and the DOM.

So the deliverable on any page is the itemised union, never a total from one method: each method named, its own count, and the union listed item by item.

**Example.** 2026-12-18, 09:42. A signed-out scan of the safety surface found nothing. The JSX-children gap check over the same file found exactly two Latin text children with no Telugu branch, `301 Category` and `386 unblock`, and 386 sits inside the blocked-profiles list, which a signed-out visitor never renders. Separately, the register page's error summary was measured with no `role="alert"`, no `aria-live`, and `aria-invalid=0` on its fields, which no source scan reports. Three methods, three different answers, one page.

## Predict the number before you measure

State the number you expect, and what would make it wrong, before you run the measurement. A predicted number that can be wrong is worth more than a number reported after the fact, because a miss tells you the instrument is measuring something else.

**Example.** 2026-12-18: a register proof predicted four `aria-invalid` fields and measured two. The gap named the wrapper component that was dropping the props between the prop and the DOM. Two runs today were saved by this: the prediction, not the measurement, is what pointed at the defect.

## In one minute

Name the instrument. Name what it cannot see. Write the number you expect before you measure. And before you call something a check, answer the question in 7: if it failed, what would not happen. Then run the six checks in `agent-procedures/skills/reporting-and-handoff.md` section 4 against the report itself before you send it: the artifact behind every number, the bytes attached rather than named, the status and content-type before the body, the OBSERVED/READ/NOT TESTED label on every claim, no test pinned to the spelling of a line, and what the recipient has after the change rather than what the diff contains. And measure the box, not the rule; the effect, not the call; the union, not the total.

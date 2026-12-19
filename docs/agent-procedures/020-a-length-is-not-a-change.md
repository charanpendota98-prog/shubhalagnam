# A length is not a change

**Rule.** A test that detects a change by comparing text length is blind to every change that preserves length. Assert the specific text, or the specific state: a label's content, an attribute, a computed style, a class.

**Why.** 2026-12-18, the page healer's no-response test on `/events`. It compared the page's text length before and after a click. The control's label was "ఈ బండిల్ ఎంచుకోండి" (choose this bundle) and its replacement was "✓ ఎంచుకున్నాం" (we have chosen it), the same number of characters, so the page changed and the measurement did not move. The button also took a pressed state and the card took a highlighted border, neither of which a text length can see.

**How it was caught.** The card visibly changed in a screenshot the test itself had produced. The test had the evidence and could not read it.

**Why it passed review.** A length comparison looks like a cheap way to assert "something happened", and for prose it usually works. On controls, where labels are chosen to fit a fixed width, equal length is common rather than unlucky.

**Check.** No assertion rests on a length, a hash of a whole page, or "the text changed". Each names the text, attribute or computed style it expects, and for a control it names the state it moves to.

**Retires when.** Interaction tests assert on a named element's content and state rather than on aggregates of the page.

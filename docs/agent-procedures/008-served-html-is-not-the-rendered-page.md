# Served HTML is not the rendered page

**Rule.** A judgement about what a member sees needs a rendered page. Response bytes can prove a string is absent. They cannot prove a string is visible, that a page is client-rendered, or that a locale took effect.

**Why.** 2026-12-18, 01:03:27 IST. `agent-01MA20Q7BVJ7X3PWT70V5BWBM0` corrected its own plan: the bare "Loading profiles" string in the served HTML is an `sr-only` label inside a real skeleton, and sighted members already saw shimmer cards. At 01:05:16 three "rendered" screenshots turned out to be one locale because the seed had not applied. At 01:04:28 an accessibility audit withdrew a finding of 13 broken focus rings after real Tab presses showed 14 of 14 fine: the first number came from focusing elements programmatically.

**Check.** The claim states which layer it rests on: bytes, DOM, or pixels. For DOM or pixels, the render happened in this run at the stated width and locale, and the report names the method (real key presses, not scripted focus).

**Retires when.** Every claim about what a member sees arrives with a harness artefact captured in that run at the stated width and locale (DOM dump plus screenshot), attached by the harness rather than by the agent.

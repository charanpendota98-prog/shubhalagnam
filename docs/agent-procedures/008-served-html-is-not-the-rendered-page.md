# Served HTML is not the rendered page

**Rule.** Name the instrument before you answer "does the site say X". There are five, and they answer different questions: the rendered page in a browser at a width, with a screenshot; the served bytes; a reader-extraction service such as `web_fetch`; the tree; and inference from code. A report that does not name which one it ran is not evidence. Two instruments disagreeing is not a tie to be broken by counting agents.

**Why, and it went three ways in one hour.** 2026-12-17, 23:29. An agent reported that the live Telugu home page claims "100% OTP & ఆధార్ ధృవీకరణ", without fetching anything. Main relayed it to the owner as a legal risk. At 23:35:17 a byte check of `https://manavivaha.in/` (184,631 bytes) counted ఆధార్ 0, Aadhaar 0, 100% 0; at 23:38 a second byte check of `/` and `/en` found the same, and Main told the owner the claim was false.

At 01:16:38 another agent ran `tools web_fetch` on the same URL. The text it returned contains the claim, and also ₹29, "52 channels" and "43 castes". Main told the owner the claim was live and that the earlier correction had been wrong.

At 01:17-01:18 a browser opened the same build, scrolled it, and the claim was not there; the screenshot was inspected. And `/healthz` returned buildId `BlFFIfelV7YmZsfbgSF_g`, release `c6f1315c`, the same build recorded live at 23:29. Same build, so nothing on the site had changed between the readings. The three answers differed because the instruments differed.

The tell was inside the web_fetch text: 52 channels and 43 castes, when the tree at that moment had 85 destinations and 76 caste channels. A copy carrying older numbers is an older copy. A reader-extraction service can serve a stale page and it labels nothing.

**Why, the other direction.** 2026-12-18, 01:03. A plan called the bare "Loading profiles" string in the served HTML a client-rendered blank page. It is an `sr-only` label inside a real skeleton, and sighted members already saw shimmer cards: in the bytes, invisible on screen. The footer work at 01:13 has the same shape, 26 anchors in the DOM at every width with one set visible.

**The corollary that cost the most.** A correction made on the wrong instrument is worse than the original error, because it spends trust twice. Twice in one hour the owner was told opposite things with confidence, and both times the sender had not named the instrument. If the instrument cannot answer the question, the answer is "not checked", not the opposite of what you were told.

**This binds whoever relays, not only whoever investigates.** Two of tonight's procedures would have prevented a mistake by Main rather than by an agent. The relay step carries the same obligation: a fact about a live external state goes to the owner only after someone has run the instrument, named it, and looked at what it returned.

**Check.** The sentence names the instrument, and for a browser the width and locale with a screenshot; for bytes the URL, the byte count and the number of matches; for a reader service, the URL and the fact that freshness is unverified. A zero in the bytes is recorded as "the server does not send it", never as "the site does not say it". When two instruments disagree and the subject has not changed, believe the one that can answer the question, and say which that is.

**Retires when.** Every claim about what a member sees arrives with a harness artefact captured in that run at the stated width and locale (DOM dump plus screenshot), attached by the harness rather than by the agent, and byte checks are labelled by the harness as such.

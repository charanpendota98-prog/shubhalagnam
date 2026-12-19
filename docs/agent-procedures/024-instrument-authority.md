# The instrument you can reach is not the authoritative one

**Rule.** Every claim about what an external system says names the instrument that produced it, and only two instruments may establish what a page says today: a cache-busted raw response (a unique query parameter plus `Cache-Control: no-cache`, redirects followed, bytes counted), or a rendered browser session whose release commit or build id you recorded. A fetch tool that returns extracted text is neither. If neither instrument is available, the item is Not Verified, which is an answer, and it is not a finding.

**Why.** 2026-12-19. An agent needed to know what the live home page says, called a fetch tool on `https://manavivaha.in/` without a cache-buster, and got back a long Telugu block containing `₹29 నుంచి ప్రారంభం`, a "100% OTP & ఆధార్ ధృవీకరణ" line, a "100% ధృవీకరించిన ప్రొఫైల్స్" line and a "0+" counter. It reported all four as live defects and wrote a paragraph about the legal risk of the Aadhaar claim, which is the most dangerous claim a matrimony site can make. All four were absent from the live page.

**Reproduced on the record, twenty minutes later.** Same URL, three reads:
- fetch tool, no cache-buster: title "…₹99 Sambandham | First 3 FREE", 14,436 characters, ఆధార్ five times, "100%" four times, "0+" twice.
- fetch tool, with `?cb=<epoch>`: a different title, 5,625 characters, zero of all four.
- cache-busted `curl` with `Cache-Control: no-cache`: HTTP 200, 196,006 bytes, and ఆధార్, Aadhaar, Aadhar, UIDAI, ధృవీకరణ, "100%", "₹29" and "0+" each occurring zero times, with the plain Telugu matrimony title.

In source at main 81f51156 the only ఆధార్ strings are anti-fraud copy telling members never to give Aadhaar or PAN details to anyone, which is the opposite of a claim to verify identity.

**The trap.** A stale fetch is indistinguishable from a fresh one. The response carries no marker saying it came from a cache, so the only defence is to bust the cache by default on every read rather than when you suspect staleness. A second read with a different buster costs one call, and it is what caught this one.

**The authoritative instrument, by claim.**

| The claim | The instrument |
|---|---|
| What a page says now | cache-busted raw response, bytes counted, or a rendered session with the release or build id recorded |
| What a route serves a crawler | the raw response with its status and content-type, redirects followed |
| What a member sees | rendered session, with width, locale and build id |
| What the code does | the file at a named commit, with the line quoted |
| What a previous run produced | the run log itself; if it is gone, Not Verified |
| What another agent reports | a lead, not evidence. Verify with one of the above before repeating it |

**Check.** Every sentence about external state names its instrument and either the cache-buster or the release id, in that sentence. If the only read you have came from a fetch tool, write Not Verified and name what you would need, rather than writing a finding.

**Retires when.** The fetch tool returns raw bytes and reports the cache status it used, or the claim tooling records the instrument alongside every claim so a claim cannot travel without one.

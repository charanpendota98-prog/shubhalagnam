# A claim about a live page needs bytes you fetched

**Rule.** Never state what a live page, API or deployed build says unless you fetched it in this run. Carry the URL, the byte count and the exact string. If you have not fetched it, write "not fetched" and fetch it before the sentence goes out.

**Why.** 2026-12-17, 23:29 IST. The agent `agent-01MA2JG40A0W92G7DYF73MS2BT` ("Deep feature analysis: every option, 12 areas") reported that the live Telugu home page claims "100% OTP & ఆధార్ ధృవీకరణ". Main relayed it to the owner at 23:34:56 as an urgent legal risk. It was not there. At 23:35:17 `agent-01M9VYVNQ23TJPNVRRANWXTN9K` fetched `https://manavivaha.in/` (184,631 bytes) and counted ఆధార్ 0, Aadhaar 0, 100% 0. At 23:38 `agent-01M9YAH5FBWD9TX1CQMRK7HXW2` fetched `/` and `/en` with cache-busting query strings and found no such string and no surrounding sentence to quote. Main corrected the owner at 23:38 and recorded it as its own failure: "I relayed it to Cherry before checking it."

**Same rule, applied to the project's own notes.** 2026-12-17, 13:58. A todo entry written at 10:02 said a member strip was missing from the backend. It was struck the same day because the tree said the opposite: `git show origin/main:backend/main.py` contained zero occurrences, the strip had been on main and deployed since commit 4807d17. A record is a claim like any other, and it is the claim every later agent reads first. Check the tree, not the note, before repeating it.

**Cost.** A false legal risk delivered to the owner, two agents diverted to disprove it, and a correction the owner had to read.

**Check.** Before the claim is written: does the sentence carry a source URL, a fetch time and the exact matched string, from a command run in this session? If the string is absent, the finding is "not present", not "present but wrong". Say which page and which locale you fetched. When the source is one of the project's own records, the check is `git show origin/main:<path>` and the answer is whatever the tree says.

**Retires when.** Every copy claim in a report is quoted from the gate's served-bytes checker (`scripts/check-served-copy.mjs` or its successor), whose output records the URL, the byte count and the match count. The rule then survives only for what that checker does not read: APIs, headers, JSON payloads, and other hosts.

# A bypass needs a failed call, not an assumption

**Rule.** Before routing around an API, a gate or a permission ("the API can't do this", "CI is unavailable", "this needs a direct push"), make the call once and record the status. A bypass is justified only by an observed failure, and the report names the call that failed and what it returned.

**Why.** 2026-12-18, 00:52:07 IST. `agent-01M9JC62PHNHG4C699YCCS80GP` pushed a merge commit straight to main (28e6a4a5) because it believed "there's no merge API available with this token". GitHub answered: "Bypassed rule violations for refs/heads/main: Changes must be made through a pull request; 11 of 11 required status checks are expected." At 00:53:16 the same agent called `PUT /pulls/458/merge` and got http=200. At 00:53:39 it reported: "the merge path DOES exist, I just never tested it before taking the bypass."

**Same shape, same night.** At 01:05:30 main told the deploy agent to ship on a local subset "because I believed CI was unavailable, and it is not, it is ninety percent done". The belief was an assumption; one API read would have shown twelve of thirteen jobs green.

**Cost.** Eleven required checks bypassed on main, and a deploy decision made on a false premise.

**Check.** The report contains the exact call attempted, its status code, and the platform's words. If nothing was attempted, the word "assumed" appears next to the workaround.

**Retires when.** The push credential can no longer bypass branch protection, so a bypass attempt fails loudly instead of succeeding quietly, and CI availability is read by the gate rather than assumed by an agent.

# A patch is not a landed change

**Rule.** Work is delivered only when a commit sha is reachable from main. Until then say "patch, not applied" and name the branch it would go on. Never describe a patch's content as what the site now does.

**Why.** 2026-12-17, 23:21:42 IST. Main found that the day's photo-library work had been "delivered as PATCH FILES with descriptions, but the sha ids I passed around are not commits — they were never applied. Only 522 and 523 landed... hero-loop bundle never applied." Earlier that evening, at 19:15, main had told the owner that the phone band "sits above the search" as though it were built. It was a patch file. The owner's complaint that night, that the photos and motion he asked for were not on the site, was correct.

**Cost.** A day of work that the owner believed was live, and the owner's trust in every other report that night.

**Check.** Before the words "built", "done" or "shipped" appear: `git branch --contains <sha>` or `git merge-base --is-ancestor <sha> origin/main` exits 0. The report states branch, head sha, base sha, and exactly one of: on main / open PR / patch only.

**Retires when.** Every delivery report is generated from a git query that prints the rung (patch, branch, merged, live) with the sha, and the report has no field where a word the query did not produce could be written.

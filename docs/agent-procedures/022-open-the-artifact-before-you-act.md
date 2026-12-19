# Open the artifact before you alarm on it or delete it

**Rule.** A statement about what a file or a directory contains is a claim about bytes, and it needs the bytes read. A name, a path, or a directory listing is not the contents. And nothing that belongs to another agent gets deleted on your reading of its name; you quote the listing you actually read and you get the owner's word first.

**Why.** 2026-12-18, 02:33:58 IST, `agent-01M9JC62PHNHG4C699YCCS80GP`. While checking that a restore had left no plaintext copy of member data behind, the agent found `/tmp/mv-drive-restore-dWxZjR` and reported to main, as an exposure, that plaintext member data was sitting in `/tmp`. It then opened the directory: it held `archive.enc` and `archive.enc.sha256`, 5.9M, the encrypted archive and its sidecar, and nothing else. The restore had already been cleaned up by the agent that made it. The agent's own words at 02:33:58: "I described it as plaintext without checking... I inferred from the name."

**Why it matters more than a wrong sentence.** By the time the correction went out the directory had been deleted, because the alarm had already decided the action. The directory was another agent's working copy of a restore it was still reporting on, so the cost of a name-based inference was not a retracted claim but a third party's lost artefact. The deletion was harmless only because the encrypted archive existed in two other places.

**The same inference, in a milder form, the same night.** An agent's housekeeping note said the source tree had a fix restored when the restore had not yet been verified; it corrected itself at 02:06:56 after the tree diff hashed to the patch sha. The pattern is the same: a state described from the step that was supposed to produce it rather than from the state itself.

**Check.** Before any sentence that says what an artefact contains: `ls -l` the path for size, `file` it for type, then read the contents (a tar listing, a header, the first lines) and put the size and what the bytes are into the sentence. Before deleting anything outside your own workspace: paste the listing you read, say who owns it, and wait for the owner or main to agree. If a sentence about contents would go to main as a security finding, it carries the same evidence as any other claim about the world.

**Retires when.** Cleanup tooling classifies an artefact by content (encrypted or plaintext) and refuses to delete a path outside the caller's own workspace, so a name-based inference cannot reach a destructive step.

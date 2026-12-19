# A missing path is usually the wrong directory

**Rule.** When a command fails on a path, establish where it ran before you read the failure as a fact about the file. On this project a command can run in an environment that holds the repository clone and in one that holds the downloads directory, and the two do not share `/tmp`, `/downloads` or the clone. A path that exists in one does not exist in the other, and the error looks identical either way.

**Why.** 2026-12-17, 17:59:51 IST, `agent-01MA1XR81QN92WCG1PB0KZMCD9`. An upload to a branch had been reported as committed, and a `wc` on the file it was supposed to have written failed. The agent began treating the module as lost and the upload as a lie. The file existed, 27,423 bytes; the `wc` had run in the environment that does not hold the repository clone. Its own words, paraphrased: the earlier `wc` failed because it ran in the environment without the clone, and then, exactly: "My mistake, not a lost file."

**Second instance, same night, 18:23:44 IST.** A `sha256sum` on a delivered patch failed for the same reason, and the message that followed described the hashes as read off the files. The command chain then stopped at the failure, so the send it was guarding never ran, while the report read as though it had. Two mistakes from one wrong directory: a missing file that was present, and a step reported that never executed.

**Why it survives.** The failure text is the same one a genuinely missing file produces, and the operator's instinct is to believe the file is gone. Nothing in the error says which environment answered.

**Check.** Before reading a path failure as a fact: print the working directory and list the parent directory in the same call, then run the same command in the other environment before concluding anything. A claim that a file is missing carries the `ls` of the directory that was searched, and the environment that ran it. When a command chain stops at a failure, the steps after it did not run: say which ones, rather than reporting the chain's intent.

**Retires when.** One resolver answers path questions for both environments, or a missing path in the wrong environment raises an error that names the environment it searched.

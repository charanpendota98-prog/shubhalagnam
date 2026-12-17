# Name every screenshot by its state, and prove they differ

**Rule.** Every image is named `<state>__<locale>__<width>.<ext>` (`after__te__390.png`). The message lists the attachments in the same order, one line each saying what the reader should see. Hash the set before sending so two attachments are never the same image.

**Why.** 2026-12-17, 23:42 IST. `agent-01MA2J3FQA2NJP27VD921ZB3BN` attached four screenshots in the order after-390, after-1280, before-390, before-1280, labelled only "the before/after at 390 and 1280". Main read the before capture as the after, concluded the branch still had the old inset, and asked the agent to confirm. The agent spent a turn proving its change was real, then wrote at 23:44:42: "that is my error and it is exactly the kind of unlabelled evidence that wastes your time."

**Same class, same night.** At 01:05:16 an agent sent three "rendered" shots in which the two 390 files were byte-identical, because the locale seed had not taken effect, so a report that claimed both locales covered Telugu only.

**Check.** Filenames carry state, locale and width. `sha256sum` over the attached set shows a distinct hash per state. The order of the list in the body equals the order of the attachments.

**Retires when.** The screenshot harness writes each filename itself from the run's own parameters (state, locale, width) and fails the run when two outputs hash equal. Then the naming is a property of the tool, not of the agent.

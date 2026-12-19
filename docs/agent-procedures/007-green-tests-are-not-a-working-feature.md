# Green tests are not a working feature

**Rule.** When the change is something a person does, drive it once end to end before calling it built, and attach the evidence of the interaction (the sheet opening, the row appearing), not the test summary.

**Why.** 2026-12-18, 01:05:14 IST. The photo-capture work was committed with unit tests and `tsc` green, and the render check found that clicking "Take photo now" did not open the capture sheet. Main's note: "Unit tests and tsc green, feature not usable."

**Check.** One recorded interaction per new control (click, keypress, submit) at the width and locale it ships to, with the resulting DOM or screenshot. The report names which control was driven and what appeared.

**Retires when.** The gate fails any branch that adds an interactive control without a spec that drives it, so an undriven control cannot reach main.

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

/**
 * A summary that outlives the fields it describes is a lie. On live d0dce131 the Quick form
 * raised its 16-item alert, the member switched to full registration and clicked Resume, and
 * the same sixteen lines were still sitting above a Step 5 preview - while a fresh validation
 * on that page found six. The summary is the thing that tells a member what is left; sixteen
 * when six are missing is the difference between a form that looks finishable and one that
 * does not.
 *
 * The property: when the form changes SHAPE - mode switch or a resumed draft - a summary
 * already on screen is recomputed against the fields actually present. A summary that was
 * never on screen is not invented, because a member who just resumed a draft did not ask to
 * be told what is wrong.
 */
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const src = readFileSync(join(ROOT, "src/app/(telugu)/register/page-client.tsx"), "utf8");

test("an on-screen summary is recomputed when the form changes shape", () => {
  const start = src.indexOf("useEffect(() => {");
  assert.ok(start > 0, "precondition: the page has effects");
  // Find an effect whose dependency list is exactly the form's shape: mode and step.
  const re = /\}, \[([^\]]*)\]\);/g;
  let match;
  let shapeEffect = null;
  let searchFrom = 0;
  while ((match = re.exec(src)) !== null) {
    const deps = match[1].split(",").map((d) => d.trim());
    // Keyed to a single shape token: the effect must not depend on regMode/step directly,
    // because that would also fire on a submit that moves the member back a step and would
    // shrink the list it had just produced.
    if (deps.length === 1 && deps[0] === "shapeEpoch") {
      const bodyStart = src.lastIndexOf("useEffect(", match.index);
      shapeEffect = src.slice(bodyStart, match.index);
      break;
    }
    searchFrom = match.index + 1;
  }
  assert.ok(
    shapeEffect,
    "no effect recomputes the summary when the form changes shape; a stale alert survives the mode switch",
  );
  assert.match(shapeEffect, /setErrs\(/, "the shape effect must write the summary");
  assert.match(shapeEffect, /validateQuick\(/, "the shape effect must recompute the quick summary");
  assert.match(shapeEffect, /validateStep\(/, "the shape effect must recompute the step summary");
  assert.match(
    shapeEffect,
    /if \(!errs\.length\) return/,
    "the shape effect must not invent a summary where none was shown",
  );
});

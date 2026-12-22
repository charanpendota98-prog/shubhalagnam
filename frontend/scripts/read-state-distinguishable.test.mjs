/**
 * A surface that renders from a read must be able to say "we could not look".
 *
 * The class this guards, with three instances found on 22 Dec 2026:
 *   1. the support launcher rendered only when its config read succeeded, so a failed read and
 *      a page with no launcher were the same bytes - and a check that inspects the launcher never
 *      fired on a page where the read failed;
 *   2. /safety served a <select> with zero <option> elements because the category read failed at
 *      build and the code rendered an empty list rather than a fallback;
 *   3. every render-time read now gives up at 800ms (lib/server-read.mjs), so a failed read
 *      returns fast and looks like a page with nothing on it.
 * An empty state that genuinely means "none" is correct and is not the defect. The defect is an
 * empty state that cannot tell "none" from "could not look", because then the member cannot
 * either.
 *
 * This test is static and cheap: a file that performs a server read must be able to express a
 * third outcome - not found / could not read / found - or be listed below with the reason it
 * cannot. The allowlist is the honest state of today's tree, not an approval: each entry names
 * what is wrong and what the surface shows a member when the read fails.
 *
 * The served-bytes half (fetch a page with the backend up and with nothing listening, and assert
 * the two differ in a recorded state) needs a built site and belongs in the browser gate; this
 * file is the part that runs on every static pass and stops a NEW surface arriving without one.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const ROOT = new URL("../src", import.meta.url).pathname;
const READ_CALL = /\bserverRead(NoStore)?\s*\(/;
const CATCH_BLOCK = /\}\s*catch\s*(?:\([^)]*\))?\s*\{([^{}]*)\}/g;
const THIRD_OUTCOME = /(["'`])unknown\1|degraded|readState|read_state|read-state/;

/**
 * A reader distinguishes when its failure path can return something the render can tell apart
 * from "there is nothing": `null` against an empty list, or a third outcome like "unknown".
 * Returning `[]`, `{}`, `false`, `0` or falling through to a default is the collision itself.
 */
function distinguishes(src) {
  if (THIRD_OUTCOME.test(src)) return true;
  for (const m of src.matchAll(CATCH_BLOCK)) {
    const body = m[1] || "";
    const returns = [...body.matchAll(/return\s+([^;\n]+)/g)].map((r) => r[1].trim());
    if (returns.some((r) => r === "null")) return true;
  }
  return false;
}

/** Files that perform a server read and cannot yet express "could not read", with the reason. */
const KNOWN_BLIND = {
  "app/(telugu)/safety/page.tsx":
    "catch returns {tips: [], categories: []}: a failed read and a payload with no categories render the same empty chooser",
  "app/(english)/en/safety/page.tsx":
    "same as the Telugu /safety route: an empty chooser with no state recorded",
  "app/(telugu)/org/[slug]/page.tsx":
    "catch returns false, which means both 'no such org' and 'could not read the org'",
  "app/(telugu)/org/[slug]/layout.tsx":
    "catch returns false, same collision as the page",
  "app/(english)/en/org/[slug]/layout.tsx":
    "catch returns false, same collision as the Telugu org routes",
};

function walk(dir) {
  const out = [];
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) out.push(...walk(full));
    else if (/\.(ts|tsx|mjs)$/.test(name)) out.push(full);
  }
  return out;
}

const files = walk(ROOT).filter((f) => !f.endsWith("lib/server-read.mjs")); // the definition
const readers = files.filter((f) => READ_CALL.test(readFileSync(f, "utf8")));
const blind = [];
const distinguishing = [];

for (const file of readers) {
  const rel = relative(ROOT, file);
  const src = readFileSync(file, "utf8");
  (distinguishes(src) ? distinguishing : blind).push(rel);
}

const failures = [];

// 1. A new reader that cannot express a third outcome must be listed, not discovered later.
for (const rel of blind) {
  if (!(rel in KNOWN_BLIND)) {
    failures.push(
      `${rel}: performs a server read and cannot express "could not read" as distinct from ` +
        `"there is nothing". Add a third outcome (e.g. "unknown"/data-read-state) or add it to ` +
        `KNOWN_BLIND in this file with the reason it cannot.`,
    );
  }
}

// 2. A listed file that no longer reads, or that has since learned to distinguish, is a stale
//    entry - and a stale allowlist entry is how an allowlist quietly stops meaning anything.
for (const rel of Object.keys(KNOWN_BLIND)) {
  if (!readers.includes(join(ROOT, rel)) && !readers.some((f) => relative(ROOT, f) === rel)) {
    failures.push(`${rel}: listed in KNOWN_BLIND but performs no server read any more. Remove it.`);
  } else if (distinguishing.includes(rel)) {
    failures.push(`${rel}: listed in KNOWN_BLIND but now expresses a third outcome. Remove it.`);
  }
}

// 3. The list must not grow silently past what was reviewed: a hard cap with the count in the
//    message, so adding a sixth blind surface is a decision rather than a line.
// A literal, not the length of the object: removing an entry must not quietly lower the bar.
const CAP = 5;
if (blind.length > CAP) {
  failures.push(
    `${blind.length} surfaces cannot distinguish a failed read from an empty one, up from ${CAP}. ` +
      `This class is guarded by a reviewed list; raise the cap deliberately if the new one is justified.`,
  );
}

if (failures.length) {
  console.error("read-state-distinguishable: " + failures.length + " failure(s)");
  for (const f of failures) console.error("  - " + f);
  process.exit(1);
}

console.log(
  `read-state-distinguishable: ${readers.length} server readers, ` +
    `${distinguishing.length} can express "could not read", ${blind.length} listed as blind ` +
    `(cap ${CAP})`,
);
